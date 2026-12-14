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
from ripley.player_availability_hosting import (CapturedAvailabilityHistoryAdapter,
    CapturedAvailabilityHistoryWorker, TestAvailabilityHistoryWorker as GuardWorker)
from ripley.storage import SQLiteLedger
from test_captured_availability_worker import CANARIES
from test_sportsdataio_history_assembler import CUTOFF, EARLY, GID, LATE, MID, game, injury


class CapturedAvailabilityHistoryTests(unittest.TestCase):
    def setUp(self):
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
        with patch('ripley.storage.uuid.uuid4', return_value=uuid.UUID(int=self.serial)):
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
            # Distinct verified bytes, with the same fictional timeframe scope.
            timeframe = canonical_json({'ApiSeason': '2030REG', 'ApiWeek': '1'}) + b' ' * index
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
        self.assertEqual(content_hash(output),
                         'ad4ff840f586bddda515afed059e6c69d6baad64f4e78b3d1baf8f37f3f4214f')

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
