"""Fictional tests. All capture bytes are generated in memory."""
import hashlib
import json
import unittest
from unittest.mock import patch

from ripley.player_availability_domain import normalize_case
from ripley import sportsdataio_schedule_adapter as adapter
from ripley.sportsdataio_injury_reader import (
    CaptureDescriptor, ReaderError, assemble_fictional_case, read_weekly_capture,
)
from ripley.sportsdataio_partition_assembler import assemble_partitioned_case, _assemble_selection

START = '2030-01-01T10:00:00+00:00'
TF_RECEIVED = '2030-01-01T10:01:00+00:00'
REQUEST = '2030-01-01T10:02:00+00:00'
RECEIVED = '2030-01-01T10:03:00+00:00'
CUTOFF = '2030-01-01T10:04:00+00:00'
KICKOFF = '2030-01-01T17:00:00+00:00'
POLICY = {'availability_by_capture': True}
TIMES = dict(cutoff=CUTOFF, evaluation_at=CUTOFF)


def body(value):
    raw = json.dumps(value).encode()
    return raw, len(raw), hashlib.sha256(raw).hexdigest()


def weekly(*rows):
    raw, size, digest = body(rows)
    timeframe, tf_size, tf_digest = body({'ApiSeason': '2030REG', 'ApiWeek': '1'})
    return read_weekly_capture(
        raw, CaptureDescriptor('fictional-week', 'injuries-week', size, digest,
                               REQUEST, RECEIVED, 'fictional-timeframe'),
        timeframe, CaptureDescriptor('fictional-timeframe', 'timeframes-current',
                                     tf_size, tf_digest, START, TF_RECEIVED),
    )


def schedule(*rows):
    raw, size, digest = body(rows)
    return adapter.read_schedule_capture(raw, adapter.ScheduleDescriptor(
        'fictional-schedule', 'schedules-basic', size, digest, REQUEST, RECEIVED, '2030REG'))


def injury(iid, team, **fields):
    return dict(dict(InjuryID=iid, PlayerID=iid+100, Season=2030, SeasonType=1, Week=1,
                     TeamID=team, Team=f'F{team}', Status='Out'), **fields)


def game(gid, home, away, **fields):
    return dict(dict(GameID=gid, Season=2030, SeasonType=1, Week=1, HomeTeamID=home,
                     AwayTeamID=away, HomeTeam=f'F{home}', AwayTeam=f'F{away}',
                     DateTimeUTC=KICKOFF, Canceled=False, Deleted=False), **fields)


def bye(team):
    return game(None, team, None, AwayTeam='BYE', DateTimeUTC=None, Canceled=None, Status=None)


def assemble(batch, part, gid, policy=POLICY):
    return assemble_partitioned_case(batch, part, gid, evidence_policy=policy)


def partition(batch, snapshot, **times):
    return adapter.partition_batch_games(batch, snapshot, **(TIMES | times))


class TestPartition(unittest.TestCase):
    def test_interleaved_withheld_and_original_observation_provenance(self):
        batch = weekly(injury(1, 10), injury(2, 20, Status=None), injury(3, 11))
        part = partition(batch, schedule(game(100, 10, 11), game(200, 20, 21)))
        self.assertEqual(tuple(part.games), (100, 200))
        self.assertEqual(part.games[100].provenance['weekly_record_linkage'], ((1, 1, 10), (3, 3, 11)))
        self.assertEqual(part.games[200].provenance['weekly_record_linkage'], ((2, 2, 20),))
        self.assertEqual(part.withheld_status_counts, {100: 0, 200: 1})
        self.assertEqual(part.games[200].diagnostics, ('NO_DESIGNATION_OBSERVATIONS',))
        with self.assertRaisesRegex(ReaderError, '^ASSEMBLY_GAME_INELIGIBLE$'):
            assemble(batch, part, 200)
        case, metadata = assemble(batch, part, 100)
        self.assertEqual(metadata['selected_row_ordinals'], (1, 3))
        self.assertEqual(metadata['unselected_batch_row_count'], 1)
        self.assertEqual(metadata['withheld_status_row_count'], 0)
        self.assertEqual(len(case['snapshots']), 1)
        self.assertEqual(case['snapshots'][0]['captured_at'], RECEIVED)
        self.assertIs(case['snapshots'][0]['complete'], False)
        for actual, original in zip(case['observations'], batch.observations, strict=True):
            for key in ('observation_id', 'evidence_locator', 'derivation_reference'):
                self.assertEqual(actual[key], original[key])
        normalize_case(case)

    def test_bucket_reconciliation(self):
        snapshot = schedule(game(100, 10, 11), game(200, 30, 31), game(300, 30, 32), bye(20))
        batch = weekly(injury(1, 10), injury(2, 20), injury(3, 99), injury(4, 30))
        part = partition(batch, snapshot)
        self.assertEqual(tuple(part.games), (100,))
        self.assertEqual([(r.row_ordinal, r.reason) for r in part.on_bye], [(2, 'TEAM_ON_BYE')])
        self.assertEqual([(r.row_ordinal, r.reason) for r in part.no_game], [(3, 'GAME_NOT_FOUND')])
        self.assertEqual([(r.row_ordinal, r.reason) for r in part.ambiguous],
                         [(4, 'GAME_ASSOCIATION_AMBIGUOUS')])
        reconcile = adapter._reconcile_partition
        for change in (lambda links: links[:-1], lambda links: links[:-1] + links[:1]):
            with patch.object(adapter, '_reconcile_partition',
                              side_effect=lambda rows, links: reconcile(rows, change(links))):
                with self.assertRaisesRegex(adapter.ScheduleError, '^PARTITION_RECONCILIATION_FAILED$'):
                    partition(batch, snapshot)

    def test_whole_partition_refusals(self):
        snapshot = schedule(game(100, 10, 11), game(200, 20, 21))
        for bad, diagnostic in ((injury(2, 20, Team='WRONG'), 'TEAM_ID_KEY_MISMATCH'),
                                (injury(2, 20, TeamID=None), 'TEAM_ID_MISSING'),
                                (injury(2, 20, Status=5), 'BATCH_BLOCKING_DIAGNOSTIC')):
            with self.subTest(diagnostic=diagnostic):
                with self.assertRaisesRegex(adapter.ScheduleError, f'^{diagnostic}$'):
                    partition(weekly(injury(1, 10), bad), snapshot)
        with self.assertRaisesRegex(adapter.ScheduleError, '^TEAM_GAME_BYE_CONFLICT$'):
            partition(weekly(injury(1, 10)), schedule(game(100, 10, 11), bye(11)))
        with self.assertRaisesRegex(adapter.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
            partition(weekly(injury(1, 10)), None)

    def test_single_game_matches_existing_paths(self):
        batch = weekly(injury(1, 10), injury(2, 11, Status=None))
        snapshot = schedule(game(100, 10, 11))
        part = partition(batch, snapshot)
        expected = adapter.resolve_batch_game(batch, snapshot, **TIMES)
        self.assertEqual(part.games[100], expected)
        case, metadata = assemble(batch, part, 100)
        expected_case, expected_metadata = assemble_fictional_case(
            batch, game_context=expected.game_context, cutoff=CUTOFF, evidence_policy=POLICY)
        self.assertEqual(case, expected_case)
        self.assertEqual(metadata['withheld_status_row_count'], expected_metadata['withheld_status_row_count'])
        normalize_case(case)
        with self.assertRaisesRegex(ReaderError, '^ASSEMBLY_PARTITION_MISMATCH$'):
            assemble(weekly(injury(1, 10), injury(2, 11, Status=None)), part, 100)

    def test_per_game_eligibility_and_assembly_validation(self):
        batch = weekly(injury(1, 10), injury(2, 20), injury(3, 30), injury(4, 31, Status=None),
                       injury(5, 40))
        snapshot = schedule(game(100, 10, 11, Canceled=True),
                            game(200, 20, 21, DateTimeUTC=CUTOFF),
                            game(300, 30, 31), game(400, 40, 41))
        part = partition(batch, snapshot)
        self.assertEqual(part.games[100].diagnostics, ('GAME_CANCELED',))
        self.assertEqual(part.games[200].diagnostics, ('SCHEDULED_KICKOFF_ELAPSED',))
        for gid in (300, 400):
            case, metadata = assemble(batch, part, gid)
            self.assertEqual(metadata['withheld_status_row_count'], int(gid == 300))
            normalize_case(case)
        with self.assertRaisesRegex(ReaderError, '^ASSEMBLY_EVIDENCE_POLICY_INVALID$'):
            assemble(batch, part, 300, {'availability_by_capture': 1})
        self.assertEqual(part.cutoff, CUTOFF)
        self.assertEqual(part.evaluation_at, CUTOFF)
        self.assertEqual(assemble(batch, part, 300)[0]['cutoff'], part.cutoff)
        with self.assertRaises(TypeError):
            assemble_partitioned_case(batch, part, 300, cutoff='2030-01-02T10:04:00+00:00', evidence_policy=POLICY)

    def test_shuffled_capture_uses_its_own_source_ordinals(self):
        rows = (injury(1, 10), injury(2, 20), injury(3, 11))
        snapshot = schedule(game(100, 10, 11), game(200, 20, 21))
        original, shuffled = (partition(weekly(*order), snapshot)
                              for order in (rows, (rows[2], rows[0], rows[1])))
        self.assertEqual(tuple(original.games), tuple(shuffled.games))
        for gid in original.games:
            old, new = (p.games[gid].provenance['weekly_record_linkage'] for p in (original, shuffled))
            self.assertEqual([(iid, tid) for iid, _, tid in old],
                             [(iid, tid) for iid, _, tid in new])
        self.assertEqual(shuffled.games[100].provenance['weekly_record_linkage'],
                         ((1, 2, 10), (3, 1, 11)))

    def test_selection_path_equivalent_to_merged_assembler(self):
        batch = weekly(injury(1, 10), injury(2, 11, Status=None), injury(3, 11))
        part = partition(batch, schedule(game(100, 10, 11)))
        game_result = part.games[100]
        expected, _ = assemble_fictional_case(batch, game_context=game_result.game_context,
            cutoff=part.cutoff, evidence_policy=POLICY)
        selected = _assemble_selection(batch, game_result.game_context, part.cutoff,
            POLICY, iter(batch.observations))
        self.assertEqual(selected, expected)
