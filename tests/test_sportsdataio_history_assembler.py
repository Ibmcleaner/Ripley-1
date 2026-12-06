"""Fictional history tests. Overlay this proof on the accepted Ripley checkout."""
from itertools import permutations
import hashlib
import json
import unittest
from unittest.mock import patch

from ripley.player_availability_domain import normalize_case
from ripley.sportsdataio_history_assembler import assemble_game_history
from ripley.sportsdataio_injury_reader import CaptureDescriptor, read_weekly_capture
from ripley.sportsdataio_partition_assembler import assemble_partitioned_case
from ripley.sportsdataio_schedule_adapter import (
    ScheduleDescriptor, partition_batch_games, read_schedule_capture,
)

GID = 100
TF_START = '2030-01-01T08:00:00+00:00'
TF_END = '2030-01-01T08:01:00+00:00'
START = '2030-01-01T09:00:00+00:00'
EARLY = '2030-01-01T10:00:00+00:00'
MID = '2030-01-01T11:00:00+00:00'
LATE = '2030-01-01T12:00:00+00:00'
CUTOFF = '2030-01-01T13:00:00+00:00'
KICKOFF = '2030-01-01T17:00:00+00:00'
POLICY = {'availability_by_capture': True}


def body(value):
    data = json.dumps(value).encode()
    return data, len(data), hashlib.sha256(data).hexdigest()


def game(gid=GID, home=10, away=20, **changes):
    return dict(dict(GameID=gid, HomeTeamID=home, AwayTeamID=away, HomeTeam=f'F{home}',
        AwayTeam=f'F{away}', Season=2030, SeasonType=1, Week=1, DateTimeUTC=KICKOFF,
        Canceled=False, Deleted=False), **changes)


def bye(team):
    return game(None, team, None, AwayTeam='BYE', DateTimeUTC=None, Canceled=None, Status=None)


def injury(iid=1, player=101, team=10, status='Out', week=1):
    return dict(InjuryID=iid, PlayerID=player, TeamID=team, Team=f'F{team}',
                Status=status, Season=2030, SeasonType=1, Week=week)


def snapshot(*rows, ref='fictional-schedule', received=TF_END):
    data, size, digest = body(rows)
    return read_schedule_capture(data, ScheduleDescriptor(ref, 'schedules-basic',
        size, digest, TF_START, received, '2030REG'))


def capture(schedule, ref, receipt, *rows, cutoff=CUTOFF, evaluation=CUTOFF, week=1):
    data, size, digest = body(rows)
    tf, tf_size, tf_digest = body({'ApiSeason': '2030REG', 'ApiWeek': str(week)})
    tf_ref = ref + '-timeframes'
    batch = read_weekly_capture(
        data, CaptureDescriptor(ref, 'injuries-week', size, digest, START, receipt, tf_ref),
        tf, CaptureDescriptor(tf_ref, 'timeframes-current', tf_size, tf_digest, TF_START, TF_END))
    return schedule, partition_batch_games(batch, schedule, cutoff=cutoff, evaluation_at=evaluation)


def history(*pairs, policy=POLICY):
    return assemble_game_history(pairs, GID, evidence_policy=policy)


def source_case(pair):
    part = pair[1]
    return assemble_partitioned_case(part._batch, part, GID, evidence_policy=POLICY)[0]


def governing(result, player=101):
    return next(item for item in result['governing'] if item['player_id'] == player)


class TestHistory(unittest.TestCase):
    def setUp(self):
        self.schedule = snapshot(game(), game(200, 30, 40), bye(50))
        self.early = capture(self.schedule, 'c-early', EARLY, injury())

    def latest(self, *rows, **kwargs):
        return capture(self.schedule, 'c-late', LATE, *rows, **kwargs)

    def test_three_captures_latest_governs_and_supersedes(self):
        mid = capture(self.schedule, 'c-mid', MID, injury())
        late = self.latest(injury())
        case, metadata = history(late, self.early, mid)
        normalized = normalize_case(case)
        ids = [obs['observation_id'] for obs in case['observations']]
        self.assertEqual(governing(normalized)['observation_id'], ids[2])
        self.assertEqual(normalized['superseded'],
                         [{'earlier': ids[0], 'later': ids[1]}, {'earlier': ids[1], 'later': ids[2]}])
        self.assertEqual([entry['capture_ref'] for entry in metadata['captures']],
                         ['c-early', 'c-mid', 'c-late'])
        self.assertTrue(all(s['complete'] is False for s in case['snapshots']))

    def test_later_changed_status_and_stable_game(self):
        late = self.latest(injury(status='Doubtful'))
        case, _ = history(self.early, late)
        self.assertEqual(case['game'], source_case(self.early)['game'])
        result = normalize_case(case)
        oid = governing(result)['observation_id']
        self.assertEqual(next(v['literal_value'] for v in result['values']
                              if v['observation_id'] == oid), 'Doubtful')

    def test_earlier_player_absent_in_later_game_capture(self):
        case, meta = history(self.early, self.latest(injury(2, 102, 20)))
        result = normalize_case(case)
        self.assertEqual(governing(result)['observation_id'], case['observations'][0]['observation_id'])
        self.assertEqual(meta['governing_players_not_in_latest'], (('SPORTSDATAIO/PlayerID', 101, 'F10'),))
        self.assertNotIn('ABSENT_FROM_LATER_REPORT', {flag['code'] for flag in result['flags']})
        self.assertEqual(governing(result, 102)['captured_at'], LATE)

    def test_after_cutoff_and_after_kickoff_exclusion(self):
        baseline, _ = history(self.early)
        for receipt in ('2030-01-01T14:00:00+00:00', '2030-01-01T18:00:00+00:00'):
            late = capture(self.schedule, 'c-future', receipt, injury(status='Questionable'))
            case, meta = history(late, self.early)
            self.assertEqual(case, baseline)
            self.assertEqual(meta['captures'][1]['disposition'], 'AFTER_CUTOFF')
            self.assertEqual(meta['after_cutoff_count'], 1)

    def test_schedule_after_evaluation_refuses_history(self):
        schedule = snapshot(game(), received=MID)
        pair = capture(schedule, 'c1', LATE, injury(), evaluation=EARLY)
        with self.assertRaisesRegex(ValueError, '^SCHEDULE_AFTER_EVALUATION$'):
            history(pair)

    def test_game_chronology_and_kickoff_refusals(self):
        for changes, code in (({'Canceled': True}, 'GAME_CANCELED'),
                              ({'Deleted': True}, 'GAME_DELETED'),
                              ({'DateTimeUTC': None}, 'KICKOFF_MISSING'),
                              ({'DateTimeUTC': 'invalid'}, 'KICKOFF_INVALID'),
                              ({'DateTimeUTC': CUTOFF}, 'SCHEDULED_KICKOFF_ELAPSED')):
            with self.subTest(code=code):
                pair = capture(snapshot(game(**changes)), 'c1', EARLY, injury())
                with self.assertRaisesRegex(ValueError, f'^{code}$'):
                    history(pair)

    def test_every_permutation_produces_identical_case_and_metadata(self):
        mid = capture(self.schedule, 'c-mid', MID, injury(status='Questionable'))
        late = self.latest(injury(status='Doubtful'))
        expected = history(self.early, mid, late)
        for ordering in permutations((self.early, mid, late)):
            self.assertEqual(history(*ordering), expected)

    def test_same_capture_conflicting_statuses(self):
        pair = self.latest(injury(), injury(2, 101, 10, 'Doubtful'))
        case, _ = history(pair)
        result = normalize_case(case)
        self.assertIn('UNRESOLVED_CONFLICT', {flag['code'] for flag in result['flags']})
        self.assertIsNone(governing(result)['observation_id'])

    def test_schedule_reference_mismatch(self):
        pair = capture(snapshot(game(), ref='different'), 'c2', LATE, injury())
        with self.assertRaisesRegex(ValueError, '^HISTORY_SCHEDULE_REFERENCE_MISMATCH$'):
            history(self.early, pair)

    def test_schedule_hash_mismatch(self):
        pair = capture(snapshot(game()), 'c2', LATE, injury())
        with self.assertRaisesRegex(ValueError, '^HISTORY_SCHEDULE_HASH_MISMATCH$'):
            history(self.early, pair)

    def test_cutoff_evaluation_and_scope_mismatch(self):
        for pair, code in (
            (self.latest(injury(), cutoff='2030-01-01T14:00:00+00:00'), 'HISTORY_CUTOFF_MISMATCH'),
            (self.latest(injury(), evaluation=LATE), 'HISTORY_EVALUATION_MISMATCH'),
            (self.latest(injury(week=2), week=2), 'HISTORY_SCOPE_MISMATCH'),
        ):
            with self.subTest(code=code):
                with self.assertRaisesRegex(ValueError, f'^{code}$'):
                    history(self.early, pair)

    def test_latest_bye_no_rows_records_every_governing_player(self):
        case, meta = history(self.early, self.latest(injury(2, 102, 50)))
        self.assertEqual(case, source_case(self.early))
        self.assertEqual(meta['captures'][1]['disposition'], 'NO_ROWS_FOR_GAME')
        self.assertEqual(meta['governing_players_not_in_latest'], (('SPORTSDATAIO/PlayerID', 101, 'F10'),))
        self.assertEqual(meta['governing_players_withheld_in_latest'], ())

    def test_latest_withheld_only_is_metadata_and_no_snapshot(self):
        pair = self.latest(injury(status=None))
        case, meta = history(self.early, pair)
        self.assertEqual(case, source_case(self.early))
        self.assertEqual(meta['governing_players_withheld_in_latest'],
                         (('SPORTSDATAIO/PlayerID', 101, 'F10'),))
        self.assertEqual(meta['governing_players_not_in_latest'], ())
        self.assertEqual(meta['captures'][1]['disposition'], 'ADMITTED_NO_OBSERVATIONS')
        self.assertEqual(meta['captures'][1]['selected_row_ordinals'], (1,))
        self.assertEqual(meta['captures'][1]['withheld_status_row_count'], 1)

    def test_no_admitted_observations_refuses(self):
        for pair in (self.latest(injury(status=' ')), self.latest(injury(2, 102, 50))):
            with self.assertRaisesRegex(ValueError, '^HISTORY_NO_ADMITTED_OBSERVATIONS$'):
                history(pair)
        with self.assertRaisesRegex(ValueError, '^HISTORY_NO_ADMITTED_OBSERVATIONS$'):
            history(self.early, policy={'availability_by_capture': False})

    def test_ambiguous_row_on_requested_team_refuses_even_without_game_entry(self):
        schedule = snapshot(game(), game(200, 10, 30))
        ambiguous = capture(schedule, 'c2', LATE, injury())
        earlier = capture(schedule, 'c1', EARLY, injury(2, 102, 20))
        for pairs in ((ambiguous,), (earlier, ambiguous)):
            with self.assertRaisesRegex(ValueError, '^HISTORY_ASSOCIATION_AMBIGUOUS$'):
                history(*pairs)

    def test_unrelated_ambiguity_does_not_affect_case(self):
        schedule = snapshot(game(), game(200, 30, 40), game(300, 30, 60))
        pair = capture(schedule, 'c1', EARLY, injury(), injury(2, 102, 30))
        self.assertEqual(history(pair)[0], source_case(pair))

    def test_unsupported_status_is_stage_a_flag(self):
        case, _ = history(self.early, self.latest(injury(status='fictional unsupported')))
        self.assertIn('UNSUPPORTED_VALUE', {flag['code'] for flag in normalize_case(case)['flags']})

    def test_observations_and_provenance_are_from_accepted_cases(self):
        late = self.latest(injury(2, 102, 20), injury(3, 103, 30))
        before = [source_case(pair) for pair in (self.early, late)]
        case, meta = history(self.early, late)
        self.assertEqual(case['observations'], [obs for single in before for obs in single['observations']])
        self.assertEqual(case['snapshots'], [s for single in before for s in single['snapshots']])
        self.assertEqual(before, [source_case(pair) for pair in (self.early, late)])
        self.assertEqual(meta['captures'][1]['weekly_record_linkage'], ((2, 1, 20),))
        self.assertEqual(meta['captures'][1]['timeframe_dependency_ref'], 'c-late-timeframes')
        self.assertEqual(meta['schedule_sha256'], self.schedule.descriptor.expected_sha256)

    def test_single_capture_matches_assembly(self):
        self.assertEqual(history(self.early)[0], source_case(self.early))

    def test_duplicate_capture_and_equal_instant(self):
        same = capture(self.schedule, 'c-early', LATE, injury())
        with self.assertRaisesRegex(ValueError, '^HISTORY_DUPLICATE_CAPTURE_REFERENCE$'):
            history(self.early, same)
        same_time = capture(self.schedule, 'different', '2030-01-01T11:00:00+01:00', injury())
        with self.assertRaisesRegex(ValueError, '^HISTORY_DUPLICATE_RECEIPT$'):
            history(self.early, same_time)

    def test_explicit_pair_mismatch_refuses(self):
        with self.assertRaisesRegex(ValueError, '^ASSEMBLY_PARTITION_MISMATCH$'):
            history((snapshot(game()), self.early[1]))

    def test_inconsistent_game_context_refuses(self):
        case = source_case(self.early)
        bad_case = dict(case, game=dict(case['game'], clubs=['fictional', 'other']))
        with patch('ripley.sportsdataio_history_assembler.assemble_partitioned_case',
                   return_value=(bad_case, {})):
            with self.assertRaisesRegex(ValueError, '^HISTORY_GAME_CONTEXT_CONFLICT$'):
                history(self.early)


    def test_after_cutoff_requested_team_ambiguity_cannot_affect_history(self):
        schedule = snapshot(game(), game(200, 10, 30))
        earlier = capture(schedule, 'c1', EARLY, injury(2, 102, 20))
        later = capture(schedule, 'c2', '2030-01-01T14:00:00+00:00', injury())
        self.assertTrue(later[1].ambiguous)
        self.assert_cutoff_keeps_history((earlier,), later)

    def test_after_cutoff_only_blank_statuses_cannot_affect_history(self):
        admitted = self.latest(injury(status=None), injury(2, 102, 20))
        later = capture(self.schedule, 'c-future', '2030-01-01T14:00:00+00:00',
                        injury(2, 102, 20, status=''))
        self.assertEqual(later[1].games[GID].diagnostics, ('NO_DESIGNATION_OBSERVATIONS',))
        self.assert_cutoff_keeps_history((self.early, admitted), later)

    def assert_cutoff_keeps_history(self, admitted, late):
        baseline, before = history(*admitted)
        case, metadata = history(late, *admitted)
        self.assertEqual(case, baseline)
        for label in ('governing_players_not_in_latest', 'governing_players_withheld_in_latest'):
            self.assertEqual(metadata[label], before[label])
        self.assertEqual(metadata['captures'][:-1], before['captures'])
        self.assertEqual(metadata['captures'][-1]['disposition'], 'AFTER_CUTOFF')
        self.assertEqual(metadata['after_cutoff_count'], 1)
