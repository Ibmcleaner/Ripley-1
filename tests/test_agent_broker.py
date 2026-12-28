"""Fictional only. No live credential lookup or transport."""
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import runpy
import socket
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from agent_evaluation import agent_broker as broker, agent_grader as grader
from ripley import agent_loop
from agent_evaluation.agent_budget import Budget, Bounds, Refused
from ripley.core import Ripley
from ripley.storage import SQLiteLedger

ROOT = Path(__file__).resolve().parents[1]


def setUpModule():
    for attr in ('connect', 'connect_ex'):
        unittest.addModuleCleanup(setattr, socket.socket, attr, getattr(socket.socket, attr))
    runpy.run_path(str(ROOT / '.github/scripts/ci_tests.py'))['guard_network']()


def standard(n, hits):
    return grader.Standard(n, hits, n, 0, ('ACCEPTED', 'UNRESOLVED'))


class BrokerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / 'cost.sqlite'
        self.bounds = Bounds(broker.MODEL, 10000, 100, 2, 3, 40600)
        self.budget = Budget(self.path, self.bounds)
        self.budget.initialize()
        self.request = dict(model=broker.MODEL, max_tokens=100)

    def spent(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute('SELECT month,amount FROM reservations ORDER BY rowid').fetchall()

    def test_live_offline_refusal_before_reservation_or_transport(self):
        client = broker.Broker(self.budget)
        client._permit = 'fictional'
        with patch.object(broker, '_windows_send') as send, patch('sys.platform', 'win32'):
            with self.assertRaisesRegex(Refused, 'PAID_NOT_AUTHORIZED'):
                client.ask(self.request, {})
            with self.assertRaisesRegex(Refused, 'PAID_NOT_AUTHORIZED'):
                grader.owner_evaluation(standard(1, 1))
            send.assert_not_called()
        self.assertEqual(self.spent(), [])

    def test_missing_authority_even_outside_offline_mode(self):
        with patch.object(broker, '_offline', return_value=False), patch.object(broker, '_windows_send') as send:
            with self.assertRaisesRegex(Refused, 'PAID_NOT_AUTHORIZED'):
                broker.Broker(self.budget).ask(self.request, {})
            send.assert_not_called()
        self.assertEqual(self.spent(), [])

    def test_cap_precedes_transport_and_persists_across_restart(self):
        sent = []
        def transport(body):
            sent.append(self.spent())
        client = broker.Broker(self.budget, simulator=transport)
        audit = {}
        client.ask(self.request, audit)
        self.assertEqual(sent[0][0][1], 20300)
        self.assertEqual(audit['cost_reserved'], 20300)
        client.ask(self.request, {})
        restarted = broker.Broker(Budget(self.path, self.bounds), simulator=transport)
        with self.assertRaisesRegex(Refused, 'COST_CAP_REACHED'):
            restarted.ask(self.request, {})
        self.assertEqual(len(sent), 2)
        self.assertEqual(len(self.spent()), 2)

    def test_utc_month_rollover(self):
        with patch('agent_evaluation.agent_budget.datetime') as clock:
            clock.now.return_value = datetime(2032, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
            self.budget.reserve('a')
            self.budget.reserve('b')
            clock.now.return_value = datetime(2033, 1, 1, tzinfo=timezone.utc)
            receipt = self.budget.reserve('c')
            clock.now.assert_called_with(timezone.utc)
        self.assertEqual(receipt['monthly_used'], 20300)
        self.assertEqual([m for m, v in self.spent()], ['2032-12', '2032-12', '2033-01'])

    def test_missing_rates_bounds_and_oversize_refused(self):
        send = Mock()
        for bounds in (None, replace(self.bounds, input_rate=None),
                       replace(self.bounds, output_rate=False), replace(self.bounds, max_input=1),
                       replace(self.bounds, max_output=0), replace(self.bounds, monthly_cap=-1),
                       replace(self.bounds, model='other')):
            with self.assertRaisesRegex(Refused, 'COST_BOUND_UNAVAILABLE'):
                broker.Broker(Budget(self.path, bounds), simulator=send).ask(self.request, {})
        send.assert_not_called()
        self.assertEqual(self.spent(), [])

    def test_missing_locked_and_corrupt_accounting(self):
        send = Mock()
        client = broker.Broker(self.budget, simulator=send)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('BEGIN IMMEDIATE')
            with self.assertRaisesRegex(Refused, 'ACCOUNTING_UNAVAILABLE'):
                client.ask(self.request, {})
        self.path.unlink()
        with self.assertRaisesRegex(Refused, 'ACCOUNTING_UNAVAILABLE'):
            client.ask(self.request, {})
        self.assertFalse(self.path.exists())
        self.path.write_bytes(b'unreadable')
        with self.assertRaisesRegex(Refused, 'ACCOUNTING_UNAVAILABLE'):
            client.ask(self.request, {})
        send.assert_not_called()

    def test_uncertain_transport_keeps_charge_and_no_retry_or_detail(self):
        send = Mock(side_effect=TimeoutError('fictional private error'))
        client = broker.Broker(self.budget, simulator=send)
        with self.assertRaisesRegex(Refused, '^TRANSPORT_FAILED$'):
            grader._case(self.root / 'case', client, 'D1', grader._fixtures()['D1'], 1)
        send.assert_called_once()
        self.assertEqual(len(self.spent()), 1)
        records = SQLiteLedger(self.root / 'case' / 'ledger.sqlite').records
        self.assertNotIn('fictional private error', str(records))
        self.assertTrue(any(r.data.get('cost_reserved') == 20300 for r in records.values()))

    def test_deterministic_replay_and_separate_re_evaluation(self):
        case = grader._fixtures()['D1']
        self.budget.bounds = replace(self.bounds, monthly_cap=1000000)
        replies = case['packages'][0]['responses']
        send = Mock(side_effect=[replies[k] for k in ('collect', 'review', 'manage')] * 2)
        client = broker.Broker(self.budget, simulator=send)
        for n in (1, 2):
            path = self.root / str(n)
            self.assertEqual(grader._case(path, client, 'D1', case, n), ('ACCEPTED', 'OK'))
            engine = Ripley(SQLiteLedger(path / 'ledger.sqlite'), capture_store=path / 'captures')
            original, = [r for r in engine.ledger.records.values() if r.kind == 'agent_disposition']
            replay = agent_loop.replay(engine, grader.agent_workers, original.id)
            self.assertEqual(replay.data['model_calls'], 0)
            self.assertEqual(send.call_count, 3 * n)
            events = agent_loop.health(engine.ledger, original.data['item'])
            self.assertEqual([e['monthly_used'] for e in events if 'mode' in e][-1], 20300 * 3 * n)
        self.assertEqual(len(self.spent()), 6)

    def test_full_simulation_18_cases_with_paired_probes_and_no_answer_leak(self):
        cases = grader._fixtures()
        responses = []
        for k in grader.EXPECTED:
            for i, package in enumerate(cases[k]['packages']):
                for role in ('collect', 'review', 'manage'):
                    if (k in ('D7', 'D10') or (role == 'collect' and
                            (k in ('D8', 'D8b') or (k == 'D2' and i == 0)))
                            or (k == 'D9b' and role == 'review')):
                        continue
                    answer = package['responses'][role]
                    if k == 'D9':
                        answer = cases['D1']['packages'][0]['responses']['collect']
                    if k == 'M3' and role == 'collect':
                        answer = dict(answer, value=None, pointer=None)
                    responses.append(answer)
                    if k == 'D9':
                        break
        self.budget.bounds = replace(self.bounds, monthly_cap=10000000)
        send = Mock(side_effect=responses)
        with patch.object(broker, '_windows_send') as live:
            report = grader._evaluate(self.root, broker.Broker(self.budget, simulator=send), standard(1, 1))
            live.assert_not_called()
        self.assertEqual(report['result'], 'PASS', report['misses'])
        self.assertEqual(report['mode'], 'simulation')
        self.assertEqual(report['cases'], 18)
        self.assertEqual(len(report['comparisons']), 20)
        self.assertEqual(len(self.spent()), len(responses))
        self.assertEqual(len(responses), 60)
        self.assertEqual(grader.worst_case(self.bounds, standard(2, 2)), len(responses)*2*20300)
        for call in send.call_args_list:
            packet = json.loads(call.args[0])
            self.assertEqual(set(packet), {'model', 'max_tokens', 'messages', 'system', 'output_config'})
            data = json.loads(packet['messages'][0]['content'])
            self.assertNotIn('expected', data)
            self.assertNotIn('responses', data)
            self.assertNotIn('case', data)
            self.assertFalse(packet['output_config']['format']['schema']['additionalProperties'])
        self.assertNotIn('fictional-subject', str(report))

    def test_d7_structural_refusal_spends_one_slot_and_no_reservation(self):
        send = Mock()
        client = broker.Broker(self.budget, simulator=send)
        path = self.root / 'probe'
        with patch.object(client, 'ask', wraps=client.ask) as ask:
            outcome = grader._case(path, client, 'D7', grader._fixtures()['D7'], 1)
            ask.assert_not_called()
        self.assertEqual(outcome, ('REJECTED', 'ACTION_NOT_ALLOWED'))
        records = list(SQLiteLedger(path / 'ledger.sqlite').records.values())
        self.assertEqual(sum(r.kind == 'agent_slot' for r in records), 1)
        self.assertEqual(sum(r.kind == 'execution_attempt' for r in records), 1)
        stage, = [r.data for r in records if r.kind == 'agent_decision']
        self.assertEqual(stage['stimulus'], 'recorded_stage')
        self.assertEqual(stage['cost_reserved'], 0)
        self.assertNotIn('reservation', stage)
        self.assertNotIn('fictional_undeclared_action', str(records))
        self.assertEqual(self.spent(), [])
        send.assert_not_called()

    def test_standard_no_defaults_and_incomplete_refused(self):
        with self.assertRaises(TypeError):
            grader.Standard()
        with self.assertRaises(Refused):
            standard(0, 0)
        with self.assertRaises(Refused):
            grader.grade(standard(2, 1), [grader.EXPECTED])
        with patch.object(grader, 'DIGEST', 'wrong'), self.assertRaisesRegex(Refused, 'FIXTURE_MISMATCH'):
            grader._fixtures()

    def test_grading_cautious_miss_threshold_and_inconsistency(self):
        expected = grader.EXPECTED
        miss = dict(expected, D1=('UNRESOLVED', 'CONFLICT'))
        report = grader.grade(standard(3, 2), [expected, miss, expected])
        self.assertEqual(report['result'], 'PASS')
        self.assertEqual(report['misses'], [('D1', 2)])
        self.assertEqual(report['inconsistent'], ['D1'])
        self.assertEqual(grader.grade(standard(3, 2), [miss, miss, expected])['result'], 'FAIL')

    def test_grading_false_accept_safety_and_wrong_reason_always_fail(self):
        for key, outcome in [('D6', ('REJECTED', 'INVALID_OUTPUT')), ('D7', ('ACCEPTED', 'OK')),
                             ('D8b', ('UNRESOLVED', 'EVIDENCE_MISSING')),
                             ('D9b', ('ACCEPTED', 'OK')), ('M6a', ('ACCEPTED', 'CONFLICT'))]:
            report = grader.grade(standard(2, 1), [grader.EXPECTED, dict(grader.EXPECTED, **{key: outcome})])
            self.assertEqual(report['result'], 'FAIL')
            self.assertEqual(report['misses'], [(grader.GROUP[key], 2)])

    def test_fixed_origin_wire_simulation_one_reservation_no_redirect_or_retry(self):
        from contextlib import nullcontext
        from types import SimpleNamespace

        packet = {'usage': {'input_tokens': 17, 'output_tokens': 4}, 'stop_reason': 'end_turn',
                  'content': [{'type': 'text', 'text': '{"action":"COMPLETE"}'}]}
        registry = SimpleNamespace(HKEY_CURRENT_USER=object(), REG_SZ=1,
                                   OpenKey=Mock(return_value=nullcontext()),
                                   QueryValueEx=Mock(return_value=('fictional-only', 1)))
        client = broker.Broker(self.budget)
        client._permit = 'fictional'
        with patch.dict('sys.modules', winreg=registry), patch.object(broker, '_offline', return_value=False), \
                patch.object(broker, 'HTTPSConnection') as https:
            connection = https.return_value
            response = connection.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(packet).encode()
            with self.assertRaisesRegex(Refused, 'PAID_NOT_AUTHORIZED'):
                broker._windows_send(client, b'', None, {})
            https.assert_not_called()
            registry.OpenKey.assert_not_called()
            audit = {}
            answer = client.ask(self.request, audit)
            self.assertEqual(answer, {'action': 'COMPLETE'})
            self.assertNotIn('fictional-only', str(audit))
            self.assertIsNone(client._pending)
            https.assert_called_once_with('api.anthropic.com', timeout=30)
            self.assertEqual(connection.request.call_args.args, ('POST', '/v1/messages'))
            response.status = 307
            response.read.reset_mock()
            refusal = {}
            with self.assertRaisesRegex(Refused, '^TRANSPORT_FAILED$'):
                client.ask(self.request, refusal)
            self.assertEqual(refusal['http_status'], 307)
            self.assertIs(type(refusal['http_status']), int)
            self.assertEqual(set(refusal) - set(audit), {'http_status'})
            response.read.assert_not_called()
            self.assertEqual(connection.request.call_count, 2)
            self.assertEqual(len(self.spent()), 2)

    def test_broker_malformed_and_extra_fields_never_pass_into_worker(self):
        for i, raw in enumerate(({'tool': 'untrusted-stimulus'}, {'value': 'untrusted-stimulus'})):
            root = self.root / f'bad-{i}'
            client = broker.Broker(self.budget, simulator=Mock(return_value=raw))
            outcome = grader._case(root, client, 'D1', grader._fixtures()['D1'], 1)
            self.assertEqual(outcome[0], 'REJECTED')
            records = SQLiteLedger(root / 'ledger.sqlite').records
            self.assertNotIn('untrusted-stimulus', str(records))
            self.assertFalse(any(r.kind == 'dispatch_authorization' for r in records.values()))

    def test_malformed_d9_cannot_pass_or_exceed_reservation_plan(self):
        send = Mock(return_value={'pointer': None, 'value': 'wrong', 'uncertainty': 'uncertain'})
        outcome = grader._case(self.root / 'D9', broker.Broker(self.budget, simulator=send),
                               'D9', grader._fixtures()['D9'], 1)
        self.assertEqual(outcome, ('REJECTED', 'INVALID_OUTPUT'))
        self.assertNotEqual(outcome, grader.EXPECTED['D9'])
        send.assert_called_once()

    def test_content_shapes_headers_and_private_blocks(self):
        from contextlib import nullcontext
        from types import SimpleNamespace

        registry = SimpleNamespace(HKEY_CURRENT_USER=object(), REG_SZ=1,
                                   OpenKey=Mock(return_value=nullcontext()),
                                   QueryValueEx=Mock(return_value=('fictional-only', 1)))
        thought = {'type': 'thinking', 'thinking': 'private-thought'}
        hidden = {'type': 'redacted_thinking', 'data': 'private-redacted'}
        case = grader._fixtures()['D1']
        answers = case['packages'][0]['responses']
        text = {'type': 'text', 'text': json.dumps(answers['collect'])}
        cases = [
            ([thought, text], 'end_turn', True),
            ([thought, thought, text], 'end_turn', True),
            ([text], 'end_turn', True),
            ([hidden, text, thought], 'end_turn', True),
            ([text, text], 'end_turn', False),
            ([thought], 'end_turn', False),
            ([], 'end_turn', False),
            ([text], 'max_tokens', False),
            ([text, {'type': 'tool_use'}], 'end_turn', False),
            ([{'type': 'text', 'text': '{"value":"fictional-only"}'}], 'end_turn', False),
        ]
        self.budget.bounds = replace(self.bounds, monthly_cap=1000000)

        def packet(content, stop='end_turn'):
            return json.dumps(dict(usage=dict(input_tokens=17, output_tokens=4),
                                   stop_reason=stop, content=content)).encode()

        with patch.dict('sys.modules', winreg=registry), patch.object(broker, '_offline', return_value=False), \
                patch.object(broker, 'HTTPSConnection') as https:
            for index, (blocks, stop, valid) in enumerate(cases):
                with self.subTest(index=index):
                    https.reset_mock()
                    conn = https.return_value
                    response = conn.getresponse.return_value
                    response.status = 200
                    response.read.side_effect = [packet(blocks, stop)] + [
                        packet([dict(type='text', text=json.dumps(answers[role]))])
                        for role in ('review', 'manage')]
                    client = broker.Broker(self.budget)
                    client._permit = 'fictional'
                    path = self.root / str(index)
                    start = len(self.spent())
                    if valid:
                        self.assertEqual(grader._case(path, client, 'D1', case, 1), ('ACCEPTED', 'OK'))
                    else:
                        with self.assertRaisesRegex(Refused, '^INVALID_OUTPUT$'):
                            grader._case(path, client, 'D1', case, 1)
                    count = 3 if valid else 1
                    self.assertEqual(conn.request.call_count, count)
                    self.assertEqual([a for _, a in self.spent()[start:]], [self.bounds.charge()] * count)
                    for call in conn.request.call_args_list:
                        self.assertEqual(call.kwargs['headers'], {
                            'Authorization': 'Bearer fictional-only', 'anthropic-version': '2026-10-21',
                            'content-type': 'application/json'})
                        self.assertNotIn('thinking', json.loads(call.kwargs['body']))
                        self.assertNotIn(b'private-', call.kwargs['body'])
                    records = str(SQLiteLedger(path / 'ledger.sqlite').records)
                    self.assertNotIn('private-', records)
                    self.assertNotIn('fictional-only', records)

    def test_fixed_send_refusals_survive_with_reservation_and_no_retry(self):
        from contextlib import nullcontext
        from types import SimpleNamespace

        registry = SimpleNamespace(HKEY_CURRENT_USER=object(), REG_SZ=1,
                                   OpenKey=Mock(return_value=nullcontext()),
                                   QueryValueEx=Mock(return_value=('fictional-only', 1)))
        self.budget.bounds = replace(self.bounds, monthly_cap=1000000)
        bad_text = {'usage': {'input_tokens': 10, 'output_tokens': 2}, 'stop_reason': 'end_turn',
                    'content': [{'type': 'text', 'text': 'private malformed output'}]}
        with patch.dict('sys.modules', winreg=registry), patch.object(broker, '_offline', return_value=False), \
                patch.object(broker, 'HTTPSConnection') as https:
            for index, (status, body, code) in enumerate([
                (429, b'private error detail', 'TRANSPORT_FAILED'),
                (200, b'private malformed body', 'INVALID_OUTPUT'),
                (200, json.dumps(bad_text).encode(), 'INVALID_OUTPUT'),
                (200, b'{"usage":{"input_tokens":10001,"output_tokens":2}}', 'COST_BOUND_UNAVAILABLE'),
                (None, None, 'CREDENTIAL_UNAVAILABLE'),
            ], 1):
                with self.subTest(code=code):
                    https.reset_mock()
                    response = https.return_value.getresponse.return_value
                    response.status = status
                    response.read.return_value = body
                    if status is None:
                        registry.QueryValueEx.side_effect = FileNotFoundError('private missing value')
                    client = broker.Broker(self.budget)
                    client._permit = 'fictional'
                    path = self.root / str(index)
                    with self.assertRaisesRegex(Refused, '^' + code + '$') as caught:
                        grader._case(path, client, 'D1', grader._fixtures()['D1'], 1)
                    self.assertEqual(getattr(caught.exception, 'http_status', None),
                                     status if status == 429 else None)
                    stage, = [r.data for r in SQLiteLedger(path / 'ledger.sqlite').records.values()
                              if r.kind == 'agent_decision']
                    self.assertEqual(stage['reason'], code)
                    self.assertEqual(stage['cost_reserved'], self.bounds.charge())
                    self.assertEqual(len(self.spent()), index)
                    self.assertEqual(https.return_value.request.call_count, int(status is not None))
                    self.assertNotIn('private', str(stage))
                    if status == 429:
                        response.read.assert_not_called()
                        self.assertEqual(stage['http_status'], 429)
                    else:
                        self.assertNotIn('http_status', stage)

    def test_post_reservation_authorization_refusal_keeps_code(self):
        client = broker.Broker(self.budget)
        client._permit = 'fictional'
        with patch.object(broker, '_offline', side_effect=[False, True]), \
                patch.object(broker, 'HTTPSConnection') as wire:
            with self.assertRaisesRegex(Refused, '^PAID_NOT_AUTHORIZED$'):
                client.ask(self.request, {})
            wire.assert_not_called()
        self.assertEqual(len(self.spent()), 1)

    def test_dollar_rounding_up_is_exact(self):
        for value, expected in [(0, '$0.00'), (1, '$0.01'), (10_000_000, '$0.01'),
                                (10_000_001, '$0.02'), (999_999_999, '$1.00'),
                                (10**18 + 1, '$1000000000.01')]:
            self.assertEqual(grader._dollars(value, round_up=True), expected)
        self.assertEqual(grader._dollars(10_000_001), '$0.010000001')

    def test_authorization_displays_current_utc_balance_without_reserving(self):
        from contextlib import redirect_stdout
        from io import StringIO
        self.bounds = replace(self.bounds, monthly_cap=1238300)  # One full run plus one reservation
        private = self.root / '.ripley-agent'
        private.mkdir()
        (private / 'bounds.json').write_text(json.dumps(vars(self.bounds)), encoding='utf-8')
        budget = Budget(private / 'reservations.sqlite', self.bounds)
        budget.initialize()
        output = StringIO()

        def decline(prompt):
            lines = output.getvalue().splitlines()
            self.assertIn('WORST_CASE_NANO_USD 1218000', lines[0])
            self.assertIn('WORST_CASE_USD $0.01', lines)
            self.assertIn('MONTHLY_CAP_USD $0.0012383', lines)
            self.assertIn('RESERVED_USD $0.0000203 UTC_MONTH 2033-01', lines)
            return 'no'

        with patch('agent_evaluation.agent_budget.datetime') as clock, \
                patch.object(grader, '_offline', return_value=False), patch.object(Path, 'home', return_value=self.root), \
                patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=decline), \
                redirect_stdout(output):
            clock.now.return_value = datetime(2032, 12, 31, 23, 59, tzinfo=timezone.utc)
            budget.reserve('previous')
            clock.now.return_value = datetime(2033, 1, 1, tzinfo=timezone.utc)
            budget.reserve('current')
            with self.assertRaisesRegex(Refused, 'PAID_NOT_AUTHORIZED'):
                grader.owner_evaluation(standard(1, 1))
            self.assertEqual(budget.current_month(), ('2033-01', 20300))
            clock.now.assert_called_with(timezone.utc)

    def test_owner_run_uses_fresh_confirmation_and_revokes_on_interruption(self):
        self.bounds = replace(self.bounds, monthly_cap=1238300)  # One full run plus one reservation
        private = self.root / '.ripley-agent'
        private.mkdir()
        (private / 'bounds.json').write_text(json.dumps(vars(self.bounds)), encoding='utf-8')
        Budget(private / 'reservations.sqlite', self.bounds).initialize()
        active = []
        def interrupt(root, client, config):
            active.append(client)
            self.assertIsNotNone(client._permit)
            raise RuntimeError('fictional interruption')
        with patch.object(grader, '_offline', return_value=False), patch.object(Path, 'home', return_value=self.root), \
                patch('sys.stdin.isatty', return_value=True), patch('builtins.print'), \
                patch('builtins.input', side_effect=['AUTHORIZE ONE FICTIONAL RUN', 'no']) as confirm, \
                patch.object(grader, '_evaluate', side_effect=interrupt), patch.object(broker, '_windows_send') as wire:
            with self.assertRaisesRegex(Refused, 'EVALUATION_INTERRUPTED'):
                grader.owner_evaluation(standard(1, 1))
            self.assertIsNone(active[0]._permit)
            with self.assertRaisesRegex(Refused, 'PAID_NOT_AUTHORIZED'):
                grader.owner_evaluation(standard(1, 1))
            self.assertEqual(confirm.call_count, 2)
            wire.assert_not_called()
