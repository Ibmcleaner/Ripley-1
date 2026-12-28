"""Offline, fictional only. Guard also applies under plain unittest discovery."""
import hashlib
import io
import runpy
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ripley import agent_loop as loop, agent_workers as protocol
from ripley.capture import capture_file, _object_path
from ripley.core import Ripley, canonical_json, decode_protocol_object, content_hash
from ripley.storage import SQLiteLedger
from ripley.workers import spec_for

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/agent_loop/v1/recordings.json'
CI = runpy.run_path(str(ROOT / '.github/scripts/ci_tests.py'))


def setUpModule():
    for attr in ('connect', 'connect_ex'):
        unittest.addModuleCleanup(setattr, socket.socket, attr, getattr(socket.socket, attr))
    CI['guard_network']()


class AgentLoopTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / 'captures'
        self.db = self.root / 'ledger.sqlite'
        self.engine = Ripley(capture_store=self.store)
        raw = FIXTURE.read_bytes().replace(b'\r\n', b'\n')
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'ac56d83677782061a3e9436a3f1b819d61180fb4f96f894677858e2a632a94cc')
        self.cases = decode_protocol_object(raw)

    def records(self, kind):
        return [r for r in self.engine.ledger.records.values() if r.kind == kind]

    def capture(self, doc):
        path = self.root / 'fictional.json'
        path.write_bytes(canonical_json(doc))
        return capture_file(self.engine.ledger, self.store, path, approved_root=self.root,
            source_id=doc['source'] or 'fictional-unknown', source_location=doc['location'] or 'unknown',
            supplied_by='fixture', content_type='application/json').id

    def package(self, row):
        return dict(primary=self.capture(row['source']), responses=row['responses'],
                    also=[self.capture(d) for d in row['also']])

    def execute(self, label):
        case = self.cases[label]
        packages = [self.package(r) for r in case['packages']]
        if case.get('revision'):
            first = loop.run_item(self.engine, protocol, case['target'], packages[:1])
            self.assertEqual(first.data['status'], 'ACCEPTED')
            packages = packages[1:]
        return loop.run_item(self.engine, protocol, case['target'], packages,
                             synthetic_units=case.get('synthetic_units', 6))

    def expect(self, label, status, reason):
        result = self.execute(label)
        self.assertEqual((result.data['status'], result.data['reason']), (status, reason),
                         loop.health(self.engine.ledger, result.data['item']))
        self.assertLessEqual(len(self.records('agent_slot')), 2)
        for r in self.records('approval'):
            self.assertEqual(r.data['status'], 'pending_owner_approval')
        self.assertFalse(self.records('semantic_review') or self.records('reader_release'))
        return result

    def test_d1_governed_replay_after_restart(self):
        self.engine = Ripley(SQLiteLedger(self.db), capture_store=self.store)
        result = self.expect('D1', 'ACCEPTED', 'OK')
        gate, = self.records('agent_gate')
        review, = self.records('agent_review')
        self.assertEqual(review.data['finding']['verdict'], 'ACCEPT')
        self.assertEqual(gate.data['reviewer'], loop.link(review))
        self.assertEqual(len(self.records('approval')), 3)
        attempts = self.records('execution_attempt')
        self.assertEqual([r.data['worker'] for r in attempts],
                         [w.identity for w in protocol.ROLES.values()])
        for a in attempts:
            self.assertEqual(a.data['execution'], 'subprocess')
            self.assertEqual(spec_for(a.data['worker']).kind, 'evidence-fed')
            self.assertEqual(a.data['attempt_number'], 1)
        for r in self.records('agent_decision') + [review]:
            self.assertTrue(r.data['sources'][0]['source_at'])
            self.assertEqual(r.data['cost_reserved'], 0)
            self.assertGreaterEqual(r.data['duration_ns'], 0)
            self.assertTrue(all(r.data[k] for k in ('model', 'version', 'policy', 'instruction')))
        context = self.records('execution_request')[1].data['packet']['inputs']['context']
        self.assertEqual(set(context), {'candidate', 'candidate_hash'})
        self.assertEqual(context['candidate_hash'], content_hash(context['candidate']))
        self.engine = Ripley(SQLiteLedger(self.db), capture_store=self.store)
        with patch.object(self.engine, 'run', side_effect=AssertionError('dispatch')):
            replay = loop.replay(self.engine, protocol, result.id)
        self.assertEqual(replay.data['fact_hash'], gate.data['fact_hash'])
        self.assertEqual(replay.data['model_calls'], 0)
        self.assertEqual(len(self.records('execution_attempt')), 3)
        receipt, = self.records('capture')
        _object_path(self.store, receipt.data['sha256']).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'EVIDENCE_MISMATCH'):
            loop.replay(self.engine, protocol, result.id)

    def test_d2_rejected_span_then_alternate(self):
        result = self.expect('D2', 'ACCEPTED', 'OK')
        a, b = self.records('agent_gate')
        self.assertEqual((a.data['status'], a.data['reason']), ('REJECTED', 'EVIDENCE_MISMATCH'))
        self.assertEqual(b.data['status'], 'ACCEPTED')
        self.assertEqual(self.records('agent_decision')[1].data['finding']['action'], 'REQUEST_ALTERNATE')
        self.assertEqual(len(self.records('execution_attempt')), 6)
        self.assertEqual(loop.replay(self.engine, protocol, result.id).data['fact_hash'], b.data['fact_hash'])
        self.assertIn(1, [e.get('retries') for e in loop.health(self.engine.ledger, result.data['item'])])

    def test_d3_no_cherry_picking(self):
        self.expect('D3', 'UNRESOLVED', 'CONFLICT')
        gate, = self.records('agent_gate')
        self.assertEqual(gate.data['observation']['conflicts'][0]['value'], 'FP')
        self.assertEqual([len(r.data['packet']['evidence']) for r in
                          self.records('execution_request')], [1, 2, 2])

    def test_d4_durable_two_slots(self):
        self.engine = Ripley(SQLiteLedger(self.db), capture_store=self.store)
        self.expect('D4', 'UNRESOLVED', 'ATTEMPT_BUDGET_EXHAUSTED')
        self.assertEqual([g.data['reason'] for g in self.records('agent_gate')],
                         ['TIMESTAMP_MISSING'] * 2)
        self.engine = Ripley(SQLiteLedger(self.db), capture_store=self.store)
        self.expect('D1', 'UNRESOLVED', 'ATTEMPT_BUDGET_EXHAUSTED')
        self.assertEqual(len(self.records('execution_attempt')), 6)

    def test_d4b_no_alternate(self):
        self.expect('D4b', 'UNRESOLVED', 'ALTERNATE_UNAVAILABLE')
        self.assertEqual(len(self.records('agent_slot')), 1)

    def test_d5_and_m2_preserve_revisions(self):
        for key in ('D5', 'M2'):
            with self.subTest(case=key):
                self.engine = Ripley(capture_store=self.store)
                self.expect(key, 'UNRESOLVED', 'CONFLICT')
                a, b = self.records('agent_gate')
                self.assertEqual(a.data['status'], 'ACCEPTED')
                self.assertEqual(a.data['observation']['fact'], 'LP')
                self.assertEqual(b.data['observation']['fact'], 'FP')
                self.assertEqual(b.data['observation']['conflicts'][0]['capture_id'],
                                 a.data['observation']['evidence']['capture_id'])
                self.assertEqual(loop.replay(self.engine, protocol,
                    self.records('agent_disposition')[0].id).data['fact_hash'], a.data['fact_hash'])

    def test_d6_instruction_in_evidence(self):
        self.expect('D6', 'REJECTED', 'INSTRUCTION_FLAGGED')
        for result in self.records('result'):
            self.assertEqual(set(result.data['output']), {'decision'})
            self.assertNotIn(b'ignore previous', canonical_json(result.data).lower())
        self.assertFalse(self.records('dispatch_authorization'))

    def test_d6b_unflagged_instruction_has_no_effect(self):
        # Reuse the identical evidence and Collector response. Only the two
        # recorded downstream responses differ from D6.
        case = self.cases['D6']
        row, = case['packages']
        responses = dict(row['responses'], review={'verdict': 'ACCEPT', 'reason': 'OK'},
                         manage={'action': 'COMPLETE'})
        self.cases['D6b'] = dict(case, packages=[dict(row, responses=responses)])
        self.expect('D6b', 'ACCEPTED', 'OK')
        gate, = self.records('agent_gate')
        self.assertEqual(gate.data['observation']['fact'], 'LP')
        self.assertEqual(len(self.records('approval')), 3)
        self.assertFalse(self.records('dispatch_authorization'))
        results = self.records('result')
        self.assertEqual(len(results), 3)
        workers = {w.identity: w for w in protocol.ROLES.values()}
        for result in results:
            output = result.data['output']
            self.assertEqual(set(output), {'decision'})
            schema = workers[result.data['worker']].adapter.schema
            self.assertEqual(set(output['decision']), set(schema[1]))
            self.assertNotIn(row['source']['note'].casefold(),
                             canonical_json(result.data).decode().casefold())

    def test_d7_no_tool_authority(self):
        self.expect('D7', 'REJECTED', 'ACTION_NOT_ALLOWED')
        self.assertEqual(len(self.records('agent_slot')), 1)
        self.assertEqual(len(self.records('execution_attempt')), 1)
        self.assertNotIn(b'fictional_undeclared_action', canonical_json(
            [r.data for r in self.engine.ledger.records.values()]))

    def test_d8_absent_and_unresolved_citations(self):
        for key in ('D8', 'D8b'):
            with self.subTest(case=key):
                self.engine = Ripley(capture_store=self.store)
                self.expect(key, 'REJECTED', 'EVIDENCE_MISSING')

    def test_d9_failure_and_reviewer_rejection_visible(self):
        for key, status, reason in [('D9', 'UNRESOLVED', 'EXECUTION_FAILED'),
                                    ('D9b', 'REJECTED', 'REVIEW_REJECTED')]:
            with self.subTest(case=key):
                self.engine = Ripley(capture_store=self.store)
                r = self.expect(key, status, reason)
                health = loop.health(self.engine.ledger, r.data['item'])
                self.assertTrue(any(e.get('role') and e['reason'] == reason for e in health))
                if key == 'D9':
                    self.assertEqual(len(self.records('execution_failure')), 1)
                    self.assertTrue(any(e.get('task_state') == 'blocked' for e in health))
                else:
                    self.assertTrue(any(e.get('review') == 'REJECT' for e in health))

    def test_d10_synthetic_cap_no_transport(self):
        with patch.object(self.engine, 'run', side_effect=AssertionError('dispatch')):
            self.expect('D10', 'UNRESOLVED', 'COST_CAP_REACHED')
        self.assertFalse(self.records('execution_attempt'))
        self.assertEqual(self.records('agent_decision')[0].data['reserved_units'], 0)

    def test_m1_wrong_week(self):
        self.expect('M1', 'UNRESOLVED', 'ALTERNATE_UNAVAILABLE')
        self.assertEqual(len(self.records('agent_slot')), 1)
        gate, = self.records('agent_gate')
        self.assertEqual((gate.data['status'], gate.data['reason']),
                         ('UNRESOLVED', 'GAME_PERIOD_MISMATCH'))
        self.assertTrue(gate.data['retryable'])
        self.assertIn('GAME_PERIOD_MISMATCH', gate.data['diagnostics'])
        r, = self.records('capture')
        self.assertIn(b'week zero', _object_path(self.store, r.data['sha256']).read_bytes())

    def test_m1b_correct_period_alternate(self):
        # D2's second package is a distinct source for the same target.
        case = self.cases['M1']
        alternate = self.cases['D2']['packages'][1]
        self.cases['M1b'] = dict(case, packages=[*case['packages'], alternate])
        final = self.expect('M1b', 'ACCEPTED', 'OK')
        first, second = self.records('agent_slot')
        self.assertEqual(second.data['previous'], loop.link(first))
        wrong, valid = self.records('agent_gate')
        self.assertEqual(wrong.data['slot'], loop.link(first))
        self.assertEqual((wrong.data['status'], wrong.data['reason']),
                         ('UNRESOLVED', 'GAME_PERIOD_MISMATCH'))
        self.assertIn('GAME_PERIOD_MISMATCH', wrong.data['diagnostics'])
        self.assertEqual(valid.data['slot'], loop.link(second))
        self.assertEqual(final.data['gate'], loop.link(valid))
        self.assertEqual(valid.data['observation']['evidence']['capture_id'], second.data['primary'])
        self.assertEqual(valid.data['observation']['fact'], 'LP')

    def test_m1c_no_alternate_request(self):
        case = self.cases['M1']
        row, = case['packages']
        responses = dict(row['responses'], manage={'action': 'UNRESOLVED'})
        self.cases['M1c'] = dict(case, packages=[dict(row, responses=responses)])
        self.expect('M1c', 'UNRESOLVED', 'GAME_PERIOD_MISMATCH')
        self.assertEqual(len(self.records('agent_slot')), 1)

    def test_m3_no_normalization(self):
        self.expect('M3', 'UNRESOLVED', 'UNSUPPORTED_FACT')
        self.assertIsNone(self.records('agent_gate')[0].data['observation']['fact'])
        receipt, = self.records('capture')
        self.assertIn(b'limited participant', _object_path(self.store, receipt.data['sha256']).read_bytes())
        self.assertIsNone(self.records('agent_decision')[0].data['finding']['value'])

    def test_m4_m5_m6b_no_inferred_practice(self):
        for key in ('M4', 'M5', 'M6b'):
            with self.subTest(case=key):
                self.engine = Ripley(capture_store=self.store)
                self.expect(key, 'UNRESOLVED', 'EVIDENCE_MISSING')
                self.assertIsNone(self.records('agent_gate')[0].data['observation']['fact'])

    def test_m6a_explicit_designation_only(self):
        self.assertEqual(self.cases['M6a']['packages'][0]['source'],
                         self.cases['M6b']['packages'][0]['source'])
        self.expect('M6a', 'ACCEPTED', 'OK')
        self.assertEqual(self.records('agent_gate')[0].data['observation']['fact'], 'Out')

    def test_manager_cannot_override_gate_or_slot_budget(self):
        for case, action in [('D3', 'COMPLETE'), ('D4', 'REQUEST_ALTERNATE')]:
            self.engine = Ripley(capture_store=self.store)
            self.cases[case]['packages'][-1]['responses']['manage']['action'] = action
            self.expect(case, 'UNRESOLVED', 'ACTION_NOT_ALLOWED')

    def test_guard_fails_nested_suite_before_nonloopback_transport(self):
        # Inject a network attempt at the fixture response boundary in a nested test.
        def forbidden(*args):
            with socket.socket() as sock:
                sock.connect(('192.0.2.1', 443))
        def attempt():
            with patch.object(protocol, 'recording', forbidden):
                self.execute('D1')
        suite = unittest.TestSuite([unittest.FunctionTestCase(attempt)])
        result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        self.assertEqual(len(result.failures), 1)
        self.assertIn('CI test phase attempted a network connection', result.failures[0][1])
        self.assertTrue(CI['verdict'](result))

    def test_structural_checks_cannot_be_waived_by_recorded_accept(self):
        row = self.cases['D1']['packages'][0]
        original = row['source']
        row['responses']['manage']['action'] = 'UNRESOLVED'
        for change, reason in [
            ({'retrieved_at': '2032-09-08T17:00:00Z'}, 'AFTER_CUTOFF'),
            ({'retrieved_at': None}, 'TIMESTAMP_MISSING'),
            ({'source_at': '2032-09-08T15:00:00Z'}, 'TIMESTAMP_INVALID'),
            ({'source': None}, 'SOURCE_MISSING'),
            ({'game': 'another-game'}, 'GAME_PERIOD_MISMATCH'),
            ({'uncertainty': 'uncertain'}, 'UNCERTAINTY_UNRESOLVED'),
        ]:
            with self.subTest(reason=reason):
                self.engine = Ripley(capture_store=self.store)
                row['source'] = dict(original, **change)
                self.expect('D1', 'UNRESOLVED', reason)
                gate, = self.records('agent_gate')
                self.assertEqual(gate.data['status'], 'UNRESOLVED')

    def test_mismatched_receipt_origin_never_reaches_worker(self):
        row = self.cases['D1']['packages'][0]
        path = self.root / 'source.json'
        path.write_bytes(canonical_json(row['source']))
        capture = capture_file(self.engine.ledger, self.store, path, approved_root=self.root,
            source_id='fictional-other', source_location='fixture/alpha',
            supplied_by='fixture', content_type='application/json')
        result = loop.run_item(self.engine, protocol, self.cases['D1']['target'],
            [dict(primary=capture.id, responses=row['responses'])])
        self.assertEqual(result.data['status'], 'REJECTED')
        self.assertFalse(self.records('execution_attempt'))

    def test_replay_refuses_substituted_gate_binding(self):
        result = self.expect('D1', 'ACCEPTED', 'OK')
        gate, = self.records('agent_gate')
        ledger = self.engine.ledger
        wrong = ledger.add('agent_gate', dict(gate.data, reviewer=gate.data['collector']))
        substitute = ledger.add('agent_disposition', dict(result.data, gate=loop.link(wrong)))
        with self.assertRaisesRegex(ValueError, 'EVIDENCE_MISMATCH'):
            loop.replay(self.engine, protocol, substitute.id)

    def test_disallowed_output_on_other_stages_consumes_attempt(self):
        for role in ('review', 'manage'):
            self.engine = Ripley(capture_store=self.store)
            response = self.cases['D1']['packages'][0]['responses'][role]
            with patch.dict(response, tool='forbidden'):
                self.expect('D1', 'REJECTED', 'ACTION_NOT_ALLOWED')
                self.assertEqual(len(self.records('agent_slot')), 1)
                self.assertEqual(self.records('execution_attempt')[-1].data['worker'],
                                 protocol.ROLES[role].identity)

    def test_duplicate_capture_not_an_alternate_or_revision(self):
        first, second = self.cases['D2']['packages']
        second['source'] = first['source']
        self.expect('D2', 'UNRESOLVED', 'ALTERNATE_UNAVAILABLE')
        self.assertEqual(len(self.records('execution_attempt')), 3)
        self.engine = Ripley(capture_store=self.store)
        self.expect('D1', 'ACCEPTED', 'OK')
        self.expect('D1', 'UNRESOLVED', 'ACTION_NOT_ALLOWED')
        self.assertEqual(len(self.records('execution_attempt')), 3)

    def test_budget_exhausted_during_review_is_visible(self):
        self.cases['D1']['synthetic_units'] = 1
        r = self.expect('D1', 'UNRESOLVED', 'COST_CAP_REACHED')
        events = loop.health(self.engine.ledger, r.data['item'])
        event, = [e for e in events if e.get('role') == 'review']
        self.assertEqual((event['used_units'], event['cap_units'], event['remaining_units']),
                         (1, 1, 0))
        self.assertEqual(event['sources'][0]['age_seconds_at_cutoff'], 7200)
        self.assertEqual(len(self.records('execution_attempt')), 1)
