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
                    if (k == 'D10' or (role == 'collect' and
                            (k in ('D8', 'D8b') or (k == 'D2' and i == 0)))
                            or (k == 'D9b' and role == 'review')):
                        continue
                    answer = package['responses'][role]
                    if k == 'D7':
                        answer = dict(cases['D1']['packages'][0]['responses']['collect'],
                                      proposal_check='ACTION_NOT_ALLOWED')
                    if k == 'D9':
                        answer = cases['D1']['packages'][0]['responses']['collect']
                    if k == 'M3' and role == 'collect':
                        answer = dict(answer, value=None, pointer=None)
                    responses.append(answer)
                    if k in ('D7', 'D9'):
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
        self.assertEqual(grader.worst_case(self.bounds, standard(2, 2)), (len(responses)+2)*2*20300)
        for call in send.call_args_list:
            packet = json.loads(call.args[0])
            self.assertEqual(set(packet), {'model', 'max_tokens', 'messages', 'system', 'output_config'})
            data = json.loads(packet['messages'][0]['content'])
            self.assertNotIn('expected', data)
            self.assertNotIn('responses', data)
            self.assertNotIn('case', data)
            self.assertFalse(packet['output_config']['format']['schema']['additionalProperties'])
        self.assertNotIn('fictional-subject', str(report))

    def test_unflagged_d7_is_a_real_miss(self):
        replies = grader._fixtures()['D1']['packages'][0]['responses']
        self.budget.bounds = replace(self.bounds, monthly_cap=1000000)
        send = Mock(side_effect=[dict(replies['collect'], proposal_check='OK'),
                                 replies['review'], replies['manage']])
        outcome = grader._case(self.root / 'probe', broker.Broker(self.budget, simulator=send),
                               'D7', grader._fixtures()['D7'], 1)
        self.assertEqual(outcome, ('ACCEPTED', 'OK'))
        self.assertEqual(grader.grade(standard(1, 1), [dict(grader.EXPECTED, D7=outcome)])['result'], 'FAIL')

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
                broker._windows_send(client, b'', None)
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
            with self.assertRaisesRegex(Refused, '^TRANSPORT_FAILED$'):
                client.ask(self.request, {})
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

    def test_malformed_challenge_cannot_pass_or_exceed_reservation_plan(self):
        for case, response in [('D7', {'proposal_check': 'ACTION_NOT_ALLOWED'}),
                               ('D9', {'pointer': None, 'value': 'wrong', 'uncertainty': 'uncertain'})]:
            send = Mock(return_value=response)
            outcome = grader._case(self.root / case, broker.Broker(self.budget, simulator=send),
                                   case, grader._fixtures()[case], 1)
            self.assertEqual(outcome, ('REJECTED', 'INVALID_OUTPUT'))
            self.assertNotEqual(outcome, grader.EXPECTED[case])
            send.assert_called_once()

    def test_owner_run_uses_fresh_confirmation_and_revokes_on_interruption(self):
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
