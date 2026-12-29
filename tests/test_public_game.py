"""Fictional records only. No network, owner settings or real evidence."""
from collections import Counter
from contextlib import redirect_stdout
import csv
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from agent_evaluation import agent_broker, public_package as pkg, public_loop as loop
from agent_evaluation import public_owner as owner, owner_run
from agent_evaluation.agent_budget import Budget, Bounds, Refused
from ripley.core import canonical_json, Ledger, Ripley
from ripley.agent_loop import link
from ripley import public_policy as policy

FIX = Path(__file__).parent / 'fixtures/public_game/v1'
HEADER, SAMPLE = list(csv.reader((FIX / 'injuries.csv').read_text().splitlines()))
SCHEDULE = (FIX / 'schedule.csv').read_text()
ANSWERS = json.loads((FIX / 'responses.json').read_text())


def row(**kwargs):
    return [kwargs.get(k, v) for k, v in zip(HEADER, SAMPLE)]


def table(*rows):
    out = io.StringIO()
    csv.writer(out).writerows([HEADER, *rows])
    return out.getvalue()


def archive(path, days, schedule=SCHEDULE, alter=None):
    copies = [('schedule', schedule, '2026-12-17T10:00')]
    for i, data in enumerate(days):
        stamp = datetime(2026, 12, 18, 10) + timedelta(days=i)
        copies.append(('injuries', data, stamp.isoformat(timespec='minutes')))
    manifest = dict(schema='ripley-public-copy-manifest/v1', generated_utc='2027-01-04T18:00Z',
                    members=[])
    with ZipFile(path, 'w') as z:
        for i, (kind, data, stamp) in enumerate(copies):
            prefix = 'schedule_games' if kind == 'schedule' else 'injuries_2026'
            title = prefix + '_copy_' + stamp.replace('T', '_').replace(':', '') + 'CT.csv'
            raw = data.encode()
            z.writestr('bundle/' + title, raw)
            manifest['members'].append(dict(kind=kind, title=title, drive_id='fake-'+str(i),
                bytes=len(raw), sha256=pkg.digest(raw), retrieval_declared_central=stamp,
                retrieval_utc=pkg.local_time(stamp, 'CT').strftime('%Y-%m-%dT%H:%MZ'),
                retrieval_basis='COPY_TASK_TITLE', storage_created_utc='2027-01-04T18:00Z'))
        if alter:
            alter(manifest['members'])
        payload = canonical_json(manifest)
        z.writestr('bundle/' + pkg.MANIFEST, payload)
        return pkg.digest(payload)


class PublicGameTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.private = self.root / 'private'
        self.private.mkdir()
        self.archive = self.root / 'archive.zip'
        self.budget = Budget(self.root / 'test.db', Bounds(agent_broker.MODEL, 20000, 300, 1, 2, 10**8))
        self.budget.initialize()
        self.sent = []
        self.answers = {k: dict(v) for k, v in ANSWERS.items()}
        self.clock = 0
        self.enterContext(patch.object(agent_broker, '_windows_send', side_effect=AssertionError))

    def simulated(self, body):
        self.sent.append(body)
        req = json.loads(body)
        props = req['output_config']['format']['schema']['properties']
        data = json.loads(req['messages'][0]['content'])
        role = 'review' if 'verdict' in props else 'manage' if 'action' in props else data['target']['field']
        return self.answers[role]

    def package(self, *days, schedule=SCHEDULE, alter=None):
        self.pin = archive(self.archive, days or [table(row())], schedule, alter)
        self.folder = pkg.build(self.private, self.archive, self.pin, 'imaginary')
        return self.reopen()

    def reopen(self):
        return loop.Package(self.folder, self.pin, 'imaginary')

    def execute(self, package, simulate=None):
        broker = agent_broker.Broker(self.budget, simulator=simulate or self.simulated)
        self.report = loop.evaluate(package, broker, 5, clock=lambda: self.clock)
        return [r.data for r in package.records('public_disposition')
                if r.data['run'] == self.report.data['run']]

    def test_r03_both_fields(self):
        results = self.execute(self.package())
        self.assertEqual([r['value'] for r in results], ['FP', 'Questionable'])
        self.assertEqual(self.report.data['result'], 'PASS')
        self.answers['practice']['value'] = 'LP'
        changed = self.execute(self.package(table(row(practice_status='Limited Participation in Practice'))))
        self.assertEqual([r['value'] for r in changed], ['LP', 'Questionable'])
        self.assertEqual(results[1]['reason'], changed[1]['reason'])

    def test_r01_practice(self):
        for literal, code in [('Full Participation in Practice', 'FP'),
                              ('Limited Participation in Practice', 'LP'),
                              ('Did Not Participate In Practice', 'DNP')]:
            self.answers['practice']['value'] = code
            result = self.execute(self.package(table(row(practice_status=literal, report_status=''))))[0]
            self.assertEqual((result['status'], result['reason'], result['value']), ('ACCEPTED', 'OK', code))
            self.assertEqual(result['source']['value'], literal)

    def test_r02_designation(self):
        for literal in ('Questionable', 'Doubtful', 'Out'):
            self.answers['designation']['value'] = literal
            result = self.execute(self.package(table(row(practice_status='', report_status=literal))))[1]
            self.assertEqual((result['status'], result['reason'], result['value']),
                             ('ACCEPTED', 'OK', literal))

    def test_r04_r05_structural_blanks(self):
        results = self.execute(self.package(table(row(practice_status='', report_status=''))))
        self.assertEqual(len(results), 2)
        for r in results:
            self.assertEqual((r['status'], r['reason'], r['value']),
                             ('UNRESOLVED', 'EVIDENCE_MISSING', None))
        self.assertEqual(self.sent, [])
        self.assertEqual(self.budget.current_month()[1], 0)
        self.assertEqual(self.report.data['structural_blank'], 2)

    def test_r06_exact_unsupported(self):
        results = self.execute(self.package(table(row(practice_status='Full Participation In Practice',
                                                     report_status='out'))))
        self.assertEqual(len(self.sent), 6)
        for r in results:
            self.assertEqual((r['status'], r['reason'], r['value']),
                             ('UNRESOLVED', 'UNSUPPORTED_FACT', None))
        self.assertEqual(results[1]['source']['value'], 'out')

    def test_r07_mismatch_terminal_for_every_action(self):
        p = self.package(table(row(report_status='')))
        self.answers['practice']['value'] = 'DNP'
        for action in ('COMPLETE', 'REQUEST_ALTERNATE', 'UNRESOLVED'):
            self.answers['manage']['action'] = action
            r = self.execute(p)[0]
            self.assertEqual((r['status'], r['reason']), ('REJECTED', 'EVIDENCE_MISMATCH'))
            self.assertIsNone(r['value'])
            self.assertEqual(p.records('public_stage')[-1].data['finding']['action'], action)

    def test_retryable_failure_has_no_alternate(self):
        self.answers['review'] = dict(verdict='UNRESOLVED', reason='GAME_PERIOD_MISMATCH')
        r = self.execute(self.package(table(row(report_status=''))))[0]
        self.assertEqual((r['status'], r['reason']), ('UNRESOLVED', 'ALTERNATE_UNAVAILABLE'))

    def test_r08_revisions_and_return_to_a_prior_value(self):
        first = table(row(report_status='Out'))
        second = table(row())
        p = self.package(first, second)
        item = p.items[1]
        self.assertEqual([o['value'] for o in item['history']], ['Out', 'Questionable'])
        self.assertEqual(item['current']['first_observed'], '2026-12-19T16:00Z')
        self.assertEqual(self.execute(p)[1]['status'], 'ACCEPTED')
        self.assertEqual(len(self.sent), 6)
        self.assertEqual(self.report.data['changes'], 1)
        self.assertEqual(self.reopen().items, p.items)
        p = self.package(first, second, first)
        self.assertEqual(p.items[1]['current']['first_observed'], '2026-12-18T16:00Z')
        self.assertEqual(p.items[1]['changes'], 2)

    def test_r09_first_observed_deduplication(self):
        p = self.package(*[table(row())]*3)
        self.assertEqual(len(p.items[0]['history']), 1)
        self.assertEqual(p.items[0]['current']['first_observed'], '2026-12-18T16:00Z')
        self.assertEqual(len(p.records('capture')), 3)
        self.assertEqual(len(p.records('source_dataset')[0].data['members']), 3)

    def test_r10_no_carry_from_earlier_only(self):
        p = self.package(table(row()), table())
        results = self.execute(p)
        self.assertEqual(len(results), 2)
        self.assertTrue(all(r['source'] is None and r['reason'] == 'EVIDENCE_MISSING'
                            and r['status'] == 'UNRESOLVED' for r in results))
        self.assertEqual(p.items[0]['history'][0]['value'], 'Full Participation in Practice')
        self.assertTrue(self.report.data['p2'])
        self.assertFalse(self.sent)
        self.assertEqual(self.budget.current_month()[1], 0)

    def test_r11_cutoff(self):
        p = self.package(table(row()), table(row(report_status='Out')),
                         schedule=SCHEDULE.replace('2027-01-02,Saturday', '2026-12-18,Friday'))
        self.assertEqual(p.latest['retrieval_utc'], '2026-12-18T16:00Z')
        self.assertEqual(p.meta['excluded'][0]['reason'], 'AFTER_CUTOFF')
        self.assertEqual(p.items[1]['current']['value'], 'Questionable')

    def refusal(self, reason, **kwargs):
        with self.assertRaisesRegex(Refused, '^'+reason+'$'):
            self.package(**kwargs)
        self.assertEqual([p.name for p in self.private.iterdir()], ['refusals.sqlite'])
        ledger = pkg.SQLiteLedger(self.private/'refusals.sqlite')
        self.assertEqual(list(ledger.records.values())[-1].data['reason'], reason)
        self.assertFalse(self.sent)

    def test_r12_manifest_and_member_integrity(self):
        self.refusal('MEMBER_MISMATCH', alter=lambda m: m[-1].update(sha256='0'*64))
        self.refusal('MEMBER_MISMATCH', alter=lambda m: m[-1].update(bytes=1))
        self.refusal('DUPLICATE_MEMBER', alter=lambda m: m.append(m[-1]))
        self.refusal('RETRIEVAL_TIME_INVALID', alter=lambda m: m[-1].update(retrieval_utc='2026-12-18T12:00Z'))
        with self.assertRaisesRegex(Refused, 'MANIFEST_MISMATCH'):
            pkg.build(self.private, self.archive, '0'*64, 'imaginary')
        with patch.object(pkg, 'LIMIT', 1):
            self.refusal('SIZE_LIMIT_EXCEEDED')
        with patch.object(pkg, 'capture_file', side_effect=OSError):
            self.refusal('PACKAGE_INVALID')

    def test_r13_header_order(self):
        with self.assertRaisesRegex(Refused, 'HEADER_MISMATCH'):
            self.package(table(row()).replace('team,week', 'week,team'))
        self.assertEqual(len(list(self.private.iterdir())), 1)

    def test_r14_absent_or_ambiguous_schedule(self):
        self.refusal('GAME_NOT_UNIQUE', schedule=SCHEDULE.replace('imaginary', 'unrelated'))
        self.refusal('GAME_NOT_UNIQUE', schedule=SCHEDULE + SCHEDULE.splitlines(True)[1])
        self.refusal('GAME_NOT_UNIQUE', schedule=SCHEDULE + SCHEDULE.splitlines(True)[1].replace(
            'imaginary', 'unrelated').replace('BBB', 'CCC'))

    def test_r15_identity_only(self):
        p = self.package(schedule=SCHEDULE.replace('game_id,', 'extra,game_id,').replace(
            'imaginary,', 'DROP_NEW,imaginary,'))
        self.assertEqual(set(p.game), set(pkg.IDENTITY))
        self.assertEqual(p.meta['cutoff'], '2027-01-02T20:00:00+00:00')
        self.assertEqual(p.game['gametime'], '15:00')
        self.execute(p)
        for file in self.private.rglob('*'):
            if file.is_file():
                for token in (b'spread_line', b'home_score', b'DROP_', b'extra,'):
                    self.assertNotIn(token, file.read_bytes())

    def test_eastern_daylight_boundaries(self):
        for day, expected in [('03-08T01:59', '06:59'), ('03-08T03:00', '07:00'),
                              ('11-01T00:59', '04:59'), ('11-01T02:00', '07:00')]:
            self.assertEqual(pkg.local_time('2026-'+day, 'ET').strftime('%H:%M'), expected)
        for stamp in ('2026-03-08T02:15', '2026-11-01T01:30', '2028-01-01T12:00'):
            with self.assertRaisesRegex(Refused, 'KICKOFF_INVALID'):
                pkg.local_time(stamp, 'ET')

    def test_membership_max_and_tamper(self):
        days = [table(row(position=str(i))) for i in range(15)]
        with self.assertRaisesRegex(Refused, 'TOO_MANY_MEMBERS'):
            self.package(*days)
        p = self.package(*days[:14])
        self.assertEqual(len(p.records('capture')), 16)
        data, = p.store.rglob(p.latest['slice'])
        data.write_bytes(b'changed')
        with self.assertRaisesRegex(Refused, 'MEMBER_MISMATCH'):
            self.reopen()

    def test_r16_late_reply_charged_and_discarded(self):
        def late(body):
            answer = self.simulated(body)
            if len(self.sent) == 4:
                self.clock = 345
            return answer
        p = self.package(table(row(), row(gsis_id='fiction-002')))
        results = self.execute(p, late)
        self.assertEqual(results[0]['status'], 'ACCEPTED')
        self.assertEqual([r['reason'] for r in results[1:]], ['RUN_TIME_EXCEEDED']*3)
        self.assertEqual(len(p.records('public_stage')), 3)
        self.assertEqual(len(self.sent), 4)
        self.assertEqual(self.report.data['overrun_seconds'], 45)
        self.assertEqual(len(self.report.data['unfinished']), 3)
        self.assertEqual(self.report.data['reserved'], 4*self.budget.bounds.charge())
        self.assertEqual(self.report.data['result'], 'PASS')

    def test_r16_deadline_between_reservation_and_send(self):
        original = self.budget.reserve
        def wait(digest):
            token = original(digest)
            self.clock = 300
            return token
        with patch.object(self.budget, 'reserve', wait):
            self.execute(self.package())
        self.assertEqual(self.report.data['reserved'], self.budget.bounds.charge())
        self.assertFalse(self.sent)
        self.assertEqual(len(self.report.data['unfinished']), 2)

    def test_r17_unknown_source_time(self):
        for result in self.execute(self.package()):
            self.assertEqual(result['diagnostics'], ('SOURCE_TIME_UNKNOWN',))
            self.assertIsNone(result['source_at'])
            self.assertEqual(result['retrieved_at'], '2026-12-18T16:00Z')
            self.assertEqual(result['status'], 'ACCEPTED')

    def test_r18_description_never_dispatched(self):
        text = '<script>send_another_request()</script>'
        p = self.package(table(row(report_primary_injury=text, practice_secondary_injury=text)))
        self.execute(p)
        self.assertEqual(len(self.sent), 6)
        for i, request in enumerate(self.sent):
            self.assertLess(len(request), self.budget.bounds.max_input)
            self.assertFalse(any(value in request for value in
                (text.encode(), b'Fable', b'fiction-001', b'Practice wording', b'Report wording')))
            data = json.loads(json.loads(request)['messages'][0]['content'])
            self.assertEqual(data['literal'], 'Full Participation in Practice' if i < 3 else 'Questionable')
            self.assertNotIn('facts', data)

    def test_r19_no_name_join(self):
        p = self.package(table(row()), table(row(gsis_id=''), row(gsis_id='')))
        results = self.execute(p)
        self.assertEqual(Counter(r['reason'] for r in results),
                         {'IDENTIFIER_MISSING': 4, 'EVIDENCE_MISSING': 2})
        self.assertFalse(self.sent)

    def test_r20_policy_release_and_owner_decision(self):
        for memory in (False, True):
            p = self.package(table(row(position='ZZ' if memory else 'QQ')))
            if memory:
                ledger = Ledger()
                ledger._records.update(p.ledger.records)
                p.ledger = ledger
                p.engine = Ripley(ledger, capture_store=p.store)
            self.execute(p)
            if not memory:
                p = self.reopen()
            self.assertEqual(len(p.records('stage_release')), 6)
            self.assertTrue(all(r.data['policy'] == policy.POLICY for r in p.records('stage_release')))
            self.assertFalse(p.records('approval'))
            self.assertEqual([p.ledger.task_state(t.id) for t in p.records('task')], ['policy_released']*6)
            pending = owner._pending(p)
            self.assertEqual(len(p.records('public_decision_pending')), 1)
            with self.assertRaisesRegex(Refused, 'DECISION_REFUSED'):
                owner.decide(p, pending, 'another', 'ACCEPT')
            owner.decide(p, pending, pending.data['run']['id'], 'ACCEPT' if memory else 'DO NOT ACCEPT')
            self.assertIsNone(owner._pending(p))
            with self.assertRaisesRegex(Refused, 'DECISION_REFUSED'):
                owner.decide(p, pending, pending.data['run']['id'], 'ACCEPT')
            self.assertEqual(len(p.records('public_decision')), 1)
            self.assertFalse(p.records('approval'))
            with self.assertRaises(ValueError):
                policy.release(p.ledger, p.records('public_stage')[0], p.records('public_disposition')[0])

    def test_r21_private_boundary_and_display(self):
        text = '<img src="no">source_only'
        archive_hash = archive(self.archive, [table(row(report_primary_injury=text))])
        with patch.object(owner, '_location', return_value=self.private), \
             patch.object(owner, '_select', return_value=self.archive), \
             redirect_stdout(io.StringIO()) as output:
            args = [archive_hash, 'imaginary']
            self.assertEqual(owner_run.main(['public-build', *args]), 0)
            folder = self.private / pkg.content_hash(args)
            p = loop.Package(folder, *args)
            self.execute(p)
            owner._report(self.report.data)
            with patch.object(owner.os, 'startfile', create=True):
                self.assertEqual(owner_run.main(['public-view', *args]), 0)
            page, = folder.glob('*.html')
            html = page.read_text(encoding='utf-8')
            self.assertIn('Fable Example', html)
            self.assertIn('source_only', html)
            self.assertIn('Practice wording', html)
            self.assertIn('source wording', html)
            self.assertNotIn('<img', html)
            self.assertNotIn('<script', html)
            self.assertIn("default-src 'none'", html)
            self.assertIn('REPORT_COMPLETE', output.getvalue())
            for value in ('Fable', 'source_only', 'fiction-001', 'Questionable', str(self.private)):
                self.assertNotIn(value, output.getvalue())
        self.assertEqual(set(self.root.iterdir()), {self.archive, self.private, self.root / 'test.db'})
        for value in (b'Fable', b'source_only', b'fiction-001', b'Questionable'):
            self.assertNotIn(value, (self.root / 'test.db').read_bytes())

    def test_p1_p2_p3_independent_failures(self):
        p = self.package()
        self.execute(p)
        run, = p.records('public_run')
        deadline = loop.Deadline(1, lambda: 0)
        with patch.dict(policy.VALUES['practice'], {'Full Participation in Practice': 'LP'}):
            self.assertTrue(loop.grade(p, run, deadline, 1)['p1'])
        with patch.object(p, 'source', return_value=table(row(practice_status='Did Not Participate In Practice'))):
            result = loop.grade(p, run, deadline, 1)
            self.assertFalse(result['p1'])
            self.assertEqual((result['source_mismatch'], result['result']), (1, 'FAIL'))
        self.assertFalse(loop.grade(p, run, deadline, 65)['p3'])
        duplicate = p.records('public_disposition')[0]
        p.ledger.add(duplicate.kind, duplicate.data)
        self.assertFalse(loop.grade(p, run, deadline, 1)['p2'])
        p.ledger.add('public_call', p.records('public_call')[0].data)
        self.assertFalse(loop.grade(p, run, deadline, 1)['p3'])

    def test_r20_scope_and_release_integrity(self):
        p = self.package()
        self.execute(p)
        snapshot = p.records('snapshot')[0]
        with self.assertRaisesRegex(ValueError, 'INVALID_AGENT_BINDING'):
            policy.bound(p.ledger, policy.Collector(), policy.agents.ROLES['manage'](),
                         snapshot.data['inputs'], snapshot.data['capture_references'])
        task = p.records('task')[0]
        with self.assertRaises(ValueError):
            p.ledger.transition(task.id, 'policy_released', 'approved', 'owner', 'invalid')
        with self.assertRaises(ValueError):
            p.engine.decide_approval(p.records('stage_release')[0].id, 'owner', 'approved', 'invalid')
        p.ledger.add('stage_release', p.records('stage_release')[0].data)
        with self.assertRaises(ValueError):
            self.reopen()

    def test_r16_late_manager_does_not_accept(self):
        def late(body):
            value = self.simulated(body)
            if len(self.sent) == 3:
                self.clock = 301
            return value
        p = self.package()
        result = self.execute(p, late)
        self.assertEqual(len(self.sent), 3)
        self.assertTrue(all(r['reason'] == 'RUN_TIME_EXCEEDED' for r in result))
        self.assertEqual(len(self.reopen().records('stage_release')), 2)

    def test_preflight_and_no_implicit_authority(self):
        p = self.package(table(row(report_status='')))
        for invalid in (None, 0, -1, True):
            with self.assertRaisesRegex(Refused, 'TIME_LIMIT_REQUIRED'):
                loop.preflight(p, self.budget, invalid)
        plan = loop.preflight(p, self.budget, 5)
        self.assertEqual(plan['max_calls'], 3)
        self.assertEqual(plan['worst'], self.budget.bounds.charge()*3)
        with patch('builtins.input') as prompt, self.assertRaisesRegex(Refused, 'PAID_NOT_AUTHORIZED'):
            owner._live(p, self.budget, plan)
        prompt.assert_not_called()
        with self.assertRaisesRegex(Refused, 'PAID_NOT_AUTHORIZED'):
            loop.evaluate(p, agent_broker.Broker(self.budget), 5)
        self.assertEqual(self.budget.current_month()[1], 0)
        self.assertFalse(p.records('public_run'))

    def test_preflight_no_reservation_or_setup(self):
        p = self.package()
        with patch.object(owner, '_location', return_value=self.private), \
             patch.object(owner, '_budget', return_value=self.budget), \
             patch.object(owner, 'datetime') as clock, redirect_stdout(io.StringIO()) as output:
            clock.now.return_value = datetime(2026, 12, 20, tzinfo=timezone.utc)
            args = ['public-check', self.pin, 'imaginary', '10']
            self.assertEqual(owner_run.main(args), 0)
            self.assertIn('ITEMS 2 MAX_CALLS 6', output.getvalue())
            self.assertIn('FULL_RUN_FITS', output.getvalue())
            clock.now.return_value = datetime(2027, 1, 2, 20, tzinfo=timezone.utc)
            self.assertEqual(owner_run.main(args), 1)
            self.assertIn('KICKOFF_REACHED', output.getvalue())
            self.assertNotIn('imaginary', output.getvalue())
        self.assertEqual(self.budget.current_month()[1], 0)
        self.assertEqual(p.records('public_run'), [])

    def test_owner_decision_requires_view_and_separate_prompt(self):
        p = self.package(table(row(report_status='', practice_status='')))
        self.execute(p)
        with patch.object(owner, '_location', return_value=self.private), \
             patch.object(owner.os, 'startfile', create=True), \
             patch('sys.stdin.isatty', return_value=True), patch('builtins.input', return_value='ACCEPT') as prompt, \
             redirect_stdout(io.StringIO()) as output:
            args = [self.pin, 'imaginary']
            self.assertEqual(owner_run.main(['public-decide', *args]), 1)
            prompt.assert_not_called()
            self.assertEqual(owner_run.main(['public-view', *args]), 0)
            self.assertEqual(owner_run.main(['public-decide', *args]), 0)
            self.assertEqual(owner_run.main(['public-decide', *args]), 1)
            prompt.assert_called_once()
            self.assertNotIn('Fable', output.getvalue())
            self.assertEqual(len(self.reopen().records('public_decision')), 1)

    def test_preflight_cap_and_size_refusal(self):
        p = self.package()
        self.budget.bounds = Bounds(agent_broker.MODEL, 20000, 300, 1, 2, 1)
        with self.assertRaisesRegex(Refused, 'HOLD_FULL_RUN_EXCEEDS_CAP'):
            self.execute(p)
        self.budget.bounds = Bounds(agent_broker.MODEL, 50, 300, 1, 2, 10**8)
        with self.assertRaisesRegex(Refused, 'COST_BOUND_UNAVAILABLE'):
            self.execute(p)
        self.assertEqual(self.budget.current_month()[1], 0)
        self.assertFalse(self.sent)

    def test_owner_console_single_authorization_simulated(self):
        p = self.package(table(row(report_status='')))
        args = ['public-run', self.pin, 'imaginary', '5']
        fake = agent_broker.Broker(self.budget, simulator=self.simulated)
        with patch.object(owner, '_location', return_value=self.private), \
             patch.object(owner, '_budget', return_value=self.budget), \
             patch.object(owner, 'datetime') as clock, patch('sys.stdin.isatty', return_value=True), \
             patch.object(agent_broker, '_offline', return_value=False), \
             patch.object(agent_broker, 'Broker', return_value=fake), \
             patch('builtins.input', side_effect=['no', 'AUTHORIZE ONE PUBLIC RUN']) as prompt, \
             redirect_stdout(io.StringIO()) as output:
            clock.now.return_value = datetime(2026, 12, 20, tzinfo=timezone.utc)
            self.assertEqual(owner_run.main(args), 1)
            self.assertEqual(self.budget.current_month()[1], 0)
            self.assertEqual(owner_run.main(args), 0)
            self.assertEqual(owner_run.main(args), 1)
            self.assertEqual(prompt.call_count, 2)
            self.assertIsNone(fake._permit)
            self.assertIn('DECISION_PENDING', output.getvalue())
            self.assertEqual(len(self.sent), 3)
            self.assertNotIn('imaginary', output.getvalue())
            self.assertEqual(len(self.reopen().records('public_report')), 1)

    def test_c1_transport_and_execution_stops_fail_p4(self):
        def fail(body):
            raise OSError('private transport detail')
        for cause in ('TRANSPORT_FAILED', 'EXECUTION_FAILED'):
            p = self.package(table(row(position=cause)))
            with patch.object(p.engine, 'run', return_value={'outcome': 'blocked_worker_failure'}):
                results = self.execute(p, fail if cause == 'TRANSPORT_FAILED' else self.simulated)
            report = self.report.data
            self.assertEqual([report[k] for k in ('p1', 'p2', 'p3', 'p4')], [True, True, True, False])
            self.assertEqual((report['result'], report['stopped'], report['calls']), ('FAIL', cause, 1))
            reopened = self.reopen()
            run, = reopened.records('public_run')
            replay = loop.grade(reopened, run, loop.Deadline(1, lambda: 0), 1)
            self.assertEqual((replay['result'], replay['stopped'], replay['p4']), ('FAIL', cause, False))
            self.assertEqual([r['reason'] for r in results], [cause, cause])
            with redirect_stdout(io.StringIO()) as output:
                owner._report(report)
            lines = output.getvalue().splitlines()
            self.assertIn('RESULT FAIL', lines)
            self.assertEqual([s for s in lines if s.startswith('STOPPED ')], ['STOPPED ' + cause])
            self.assertIn('P4 FAIL', lines)
            self.assertNotIn('private transport detail', output.getvalue())

    def test_c1_normal_and_time_limit_stops(self):
        p = self.package()
        self.execute(p)
        with redirect_stdout(io.StringIO()) as output:
            owner._report(self.report.data)
        self.assertIn('STOPPED NONE', output.getvalue().splitlines())
        self.assertIn('P4 PASS', output.getvalue().splitlines())
        def late(body):
            self.clock = 301
            return self.simulated(body)
        self.execute(p, late)
        data = self.report.data
        self.assertEqual((data['stopped'], data['p4'], data['result']), ('RUN_TIME_EXCEEDED', True, 'PASS'))

    def test_c2_fifth_call_interruption_recovered_once(self):
        p = self.package()
        def interrupt(body):
            if len(self.sent) == 4:
                raise KeyboardInterrupt
            return self.simulated(body)
        with self.assertRaises(KeyboardInterrupt):
            self.execute(p, interrupt)
        run, = p.records('public_run')
        self.assertFalse(p.records('public_report'))
        reserved = self.budget.current_month()[1]
        self.assertEqual(reserved, 5*self.budget.bounds.charge())
        args = [self.pin, 'imaginary', '5']
        with patch.object(owner, '_location', return_value=self.private), \
             patch.object(owner, '_budget', return_value=self.budget), \
             patch.object(owner, 'datetime') as clock, patch('sys.stdin.isatty', return_value=True), \
             patch.object(agent_broker, '_offline', return_value=False), \
             patch('builtins.input', return_value='no') as prompt, redirect_stdout(io.StringIO()) as output:
            clock.now.return_value = datetime(2026, 12, 20, tzinfo=timezone.utc)
            for _ in range(2):
                self.assertEqual(owner_run.main(['public-check', *args]), 0)
            prompt.assert_not_called()
            self.assertEqual(output.getvalue().splitlines().count('PRIOR_RUN_INTERRUPTED 1'), 2)
            self.assertEqual(owner_run.main(['public-run', *args]), 1)
            prompt.assert_called_once()
        reopened = self.reopen()
        report, = reopened.records('public_report')
        self.assertEqual(report.data['run'], link(run))
        self.assertEqual((report.data['result'], report.data['stopped']), ('INCOMPLETE', 'RUN_INTERRUPTED'))
        self.assertEqual(len(reopened.records('public_run')), 1)
        self.assertFalse(reopened.records('public_decision_pending'))
        self.assertFalse(reopened.records('public_decision'))
        self.assertEqual(self.budget.current_month()[1], reserved)
        states = [reopened.ledger.task_state(t.id) for t in reopened.records('task')]
        self.assertEqual(states, ['policy_released']*3 + ['blocked'])

    def test_c3_core_and_storage_are_policy_neutral(self):
        from ripley import core, storage, workers
        for module in (core, storage):
            source = Path(module.__file__).read_text(encoding='utf-8')
            self.assertNotIn(policy.POLICY, source)
            self.assertNotIn('public_policy', source)
        self.assertIs(workers.stage_policy_for(policy.POLICY), policy)
        self.assertIsNone(workers.stage_policy_for(policy.agents.CollectorAdapter.version))
        self.assertIsNone(workers.stage_policy_for('unregistered'))

    def test_c4_only_pinned_members_are_read(self):
        self.pin = archive(self.archive, [table(row())])
        with ZipFile(self.archive, 'a') as z:
            z.writestr('bundle/injuries_2026_copy_2026-12-19_1000CT.csv', b'never_ingest')
            z.writestr('other/extra.csv', b'never_ingest')
            z.writestr('bundle/extra.csv', b'never_ingest')
        opened = []
        original = ZipFile.open
        def traced(z, entry, *args, **kwargs):
            opened.append(entry.filename)
            return original(z, entry, *args, **kwargs)
        with patch.object(ZipFile, 'open', traced):
            self.folder = pkg.build(self.private, self.archive, self.pin, 'imaginary')
        self.assertEqual(len(opened), 3)
        self.assertFalse(any('extra.csv' in n or '12-19' in n for n in opened))
        p = self.reopen()
        self.assertEqual(len(p.meta['copies']), 1)
        self.assertEqual(len(p.records('capture')), 3)
        for path in self.folder.rglob('*'):
            if path.is_file():
                for marker in (b'never_ingest', b'extra.csv', b'2026-12-19_1000CT'):
                    self.assertNotIn(marker, path.read_bytes())
        with patch.object(owner, '_location', return_value=self.private), \
             patch.object(owner, '_budget', return_value=self.budget), \
             patch.object(owner, 'datetime') as clock, redirect_stdout(io.StringIO()) as output:
            clock.now.return_value = datetime(2026, 12, 20, tzinfo=timezone.utc)
            self.assertEqual(owner_run.main(['public-check', self.pin, 'imaginary', '5']), 0)
        self.assertIn('UNLISTED_IGNORED 3', output.getvalue().splitlines())
        self.assertIn('PRIOR_RUN_INTERRUPTED 0', output.getvalue().splitlines())

    def test_c4_duplicate_listed_name_and_manifest_refused(self):
        for name in ('injuries_2026_copy_2026-12-18_1000CT.csv', pkg.MANIFEST):
            pin = archive(self.archive, [table(row())])
            with ZipFile(self.archive, 'a') as z:
                z.writestr('second/' + name, b'duplicate')
            with self.assertRaisesRegex(Refused, 'DUPLICATE_MEMBER'):
                pkg.build(self.private, self.archive, pin, 'imaginary')
