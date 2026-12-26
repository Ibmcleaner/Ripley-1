"""Registered History Worker exercised through the governed subprocess path."""

from datetime import timedelta
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import uuid

from ripley.capture import capture_file
from ripley.core import MockWorker, Ripley, canonical_json, content_hash
from ripley.player_availability_domain import instant
from ripley.isolation import _evidence_worker_environment
from ripley.player_availability_hosting import (CapturedAvailabilityHistoryAdapter,
    CapturedAvailabilityHistoryWorker, CapturedAvailabilityWorker, TestAvailabilityHistoryWorker as GuardWorker)
from ripley.storage import SQLiteLedger
from test_captured_availability_worker import CANARIES
from test_sportsdataio_history_assembler import CUTOFF, EARLY, GID, KICKOFF, LATE, MID, game, injury


class CapturedAvailabilityHistoryTests(unittest.TestCase):
    authorization_ref = '2030-01-09T12:34:56Z'

    def setUp(self):
        self.new_ledger()

    def new_ledger(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / 'store'
        self.ledger = SQLiteLedger(self.root / 'ledger.sqlite')
        self.engine = Ripley(self.ledger, capture_store=self.store)
        self.adapter = CapturedAvailabilityHistoryAdapter()
        self.serial = 0

    def capture(self, ref, raw):
        self.serial += 1
        path = self.root / f'{self.serial}.json'
        path.write_bytes(raw)
        # Record order and ascending ledger identifier order intentionally differ.
        with patch('ripley.storage.uuid.uuid4', return_value=uuid.UUID(int=100 - self.serial)):
            return capture_file(self.ledger, self.store, path, approved_root=self.root,
                                source_id='fictional-sportsdataio', source_location=ref,
                                supplied_by='fictional-fixture', content_type='application/json')

    def bundle(self, captures, change=None):
        entries, references = [], []

        def add(ref, endpoint, raw, start, end, dependency=None, season=None):
            receipt = self.capture(ref, raw)
            references.append({'capture_id': receipt.id, 'receipt_hash': receipt.content_hash})
            entries.append(dict(capture_id=ref, endpoint=endpoint, bytes=receipt.data['size_bytes'],
                                sha256=receipt.data['sha256'], request_started_at_utc=start,
                                response_received_at_utc=end, depends_on_capture_id=dependency,
                                requested_season=season))

        add('schedule', 'schedules-basic', canonical_json([game()]),
            '2030-01-01T08:00:00+00:00', '2030-01-01T08:01:00+00:00', season='2030REG')
        for index, (received, rows) in enumerate(captures, start=1):
            end = instant(received)
            timeframe_ref = f'timeframe-{index}'
            timeframe = canonical_json({'ApiSeason': '2030REG', 'ApiWeek': '1'})
            add(timeframe_ref, 'timeframes-current', timeframe,
                (end - timedelta(minutes=4)).isoformat(), (end - timedelta(minutes=3)).isoformat())
            add(f'week-{index}', 'injuries-week', canonical_json(rows),
                (end - timedelta(minutes=1)).isoformat(), received, dependency=timeframe_ref)
        if change:
            change(entries)
        manifest = self.capture('acquisition', b'\n'.join(canonical_json(entry) for entry in entries))
        references.append({'capture_id': manifest.id, 'receipt_hash': manifest.content_hash})
        return dict(game_id=GID, cutoff=CUTOFF, evaluation_at=CUTOFF, evidence_policy='fictional-availability-history',
                    acquisition_capture_id=manifest.id), references

    def execute(self, bundle, *, worker=None, execution='subprocess'):
        inputs, refs = bundle
        worker = worker or CapturedAvailabilityHistoryWorker()
        return self.engine.run(self.adapter, inputs, worker=worker, allowed_workers=(worker.identity,),
                               execution=execution, capture_references=refs)

    def output(self, result):
        self.assertEqual(result['outcome'], 'pending_owner_approval', result['failure'])
        return result['result'].data['output']['availability_history_result']

    def owner_local_inputs(self, inputs):
        return dict(inputs, evidence_policy='owner-local-licensed-availability-history',
                    authorization_ref=self.authorization_ref)

    def execute_replay(self, bundle, decision):
        first = self.execute(bundle)
        self.output(first)
        self.engine.decide_approval(first['approval'].id, 'owner', decision, 'fictional replay fixture')
        self.assertEqual(self.ledger.task_state(first['task'].id), decision)
        replay = self.execute(bundle)
        self.output(replay)
        self.assertNotEqual(first['task'].id, replay['task'].id)
        self.assertNotEqual(first['attempt'].id, replay['attempt'].id)
        self.assertEqual(replay['task'].data['previous_task_id'], first['task'].id)
        self.assertEqual(replay['task'].data['task_key'], first['task'].data['task_key'])
        self.assertNotEqual(first['result'].content_hash, replay['result'].content_hash)
        self.assertEqual(content_hash(first['result'].data['output']),
                         content_hash(replay['result'].data['output']))
        for name in ('inputs', 'capture_references'):
            self.assertEqual(first['snapshot'].data[name], replay['snapshot'].data[name])
        for run in (first, replay):
            self.assertTrue(run['capture_verification'].data['passed'])
        return replay

    def test_owner_local_policy_changes_snapshot_label_only(self):
        inputs, refs = self.bundle([(EARLY, [injury()]), (LATE, [injury(status='Questionable')])])
        licensed = self.owner_local_inputs(inputs)
        fictional_run = self.execute((inputs, refs))
        licensed_run = self.execute((licensed, refs))
        self.output(fictional_run)
        self.output(licensed_run)
        self.assertEqual(fictional_run['result'].data['output'], licensed_run['result'].data['output'])
        fictional_snapshot = dict(fictional_run['snapshot'].data)
        licensed_snapshot = dict(licensed_run['snapshot'].data)
        self.assertEqual(fictional_snapshot.pop('inputs'), inputs)
        self.assertEqual(licensed_snapshot.pop('inputs'), licensed)
        self.assertEqual(fictional_snapshot.pop('data_quality'), 'fictional-controlled')
        self.assertEqual(licensed_snapshot.pop('data_quality'), 'owner-local-unreviewed')
        self.assertEqual(fictional_snapshot, licensed_snapshot)
        request = next(record for record in self.ledger.records.values()
                       if record.kind == 'execution_request'
                       and record.data['attempt_id'] == licensed_run['attempt'].id)
        self.assertEqual(request.data['packet']['inputs']['authorization_ref'], self.authorization_ref)

    def test_missing_malformed_and_fictional_authorization_ref_refuse_without_writes(self):
        inputs, refs = self.bundle([(EARLY, [injury()])])
        licensed = dict(inputs, evidence_policy='owner-local-licensed-availability-history')
        invalid = [licensed, dict(inputs, authorization_ref=self.authorization_ref)]
        invalid.extend(dict(licensed, authorization_ref=value) for value in (
            None, 20300109, '', '2030-1-09T12:34:56Z', '２０３０-01-09T12:34:56Z',
            '2030-02-30T12:34:56Z', '2030-01-09T24:34:56Z', '2030-01-09T12:34:60Z',
            '2030-01-09T12:34:56+00:00', '2030-01-09T12:34:56.0Z',
            '2030-01-09T12:34:56z', '2030-01-09T12:34:56Z ',
        ))
        before = tuple(self.ledger.records)
        for parameters in invalid:
            with self.subTest(parameters=parameters):
                with self.assertRaisesRegex(ValueError, '^AVAILABILITY_PARAMETERS_INVALID$'):
                    self.execute((parameters, refs))
                self.assertEqual(tuple(self.ledger.records), before)

    def test_replay_after_approval(self):
        self.execute_replay(self.bundle([(EARLY, [injury()])]), 'approved')

    def test_replay_after_rejection(self):
        self.execute_replay(self.bundle([(EARLY, [injury()])]), 'rejected')

    def test_replay_with_seven_weekly_captures_at_the_reference_limit(self):
        captures = [((instant(EARLY) + timedelta(minutes=index)).isoformat(), [injury()])
                    for index in range(7)]
        bundle = self.bundle(captures)
        self.assertEqual(len(bundle[1]), 16)
        replay = self.execute_replay(bundle, 'approved')
        output = self.output(replay)
        self.assertEqual(len(output['capture_citations']), 16)
        self.assertEqual(len(self.players(output)[101]['designation_history']), 7)

    def test_owner_local_replay_reuses_authorization_and_a_change_starts_a_distinct_task(self):
        inputs, refs = self.bundle([(EARLY, [injury()])])
        licensed = self.owner_local_inputs(inputs)
        replay = self.execute_replay((licensed, refs), 'approved')
        self.assertEqual(replay['snapshot'].data['inputs']['authorization_ref'], self.authorization_ref)
        distinct = self.execute((dict(licensed, authorization_ref='2030-01-09T12:34:57Z'), refs))
        self.output(distinct)
        self.assertNotEqual(distinct['task'].id, replay['task'].id)
        self.assertNotEqual(distinct['task'].data['task_key'], replay['task'].data['task_key'])
        self.assertIsNone(distinct['task'].data['previous_task_id'])

    def test_pending_identical_resubmission_records_duplicate_without_executing(self):
        bundle = self.bundle([(EARLY, [injury()])])
        first = self.execute(bundle)
        self.output(first)
        before = set(self.ledger.records)
        duplicate = self.execute(bundle)
        self.assertEqual(duplicate['outcome'], 'duplicate_of_existing_task')
        self.assertEqual(duplicate['task'].id, first['task'].id)
        self.assertIsNone(duplicate['attempt'])
        audit, = (record for record in self.ledger.records.values() if record.id not in before)
        self.assertEqual(audit.kind, 'duplicate_submission')
        self.assertEqual(audit.data['task_id'], first['task'].id)

    def test_pending_changed_payload_reference_records_conflict_without_executing(self):
        inputs, refs = self.bundle([(EARLY, [injury()])])
        replacement = self.capture('replacement-payload', canonical_json([injury(status='Questionable')]))
        first = self.execute((inputs, refs))
        self.output(first)
        changed = list(refs)
        changed[2] = {'capture_id': replacement.id, 'receipt_hash': replacement.content_hash}
        before = set(self.ledger.records)
        with self.assertRaisesRegex(ValueError, '^capture_reference_conflict$'):
            self.execute((inputs, changed))
        audit, = (record for record in self.ledger.records.values() if record.id not in before)
        self.assertEqual(audit.kind, 'capture_reference_conflict')
        self.assertEqual(audit.data['task_id'], first['task'].id)

    def assert_worker_failure(self, result, code):
        self.assertEqual(result['outcome'], 'blocked_worker_failure')
        self.assertEqual(result['failure'].data['error']['message'], code)
        self.assertEqual(result['results'], ())
        self.assertTrue(result['capture_verification'].data['passed'])

    @staticmethod
    def players(output):
        return {row['identity'][1]: row for row in output['option_c_report']['players']}

    def test_three_captures_keep_history_and_citations_with_pinned_hash(self):
        a, b, c = injury(1, 101, 10), injury(2, 102, 20), injury(3, 103, 20)
        bundle = self.bundle([(EARLY, [a, b, c]), (MID, [dict(a, Status='Doubtful'), b, c]),
                              (LATE, [dict(a, Status='Questionable'), dict(c, Status=None)])])
        output = self.output(self.execute(bundle))
        players = self.players(output)
        self.assertEqual([players[i]['current']['state'] for i in (101, 102, 103)],
                         ['ESTABLISHED', 'NOT_ESTABLISHED_ABSENT', 'NOT_ESTABLISHED_WITHHELD'])
        self.assertEqual([item['captured_at'] for item in players[101]['designation_history']], [EARLY, MID, LATE])
        self.assertEqual(players[102]['last_observed']['designation'], 'Out')
        self.assertEqual(players[103]['last_observed']['captured_at'], MID)
        self.assertEqual({entry['capture_id'] for entry in output['capture_citations']},
                         {entry['capture_id'] for entry in bundle[1]})
        self.assertEqual([entry['capture_id'] for entry in output['capture_citations']
                          if (entry['acquisition_capture_ref'] or '').startswith('timeframe-')],
                         sorted(bundle[1][index]['capture_id'] for index in (1, 3, 5)))
        self.assertEqual(content_hash(output),
                         '1d31a9c6441d4bc37bd0506b44ff763dfdde841f729b97b32f2ac20762f0535a')

    def test_identical_weekly_payloads_keep_each_declared_time_and_pair_by_id(self):
        for moments in ((EARLY, LATE), (EARLY, MID, LATE)):
            with self.subTest(captures=len(moments)):
                self.new_ledger()
                bundle = self.bundle([(moment, [injury()]) for moment in moments])
                output = self.output(self.execute(bundle))
                history = self.players(output)[101]['designation_history']
                self.assertEqual([item['captured_at'] for item in history], list(moments))
                self.assertEqual([item['capture_ref'] for item in history],
                                 [f'week-{i}' for i in range(1, len(moments) + 1)])
                weekly_citations = [entry['capture_id'] for entry in output['capture_citations']
                                    if (entry['acquisition_capture_ref'] or '').startswith('week-')]
                self.assertEqual(weekly_citations, sorted(ref['capture_id'] for ref in bundle[1][2:-1:2]))

    def test_identical_payload_count_mismatch_refuses_with_fixed_code(self):
        captures = [(moment, [injury()]) for moment in (EARLY, MID, LATE)]

        def wrong_multiplicity(entries):
            timeframe = entries[1]
            entries[-1].update(bytes=timeframe['bytes'], sha256=timeframe['sha256'])

        result = self.execute(self.bundle(captures, wrong_multiplicity))
        self.assert_worker_failure(result, 'ACQUISITION_PAYLOAD_MISMATCH')

    def test_identical_history_has_same_output_hash_on_two_fresh_ledgers(self):
        captures = [(moment, [injury()]) for moment in (EARLY, MID, LATE)]
        first = self.output(self.execute(self.bundle(captures)))
        self.new_ledger()
        inputs, refs = self.bundle(captures)
        second = self.output(self.execute((inputs, list(reversed(refs)))))
        self.assertEqual(content_hash(first), content_hash(second))

    def test_exact_allowlist_gives_neither_production_identity_the_test_switch(self):
        switch = 'RIPLEY_ENABLE_TEST_WORKERS'
        expected = {'SystemRoot': os.environ['SystemRoot']} if os.name == 'nt' and 'SystemRoot' in os.environ else {}
        with patch.dict(os.environ, {switch: '1'}):
            for worker in (CapturedAvailabilityWorker, CapturedAvailabilityHistoryWorker):
                self.assertEqual(_evidence_worker_environment(worker.identity), expected)
            for identity in ('test-availability-worker', GuardWorker.identity):
                self.assertEqual(_evidence_worker_environment(identity), dict(expected, **{switch: '1'}))
                self.assertEqual(_evidence_worker_environment(identity.upper()), expected)
                self.assertEqual(_evidence_worker_environment(identity + '-extra'), expected)

    def test_later_probable_preserves_supplier_observation(self):
        a = injury()
        output = self.output(self.execute(self.bundle([(EARLY, [a]), (LATE, [dict(a, Status='Probable')])])))
        player = self.players(output)[101]
        self.assertEqual(player['current']['state'], 'NOT_ESTABLISHED_UNACCEPTED')
        self.assertEqual(player['last_observed']['designation'], 'Out')
        self.assertIn(b'Probable', canonical_json(player['supplier_observations']))

    def test_mixed_row_only_affects_one_player(self):
        a, b = injury(), injury(2, 102, 20)
        captures = [(EARLY, [a, b]), (LATE, [a, b, injury(3, 101, 10, None)])]
        players = self.players(self.output(self.execute(self.bundle(captures))))
        self.assertEqual(players[101]['issue'], 'MIXED_ROW_STATE_UNRESOLVED')
        self.assertEqual(players[101]['last_observed']['designation'], 'Out')
        self.assertEqual(players[102]['current']['state'], 'ESTABLISHED')

    def test_after_cutoff_is_cited_but_not_latest_or_current(self):
        a = injury()
        after = (instant(CUTOFF) + timedelta(minutes=1)).isoformat()
        output = self.output(self.execute(self.bundle([(EARLY, [a]), (after, [dict(a, Status='Doubtful')])])))
        self.assertEqual(output['option_c_report']['latest_capture_ref'], 'week-1')
        self.assertEqual(self.players(output)[101]['current']['designation']['designation'], 'Out')
        self.assertIn('week-2', {entry['acquisition_capture_ref'] for entry in output['capture_citations']})

    def test_zero_and_eight_weekly_captures_refuse_before_ledger_writes(self):
        eight = [((instant(EARLY) + timedelta(minutes=i)).isoformat(), [injury(i+1)]) for i in range(8)]
        for captures in ([], eight):
            with self.subTest(weekly=len(captures)):
                bundle = self.bundle(captures)
                before = tuple(self.ledger.records)
                with self.assertRaises(ValueError):
                    self.execute(bundle)
                self.assertEqual(tuple(self.ledger.records), before)

    def test_duplicate_reference_and_missing_acquisition_refuse_before_writes(self):
        inputs, refs = self.bundle([(EARLY, [injury()])])
        before = tuple(self.ledger.records)
        for bundle in ((inputs, [refs[0], *refs]), (dict(inputs, acquisition_capture_id=str(uuid.uuid4())), refs),
                       (dict(inputs, evidence_policy='real'), refs)):
            with self.assertRaises(ValueError):
                self.execute(bundle)
        self.assertEqual(tuple(self.ledger.records), before)

    def test_unlisted_payload_and_duplicate_entry_are_fixed_worker_failures(self):
        for change, expected in ((lambda entries: entries.pop(), 'ACQUISITION_PAYLOAD_MISMATCH'),
                                 (lambda entries: entries.append(entries[0]), 'ACQUISITION_RECORD_INVALID')):
            with self.subTest(expected=expected):
                result = self.execute(self.bundle([(EARLY, [injury()])], change))
                self.assert_worker_failure(result, expected)

    def test_invalid_roles_and_history_refusal_are_fixed_worker_failures(self):
        def break_link(entries):
            entries[-1]['depends_on_capture_id'] = 'schedule'

        invalid = self.execute(self.bundle([(EARLY, [injury()])], break_link))
        self.assert_worker_failure(invalid, 'AVAILABILITY_HISTORY_BUNDLE_INVALID')
        withheld = self.execute(self.bundle([(EARLY, [injury(status=None)])]))
        self.assert_worker_failure(withheld, 'HISTORY_NO_ADMITTED_OBSERVATIONS')

    def test_governed_kickoff_boundary(self):
        cases = [
            ('before', CUTOFF, CUTOFF),
            ('equal', KICKOFF, KICKOFF),
            ('after', '2030-01-01T17:01:00+00:00', '2030-01-01T17:01:00+00:00'),
            ('cutoff_equal', CUTOFF, KICKOFF),
            ('cutoff_after', CUTOFF, '2030-01-01T17:01:00+00:00'),
        ]
        for label, evaluation, cutoff in cases:
            with self.subTest(case=label, evaluation=evaluation, cutoff=cutoff):
                inputs, refs = self.bundle([(EARLY, [injury()]), (LATE, [injury(status='Questionable')])])
                inputs.update(evaluation_at=evaluation, cutoff=cutoff)
                run = self.execute((inputs, refs))
                if label in ('equal', 'after', 'cutoff_after'):
                    self.assert_worker_failure(run, 'INVALID_CUTOFF' if label == 'cutoff_after'
                                               else 'SCHEDULED_KICKOFF_ELAPSED')
                    self.assert_no_governed_finding(run)
                else:
                    self.output(run)
                    self.assertIsNotNone(run['evidence'])
                    self.assertIsNotNone(run['approval'])

    def assert_no_governed_finding(self, run):
        self.assertIsNone(run['result'])
        self.assertIsNone(run['evidence'])
        self.assertIsNone(run['approval'])
        self.assertEqual(self.ledger.task_state(run['task'].id), 'blocked')
        self.assertFalse(any(r.kind in ('result', 'evidence', 'approval')
                             and r.data.get('task_id') == run['task'].id
                             for r in self.ledger.records.values()))

    def test_governed_game_absent_from_selected_week(self):
        inputs, refs = self.bundle([(EARLY, [injury()])])
        inputs['game_id'] = GID + 1
        run = self.execute((inputs, refs))
        self.assert_worker_failure(run, 'ASSEMBLY_GAME_UNSUPPORTED')
        self.assert_no_governed_finding(run)

    def test_inline_and_mock_worker_refuse_before_ledger_writes(self):
        bundle = self.bundle([(EARLY, [injury()])])
        before = tuple(self.ledger.records)
        with self.assertRaisesRegex(ValueError, 'requires subprocess'):
            self.execute(bundle, execution='inline')
        with self.assertRaisesRegex(ValueError, '^WORKER_EVIDENCE_KIND_MISMATCH$'):
            self.execute(bundle, worker=MockWorker())
        self.assertEqual(tuple(self.ledger.records), before)

    def test_network_guard_and_parent_canaries_in_real_subprocesses(self):
        popen = subprocess.Popen
        streams = []

        def launch(*args, **kwargs):
            expected = {'SystemRoot': os.environ['SystemRoot']} if os.name == 'nt' and 'SystemRoot' in os.environ else {}
            if len(streams) == 1:
                expected['RIPLEY_ENABLE_TEST_WORKERS'] = '1'
            self.assertEqual(kwargs['env'], expected)
            process = popen(*args, **kwargs)
            communicate = process.communicate

            def recorded_communicate(*args, **kwargs):
                result = communicate(*args, **kwargs)
                streams.append(result)
                return result

            process.communicate = recorded_communicate
            return process

        with patch.dict(os.environ, dict(CANARIES, RIPLEY_ENABLE_TEST_WORKERS='1')):
            with patch('ripley.isolation.subprocess.Popen', side_effect=launch):
                self.output(self.execute(self.bundle([(EARLY, [injury()])])))
                result = self.execute(self.bundle([(MID, [injury()])]), worker=GuardWorker())
        self.assertEqual(result['outcome'], 'blocked_host_failure')
        self.assertIn('network_guard_attempts=1', str(result['failure'].data['diagnostics']))
        self.assertEqual(result['results'], ())
        self.assertEqual(len(streams), 2)
        ledger_bytes = canonical_json(tuple(record.data for record in self.ledger.records.values()))
        for value in CANARIES.values():
            self.assertNotIn(value.encode(), ledger_bytes)
            for stdout, stderr in streams:
                self.assertNotIn(value.encode(), stdout + stderr)
