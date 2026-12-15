"""Fictional Option C cases, through the published reader and history intake."""
from copy import deepcopy
from datetime import timedelta
import unittest

from ripley.player_availability_domain import instant, normalize_case
from ripley.sportsdataio_injury_reader import PLAYER_NAMESPACE, ReaderError
from ripley.sportsdataio_option_c_report import report_game_history
from test_sportsdataio_history_assembler import (
    CUTOFF, EARLY, LATE, MID, capture, game, history, injury, snapshot,
)


AFTER = (instant(CUTOFF) + timedelta(microseconds=1)).isoformat()
PLAYER = (PLAYER_NAMESPACE, 101, 'F10')
OTHER = (PLAYER_NAMESPACE, 102, 'F20')


class TestOptionC(unittest.TestCase):
    def setUp(self):
        self.schedule = snapshot(game(), game(200, 30, 40))
        self.other = injury(80, 102, 20)

    def pair(self, ref, time, *rows):
        return capture(self.schedule, ref, time, *rows)

    def player(self, *pairs, identity=PLAYER):
        return report_game_history(history(*pairs), subjects=(identity,))['players'][identity]

    def assert_entry(self, entry, state, designation=None, observed=None):
        current = entry['current']
        self.assertEqual(current['state'], state)
        self.assertEqual(None if current['designation'] is None else current['designation']['designation'],
                         designation)
        last = entry['last_observed']
        self.assertEqual(None if last is None else (last['designation'], last['captured_at']), observed)

    def test_f01_f02_and_f11_absence_including_empty_game(self):
        for label, status, rows in (('F01', 'Out', (self.other,)),
                                    ('F02', 'Questionable', (self.other,)),
                                    ('F11', 'Out', ())):
            with self.subTest(case=label):
                entry = self.player(self.pair('early', EARLY, injury(status=status)),
                                    self.pair('latest', LATE, *rows))
                self.assert_entry(entry, 'NOT_ESTABLISHED_ABSENT', observed=(status, EARLY))
                self.assertEqual(entry['current']['reason'], 'UNKNOWN')
                self.assertEqual(entry['current']['display'], 'Current designation not established')

    def test_f03_f04_f05_withholding(self):
        omitted = injury()
        del omitted['Status']
        for label, old, row in (('F03', 'Doubtful', injury(status=None)),
                                 ('F04', 'Out', injury(status='')), ('F05', 'Questionable', omitted)):
            with self.subTest(case=label):
                entry = self.player(self.pair('early', EARLY, injury(status=old)),
                                    self.pair('latest', LATE, row))
                self.assert_entry(entry, 'NOT_ESTABLISHED_WITHHELD', observed=(old, EARLY))
                self.assertEqual(entry['last_observed']['capture_ref'], 'early')

    def test_f06_f07_f08_latest_accepted_and_provenance(self):
        for label, before, after in (('F06', 'Out', 'Questionable'),
                                     ('F07', 'Questionable', 'Out'), ('F08', 'Out', 'Out')):
            with self.subTest(case=label):
                entry = self.player(self.pair('early', EARLY, injury(status=before)),
                                    self.pair('latest', LATE, injury(status=after)))
                self.assert_entry(entry, 'ESTABLISHED', after, (after, LATE))
                self.assertEqual(entry['current']['designation']['capture_ref'], 'latest')
                self.assertEqual([(v['designation'], v['captured_at']) for v in
                                  entry['designation_history']], [(before, EARLY), (after, LATE)])

    def test_f09_no_designation(self):
        self.assert_entry(self.player(self.pair('latest', LATE, self.other)),
                          'NO_DESIGNATION_ON_RECORD')

    def test_f10_withheld_player_with_other_eligible_player(self):
        assembled = history(self.pair('latest', LATE, injury(status='  '), self.other))
        case, info = assembled
        self.assertEqual(info['latest_admitted_capture_ref'], 'latest')
        self.assertEqual(info['latest_admitted_received_at_utc'], LATE)
        self.assertEqual(info['players_present_in_latest'], (PLAYER, OTHER))
        self.assertEqual(info['players_withheld_in_latest'], (PLAYER,))
        self.assertEqual(info['governing_players_withheld_in_latest'], ())
        original = deepcopy((case, info))
        entries = report_game_history(assembled)['players']
        self.assert_entry(entries[PLAYER], 'NOT_ESTABLISHED_WITHHELD')
        self.assert_entry(entries[OTHER], 'ESTABLISHED', 'Out', ('Out', LATE))
        self.assertEqual((case, info), original)
        with self.assertRaisesRegex(ValueError, '^HISTORY_NO_ADMITTED_OBSERVATIONS$'):
            report_game_history(history(self.pair('only-withheld', LATE, injury(status=' '))))

    def test_f12_f13_after_cutoff_excluded(self):
        for label, old, rows in (('F12', 'Out', (self.other,)),
                                  ('F13', 'Questionable', (injury(),))):
            with self.subTest(case=label):
                assembled = history(self.pair('future', AFTER, *rows),
                                    self.pair('early', EARLY, injury(status=old)))
                report = report_game_history(assembled)
                self.assertEqual(report['latest_capture_ref'], 'early')
                self.assert_entry(report['players'][PLAYER], 'ESTABLISHED', old, (old, EARLY))
                self.assertNotIn(OTHER, report['players'])

    def test_f14_similar_name_does_not_bridge_identity(self):
        # The reader does not project names as identity evidence.
        first = dict(injury(), Name='Fictional Player')
        second = dict(injury(2, 103), Name='Fictional Player Jr.')
        self.assert_entry(self.player(self.pair('early', EARLY, first),
                                      self.pair('latest', LATE, second)),
                          'NOT_ESTABLISHED_ABSENT', observed=('Out', EARLY))

    def test_f15_no_carry_forward_from_another_game(self):
        other_game = injury(2, 101, 30)
        self.assert_entry(self.player(self.pair('early', EARLY, other_game),
                                      self.pair('latest', LATE, self.other)),
                          'NO_DESIGNATION_ON_RECORD')

    def test_f16_conflict_followed_by_absence(self):
        conflicting = self.pair('early', EARLY, injury(), injury(2, status='Questionable'))
        entry = self.player(conflicting, self.pair('latest', LATE, self.other))
        self.assert_entry(entry, 'UNRESOLVED_CONFLICT')
        self.assertEqual({v['designation'] for v in entry['designation_history']},
                         {'Out', 'Questionable'})
        self.assertEqual(len(entry['conflicts']), 1)

    def test_f17_and_m1_gap_then_established(self):
        for label, final in (('F17', 'Questionable'), ('M1', 'Out')):
            with self.subTest(case=label):
                entry = self.player(self.pair('early', EARLY, injury()),
                                    self.pair('gap', MID, self.other),
                                    self.pair('latest', LATE, injury(status=final)))
                self.assert_entry(entry, 'ESTABLISHED', final, (final, LATE))
                self.assertEqual(entry['designation_gap_capture_refs'], ('gap',))

    def test_f18_repeated_absence_preserves_history(self):
        entry = self.player(self.pair('early', EARLY, injury()), self.pair('gap1', MID, self.other),
                            self.pair('gap2', LATE), self.pair('gap3', CUTOFF, self.other))
        self.assert_entry(entry, 'NOT_ESTABLISHED_ABSENT', observed=('Out', EARLY))
        self.assertEqual(entry['designation_gap_capture_refs'], ('gap1', 'gap2', 'gap3'))

    def test_f19_unsupported_and_probable_after_accepted(self):
        for literal in ('Fictional unsupported', 'Probable'):
            with self.subTest(literal=literal):
                entry = self.player(self.pair('early', EARLY, injury()),
                                    self.pair('latest', LATE, injury(status=literal)))
                self.assert_entry(entry, 'NOT_ESTABLISHED_UNACCEPTED', observed=('Out', EARLY))
                self.assertEqual([x['literal'] for x in entry['supplier_observations']],
                                 ['Probable'] if literal == 'Probable' else [])
                case, _ = history(self.pair('early', EARLY, injury()),
                                  self.pair('latest', LATE, injury(status=literal)))
                outcome = normalize_case(case)
                self.assertEqual('UNSUPPORTED_VALUE' in outcome['review_reasons'], literal != 'Probable')

    def test_f20_f21_probable_without_accepted_designation(self):
        probable = self.pair('probable', EARLY, injury(status='Probable'))
        for label, pairs, state in (
            ('F20', (probable, self.pair('latest', LATE, self.other)), 'NO_DESIGNATION_ON_RECORD'),
            ('F21', (probable,), 'NOT_ESTABLISHED_UNACCEPTED'),
        ):
            with self.subTest(case=label):
                entry = self.player(*pairs)
                self.assert_entry(entry, state)
                self.assertEqual(entry['designation_history'], ())
                observation, = entry['supplier_observations']
                self.assertEqual((observation['literal'], observation['authority']),
                                 ('Probable', 'SUPPLIER_ASSIGNED'))
                self.assertEqual(observation['captured_at'], EARLY)
                self.assertIsNone(observation['assignment_time'])
                outcome = normalize_case(history(*pairs)[0])
                self.assertNotIn('UNSUPPORTED_VALUE', outcome['review_reasons'])

    def test_same_capture_probable_keeps_accepted_designation_current(self):
        pair = self.pair('same', LATE, injury(), injury(2, status='Probable'))
        entry = self.player(pair)
        self.assert_entry(entry, 'ESTABLISHED', 'Out', ('Out', LATE))
        self.assertEqual([record['literal'] for record in entry['supplier_observations']], ['Probable'])
        result = normalize_case(history(pair)[0])
        self.assertEqual(result['conflicts'], [])
        self.assertNotIn('UNSUPPORTED_VALUE', result['review_reasons'])

    def test_m2_failed_input_cannot_replace_an_admitted_capture(self):
        early = self.pair('early', EARLY, injury())
        before = self.player(early)
        with self.assertRaises(ReaderError):
            self.pair('failed', LATE, injury(), injury(player=103))
        entry = self.player(early)
        self.assertEqual(entry, before)
        self.assert_entry(entry, 'ESTABLISHED', 'Out', ('Out', EARLY))

    def test_m3_complete_and_incomplete_report_parity(self):
        case, info = history(self.pair('early', EARLY, injury()),
                             self.pair('latest', LATE, self.other))
        complete = deepcopy(case)
        complete['snapshots'][-1]['complete'] = True
        complete['evidence_policy']['comparable_complete_reports'] = True
        governing = next(v for v in normalize_case(complete)['governing'] if v['player_id'] == 101)
        self.assertIsNone(governing['observation_id'])
        actual = report_game_history((complete, info))
        self.assertEqual(actual, report_game_history((case, info)))
        self.assert_entry(actual['players'][PLAYER], 'NOT_ESTABLISHED_ABSENT', observed=('Out', EARLY))

    def test_m4_exact_cutoff_included(self):
        self.assert_entry(self.player(self.pair('early', EARLY, injury(status='Questionable')),
                                      self.pair('boundary', CUTOFF, injury())),
                          'ESTABLISHED', 'Out', ('Out', CUTOFF))

    def test_m5_team_change_preserves_separate_history(self):
        new_team = (PLAYER_NAMESPACE, 101, 'F20')
        entries = report_game_history(history(self.pair('early', EARLY, injury()),
            self.pair('latest', LATE, injury(team=20, status=None))))['players']
        self.assert_entry(entries[new_team], 'NOT_ESTABLISHED_WITHHELD')
        self.assert_entry(entries[PLAYER], 'NOT_ESTABLISHED_ABSENT', observed=('Out', EARLY))

    def test_conflict_followed_by_clean_designation(self):
        early = self.pair('early', EARLY, injury(), injury(2, status='Questionable'))
        entry = self.player(early, self.pair('latest', LATE, injury(status='Doubtful')))
        self.assert_entry(entry, 'ESTABLISHED', 'Doubtful', ('Doubtful', LATE))
        self.assertEqual(entry['conflicts'], ())

    def test_mixed_rows_fail_closed_for_only_one_player(self):
        early = self.pair('early', EARLY, injury(status='Questionable'))
        late = self.pair('latest', LATE, injury(), injury(2, status=None), self.other)
        entries = report_game_history(history(early, late))['players']
        mixed = entries[PLAYER]
        self.assertIsNone(mixed['current'])
        self.assertEqual(mixed['issue'], 'MIXED_ROW_STATE_UNRESOLVED')
        self.assertEqual([v['designation'] for v in mixed['designation_history']], ['Questionable', 'Out'])
        self.assert_entry(entries[OTHER], 'ESTABLISHED', 'Out', ('Out', LATE))
        self.assertIsNone(entries[OTHER]['issue'])

    def test_nonempty_duplicates_and_unaccepted_withheld_pair(self):
        entry = self.player(self.pair('same', MID, injury(), injury(2)))
        self.assert_entry(entry, 'ESTABLISHED', 'Out', ('Out', MID))
        entry = self.player(self.pair('both', LATE, injury(), injury(2, status='Doubtful')))
        self.assert_entry(entry, 'UNRESOLVED_CONFLICT')
        entry = self.player(self.pair('unaccepted', LATE, injury(status='Probable'), injury(2, status='')))
        self.assert_entry(entry, 'NOT_ESTABLISHED_UNACCEPTED')
        self.assertIsNone(entry['issue'])

    def test_cross_team_ambiguity_fails_closed(self):
        pair = self.pair('latest', LATE, injury(), injury(2, team=20))
        with self.assertRaisesRegex(ValueError, '^OPTION_C_AMBIGUOUS_IDENTITY$'):
            report_game_history(history(pair))
        withheld = self.pair('withheld', MID, injury(status=None),
                             injury(2, team=20, status=''), self.other)
        with self.assertRaisesRegex(ValueError, '^OPTION_C_AMBIGUOUS_IDENTITY$'):
            report_game_history(history(withheld))

    def test_dated_designation_observation_refuses(self):
        case, info = history(self.pair('early', EARLY, injury()),
                             self.pair('latest', LATE, injury(status='Questionable')))
        case['observations'][0]['observed_for_date'] = '2030-01-01'
        with self.assertRaisesRegex(ValueError, '^OPTION_C_DATED_OBSERVATION_UNSUPPORTED$'):
            report_game_history((case, info))
