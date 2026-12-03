"""Stage A: controlled acceptance, synthetic mapping/composition and boundaries."""
import ast
import copy
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest

from ripley.nflverse_injury_adapter import MappingError, NAMESPACE, map_csv
from ripley.player_availability_domain import normalize_case
from availability_fixture_loader import load_cases

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'fixtures/nfl-availability/category-a-r2'
ORACLE = ROOT / 'tests/availability_acceptance_comparator.py'
GENERATOR = ROOT / 'tests/generate_availability_actual.py'
HEADER = ('season', 'game_type', 'season_type', 'week', 'team', 'gsis_id',
          'position', 'full_name', 'first_name', 'last_name', 'report_primary_injury',
          'report_secondary_injury', 'report_status', 'practice_primary_injury',
          'practice_secondary_injury', 'practice_status')
ROW = dict(zip(HEADER, ('2042', 'REG', 'REG', '9', 'FICTION-A', 'ID-X', 'QB',
                       'FICTION PERSON', 'FICTION', 'PERSON', 'Thumb, Toe', '',
                       'Questionable', 'Rest', 'NA', 'LP')))


def source_bytes(header=HEADER, rows=(ROW,), eol='\n'):
    out = io.StringIO(newline='')
    w = csv.writer(out, lineterminator=eol)
    w.writerow(header)
    for row in rows:
        w.writerow([row.get(k, '') for k in header])
    return out.getvalue().encode('utf-8')


def mapped(data):
    return map_csv(data, source_id='FICTION-SOURCE', snapshot_id='FICTION-SNAPSHOT')


def neutral_case(observations, capture='2042-09-01T12:00:00Z'):
    return dict(game=dict(game_id='FICTION-GAME', season=2042, week=9,
                          competition='REG', clubs=['FICTION-A', 'FICTION-B'],
                          scheduled_kickoff='2042-09-05T12:00:00Z'),
                cutoff='2042-09-05T12:00:00Z',
                snapshots=[dict(snapshot_id='FICTION-SNAPSHOT', source_id='FICTION-SOURCE',
                                captured_at=capture, availability_by_capture=True)],
                observations=observations)


class MapperTests(unittest.TestCase):
    def test_16_column_layout_and_literal_provenance(self):
        result = mapped(source_bytes())
        self.assertEqual(len(result['columns']), 16)
        self.assertEqual(len(result['rows']), 1)
        self.assertEqual(result['rows'][0]['player_id'], 'ID-X')
        self.assertEqual(result['rows'][0]['player_id_namespace'], NAMESPACE)
        fields = {v['evidence_locator']: v for v in result['observations']}
        self.assertEqual(fields['row:1/column:report_primary_injury']['literal_value'], 'Thumb, Toe')
        self.assertEqual(fields['row:1/column:report_secondary_injury']['raw_missing_representation'], 'EMPTY_CELL')
        self.assertEqual(fields['row:1/column:practice_secondary_injury']['raw_missing_representation'], 'LITERAL_NA')
        self.assertIsNone(fields['row:1/column:report_secondary_injury']['missing_state'])
        self.assertFalse(result['provider_timestamp_present'])
        self.assertTrue(all(v['observed_for_date'] is None and v['provider_updated_at'] is None
                            for v in result['observations']))

    def test_primary_secondary_are_separate(self):
        row = dict(ROW, report_secondary_injury='Toe')
        result = mapped(source_bytes(rows=(row,)))
        fields = {v.get('description_component'): v['literal_value'] for v in result['observations']
                  if v['field_type'] == 'description'}
        self.assertEqual(fields[('report', 'primary')], 'Thumb, Toe')
        self.assertEqual(fields[('report', 'secondary')], 'Toe')

    def test_optional_columns_absent(self):
        h = tuple(k for k in HEADER if k not in ('report_secondary_injury', 'practice_secondary_injury', 'position'))
        result = mapped(source_bytes(h))
        self.assertFalse(any('secondary_injury' in v['evidence_locator'] for v in result['observations']))
        self.assertFalse(any(v['field_type'] == 'position' for v in result['observations']))

    def test_timestamp_present_unknown_semantics(self):
        row = dict(ROW, date_modified='2042-09-01 10:15:00')
        result = mapped(source_bytes(HEADER + ('date_modified',), (row,)))
        self.assertTrue(result['provider_timestamp_present'])
        self.assertEqual(result['provider_timestamp_semantics'], 'UNKNOWN')
        self.assertTrue(all(v['provider_updated_at'] is None for v in result['observations']))
        self.assertEqual(result['rows'][0]['raw_provider_timestamp'], row['date_modified'])

    def test_multiline_crlf_bom_and_second_record(self):
        row = dict(ROW, report_primary_injury='Line 1\r\nLine 2', gsis_id='ID-Y')
        data = b'\xef\xbb\xbf' + source_bytes(rows=(ROW, row), eol='\r\n')
        result = mapped(data)
        self.assertEqual(len(result['rows']), 2)
        v = next(v for v in result['observations'] if v['evidence_locator'] == 'row:2/column:report_primary_injury')
        self.assertEqual(v['literal_value'], 'Line 1\r\nLine 2')
        self.assertEqual(v['player_id'], 'ID-Y')
        self.assertEqual(result, mapped(data))

    def test_required_column_failure(self):
        for key in ('season', 'week', 'game_type', 'team', 'gsis_id', 'report_status', 'practice_status'):
            with self.subTest(key=key), self.assertRaisesRegex(MappingError, '^MISSING_REQUIRED_COLUMN$'):
                mapped(source_bytes(tuple(k for k in HEADER if k != key)))

    def test_malformed_input(self):
        for data, reason in ((b'\xff', 'EXTRACTION_FAILURE'),
                             (source_bytes() + b'broken\n', 'RECORD_WIDTH_MISMATCH'),
                             (source_bytes() + b'"unterminated', 'EXTRACTION_FAILURE'),
                             (source_bytes(HEADER + ('team',)), 'INVALID_HEADER')):
            with self.subTest(reason=reason), self.assertRaisesRegex(MappingError, '^' + reason + '$'):
                mapped(data)

    def test_invalid_numeric_scope(self):
        with self.assertRaisesRegex(MappingError, '^INVALID_SCOPE_NUMBER$'):
            mapped(source_bytes(rows=(dict(ROW, week='9.5'),)))

    def test_missing_identifier_preserved_without_invention(self):
        result = mapped(source_bytes(rows=(dict(ROW, gsis_id='NA'),)))
        self.assertIsNone(result['rows'][0]['player_id'])
        self.assertEqual(result['rows'][0]['identifier_literal'], 'NA')


    def test_missing_full_name_does_not_supply_matching_name(self):
        for raw, representation in (('', 'EMPTY_CELL'), ('NA', 'LITERAL_NA')):
            with self.subTest(raw=raw):
                result = mapped(source_bytes(rows=(dict(ROW, full_name=raw),)))
                self.assertTrue(all(v['displayed_name'] is None for v in result['observations']))
                name = next(v for v in result['observations'] if v['field_type'] == 'player')
                self.assertEqual(name['literal_value'], raw)
                self.assertEqual(name['raw_missing_representation'], representation)
        header = tuple(k for k in HEADER if k != 'full_name')
        result = mapped(source_bytes(header))
        self.assertTrue(all(v['displayed_name'] is None for v in result['observations']))
        self.assertFalse(any(v['field_type'] == 'player' for v in result['observations']))
        self.assertNotIn('full_name', result['columns'])

    def test_raw_missing_policy_is_separate_from_literal(self):
        result = mapped(source_bytes())
        fields = {v['evidence_locator']: v for v in result['observations']}
        blank = fields['row:1/column:report_secondary_injury']
        token = fields['row:1/column:practice_secondary_injury']
        self.assertEqual(blank['literal_value'], '')
        self.assertEqual(token['literal_value'], 'NA')
        self.assertFalse(blank['value_not_established'])
        self.assertTrue(token['value_not_established'])
        self.assertIsNone(blank['missing_state'])
        self.assertIsNone(token['missing_state'])


class CompositionTests(unittest.TestCase):
    def test_successful_composition(self):
        case = neutral_case(mapped(source_bytes())['observations'])
        original = copy.deepcopy(case)
        result = normalize_case(case)
        self.assertEqual(result['safe_disposition'], 'SUPPORTED')
        self.assertEqual(result['supported_players'], ['ID-X'])
        self.assertFalse(result['conflicts'])
        self.assertEqual(case, original)
        self.assertEqual(result, normalize_case(case))
        self.assertEqual(len(result['values']), 8)
        self.assertTrue(all(v['player_id_namespace'] == NAMESPACE for v in result['values']))

    def test_retrospective_not_eligible(self):
        case = neutral_case(mapped(source_bytes())['observations'], '2042-09-06T12:00:00Z')
        result = normalize_case(case)
        self.assertEqual(result['safe_disposition'], 'NO_QUALIFYING_EVIDENCE')
        self.assertFalse(result['values'])
        self.assertEqual(len(result['excluded_evidence']), 8)

    def test_out_of_scope(self):
        case = neutral_case(mapped(source_bytes(rows=(dict(ROW, week='10'),)))['observations'])
        result = normalize_case(case)
        self.assertEqual(result['safe_disposition'], 'REJECTED_OUT_OF_SCOPE')
        self.assertFalse(result['supported_players'])

    def test_empty_cell_is_blank_and_missing_marker_is_unknown(self):
        result = normalize_case(neutral_case(mapped(source_bytes())['observations']))
        values = {v['evidence_locator']: v for v in result['values']}
        blank = values['row:1/column:report_secondary_injury']
        marker = values['row:1/column:practice_secondary_injury']
        self.assertEqual((blank['literal_value'], blank['missing_state']), ('', 'BLANK'))
        self.assertEqual((marker['literal_value'], marker['missing_state']), ('NA', 'UNKNOWN'))
        self.assertIsNone(blank['normalized_value'])
        self.assertIsNone(marker['normalized_value'])

    def test_unapproved_provider_wording_preserved_without_canonical_guess(self):
        row = dict(ROW, report_status='Questionable (fictional suffix)', practice_status='lp')
        result = normalize_case(neutral_case(mapped(source_bytes(rows=(row,)))['observations']))
        values = {v['field']: v for v in result['values'] if v['field'] in ('designation', 'practice')}
        self.assertEqual(values['designation']['literal_value'], row['report_status'])
        self.assertEqual(values['practice']['literal_value'], row['practice_status'])
        self.assertTrue(all(v['normalized_value'] is None and v['missing_state'] is None for v in values.values()))
        self.assertTrue(result['human_review_required'])
        self.assertIn('UNSUPPORTED_VALUE', result['review_reasons'])

    def test_neutral_input_has_no_fixture_metadata(self):
        for f in sorted((EVIDENCE / 'controlled').glob('*.json')):
            for _, case in load_cases(json.loads(f.read_bytes())):
                self.assertEqual(set(case), {'game', 'cutoff', 'snapshots', 'observations', 'evidence_policy'})


class NeutralBoundaryTests(unittest.TestCase):
    def test_name_club_coincidence_does_not_promote_missing_id(self):
        obs = mapped(source_bytes())['observations']
        obs = [copy.deepcopy(v) for v in obs if v['field_type'] in ('designation', 'practice')]
        obs[1]['player_id'] = None
        result = normalize_case(neutral_case(obs))
        self.assertEqual(result['supported_players'], ['ID-X'])
        self.assertEqual(result['unresolved_observations'], [obs[1]['observation_id']])
        self.assertEqual([v['observation_id'] for v in result['governing']], [obs[0]['observation_id']])
        self.assertIsNone(result['values'][1]['player_id'])
        self.assertTrue(result['human_review_required'])

    def test_conflicting_team_attribution_not_merged(self):
        obs = mapped(source_bytes())['observations']
        second = dict(obs[-1], observation_id='other', team='FICTION-B')
        result = normalize_case(neutral_case([obs[-1], second]))
        self.assertEqual(result['safe_disposition'], 'UNRESOLVED_IDENTITY')
        self.assertFalse(result['supported_players'])
        self.assertEqual(len(result['unresolved_observations']), 2)

    def test_different_namespaces_same_name_do_not_merge(self):
        obs = mapped(source_bytes())['observations']
        first = obs[-1]
        second = dict(first, observation_id='other', player_id='OTHER-ID',
                      player_id_namespace='OTHER-NAMESPACE')
        result = normalize_case(neutral_case([first, second]))
        self.assertEqual(result['safe_disposition'], 'UNRESOLVED_IDENTITY')
        self.assertFalse(result['supported_players'])

    def test_tied_same_source_conflict_no_arbitrary_governing_value(self):
        first = mapped(source_bytes())['observations'][-1]
        second = dict(first, observation_id='other', literal_value='DNP')
        result = normalize_case(neutral_case([first, second]))
        self.assertEqual(result['governing'][0]['missing_state'], 'UNKNOWN')
        self.assertIsNone(result['governing'][0]['observation_id'])
        self.assertTrue(result['human_review_required'])


    def test_eligibility_unestablished_flag_with_and_without_other_eligible_evidence(self):
        first = mapped(source_bytes())['observations'][-1]
        case = neutral_case([first])
        case['snapshots'][0]['availability_by_capture'] = False
        result = normalize_case(case)
        self.assertEqual(result['safe_disposition'], 'NO_QUALIFYING_EVIDENCE')
        self.assertEqual({f['code'] for f in result['flags']},
                         {'ELIGIBILITY_UNESTABLISHED', 'NO_QUALIFYING_EVIDENCE'})
        self.assertEqual(result['excluded_evidence'][0]['reason'], 'ELIGIBILITY_UNESTABLISHED')
        self.assertFalse(result['values'])
        second = dict(first, observation_id='eligible', snapshot_id='eligible-snapshot')
        case['observations'].append(second)
        case['snapshots'].append(dict(case['snapshots'][0], snapshot_id='eligible-snapshot',
                                      availability_by_capture=True))
        result = normalize_case(case)
        self.assertEqual({f['code'] for f in result['flags']}, {'ELIGIBILITY_UNESTABLISHED'})
        self.assertEqual(result['eligible_evidence'], ['eligible'])

    def test_empty_snapshot_without_admissibility_proof_is_not_successful_empty(self):
        case = neutral_case([])
        case['snapshots'][0].update(complete=True, availability_by_capture=False)
        result = normalize_case(case)
        self.assertEqual(result['safe_disposition'], 'NO_QUALIFYING_EVIDENCE')
        self.assertIn('ELIGIBILITY_UNESTABLISHED', {f['code'] for f in result['flags']})
        self.assertFalse(result['values'])

    def test_neutral_missing_evidence_not_source_token_spelling(self):
        first = mapped(source_bytes())['observations'][-1]
        first = dict(first, literal_value='fictional marker', value_not_established=True,
                     raw_missing_representation='unrelated-source-marker')
        result = normalize_case(neutral_case([first]))
        self.assertEqual(result['values'][0]['missing_state'], 'UNKNOWN')
        first['value_not_established'] = False
        result = normalize_case(neutral_case([first]))
        self.assertIsNone(result['values'][0]['missing_state'])
        self.assertIn('UNSUPPORTED_VALUE', result['review_reasons'])

    def test_confirmed_update_changes_cross_source_conflict(self):
        first = mapped(source_bytes())['observations'][-1]
        second = dict(first, observation_id='later', source_id='other-source',
                      snapshot_id='other-snapshot', literal_value='DNP')
        case = neutral_case([first, second])
        case['snapshots'].append(dict(snapshot_id='other-snapshot', source_id='other-source',
                                      captured_at='2042-09-02T12:00:00Z', availability_by_capture=True))
        result = normalize_case(case)
        self.assertTrue(result['conflicts'])
        case['evidence_policy'] = {'confirmed_update': {'earlier': first['observation_id'], 'later': 'later'}}
        result = normalize_case(case)
        self.assertFalse(result['conflicts'])
        self.assertEqual(result['governing'][0]['observation_id'], 'later')
        self.assertEqual(result['superseded'], [{'earlier': first['observation_id'], 'later': 'later'}])

    def test_supported_reporting_expectation_changes_staleness(self):
        first = mapped(source_bytes())['observations'][-1]
        case = neutral_case([first])
        due = '2042-09-02T12:00:00Z'
        for policy, should_flag in (({'next_expected_report_at': due}, False),
                                    ({'next_expected_report_at': '2042-09-06T12:00:00Z',
                                      'expectation_basis': 'fictional approved schedule'}, False),
                                    ({'next_expected_report_at': due,
                                      'expectation_basis': 'fictional approved schedule'}, True)):
            with self.subTest(policy=policy):
                case['evidence_policy'] = policy
                result = normalize_case(case)
                self.assertEqual('POTENTIAL_STALENESS' in {f['code'] for f in result['flags']}, should_flag)


class DisappearanceTests(unittest.TestCase):
    def case(self):
        observations = mapped(source_bytes())['observations']
        designation = next(v for v in observations if v['field_type'] == 'designation')
        practice = next(v for v in observations if v['field_type'] == 'practice')
        practice = dict(practice, observed_for_date='2042-09-01')
        later = dict(designation, observation_id='other-player-later', snapshot_id='later-report',
                     player_id='ID-Y', displayed_name='OTHER FICTIONAL PLAYER')
        case = neutral_case([designation, practice, later])
        case['snapshots'][0]['complete'] = True
        case['snapshots'].append(dict(case['snapshots'][0], snapshot_id='later-report',
                                      captured_at='2042-09-02T12:00:00Z'))
        case['evidence_policy'] = {'comparable_complete_reports': True}
        return case

    def test_comparable_designation_absence_unknown_preserves_history(self):
        case = self.case()
        result = normalize_case(case)
        governing = next(v for v in result['governing'] if v['player_id'] == 'ID-X' and v['field'] == 'designation')
        self.assertEqual(governing['missing_state'], 'UNKNOWN')
        self.assertIsNone(governing['observation_id'])
        self.assertIsNone(governing['captured_at'])
        self.assertIn(case['observations'][0]['observation_id'], result['observation_history'])
        flag = next(f for f in result['flags'] if f['code'] == 'ABSENT_FROM_LATER_REPORT')
        self.assertIn('later-report', flag['reason'])
        self.assertIn('2042-09-02T12:00:00Z', flag['reason'])

    def test_unrelated_practice_remains_governing(self):
        case = self.case()
        result = normalize_case(case)
        governing = next(v for v in result['governing'] if v['player_id'] == 'ID-X' and v['field'] == 'practice')
        self.assertEqual(governing['observation_id'], case['observations'][1]['observation_id'])
        self.assertEqual(governing['captured_at'], case['snapshots'][0]['captured_at'])
        self.assertIsNone(governing['missing_state'])

    def test_no_comparable_report_policy_no_disappearance(self):
        case = self.case()
        del case['evidence_policy']['comparable_complete_reports']
        result = normalize_case(case)
        self.assertFalse(any(f['code'] == 'ABSENT_FROM_LATER_REPORT' for f in result['flags']))
        self.assertTrue(all(v['observation_id'] is not None for v in result['governing']))

    def test_later_noncomparable_field_does_not_establish_disappearance(self):
        case = self.case()
        case['observations'][2] = dict(case['observations'][2], field_type='practice',
                                       observed_for_date='2042-09-02', literal_value='LP')
        result = normalize_case(case)
        self.assertFalse(any(f['code'] == 'ABSENT_FROM_LATER_REPORT' for f in result['flags']))
        self.assertTrue(all(v['observation_id'] is not None for v in result['governing']))

    def test_later_practice_presence_does_not_mask_designation_absence(self):
        case = self.case()
        case['observations'].append(dict(case['observations'][1], observation_id='practice-later',
                                         snapshot_id='later-report'))
        result = normalize_case(case)
        governing = {v['field']: v for v in result['governing'] if v['player_id'] == 'ID-X'}
        self.assertIsNone(governing['designation']['observation_id'])
        self.assertEqual(governing['designation']['missing_state'], 'UNKNOWN')
        self.assertEqual(governing['practice']['observation_id'], 'practice-later')

    def test_partial_later_report_cannot_prove_absence(self):
        case = self.case()
        case['snapshots'][1]['complete'] = False
        result = normalize_case(case)
        self.assertFalse(any(f['code'] == 'ABSENT_FROM_LATER_REPORT' for f in result['flags']))

    def test_unresolved_later_identity_cannot_prove_absence(self):
        case = self.case()
        case['observations'][2]['player_id'] = None
        result = normalize_case(case)
        self.assertFalse(any(f['code'] == 'ABSENT_FROM_LATER_REPORT' for f in result['flags']))
        self.assertIn('other-player-later', result['unresolved_observations'])

    def test_reappearance_restores_current_designation(self):
        case = self.case()
        case['snapshots'].append(dict(case['snapshots'][1], snapshot_id='reappearance-report',
                                      captured_at='2042-09-03T12:00:00Z'))
        case['observations'].append(dict(case['observations'][0], observation_id='reappeared',
                                         snapshot_id='reappearance-report', literal_value='Out'))
        result = normalize_case(case)
        governing = next(v for v in result['governing'] if v['player_id'] == 'ID-X' and v['field'] == 'designation')
        self.assertEqual(governing['observation_id'], 'reappeared')
        self.assertEqual(governing['captured_at'], '2042-09-03T12:00:00Z')
        self.assertFalse(any(f['code'] == 'ABSENT_FROM_LATER_REPORT' and f['player_id'] == 'ID-X' for f in result['flags']))


class AcceptanceTests(unittest.TestCase):
    def test_category_a_external_comparator(self):
        with tempfile.TemporaryDirectory() as directory:
            # Isolate the generator's evidence input: no expected-answer folder.
            root = Path(directory)
            controlled = root / 'controlled'
            actual = root / 'actual'
            controlled.mkdir()
            actual.mkdir()
            for f in (EVIDENCE / 'controlled').glob('*.json'):
                (controlled / f.name).write_bytes(f.read_bytes())
            # Run a minimal isolated program copy, containing no answer files.
            (root / 'ripley').mkdir()
            (root / 'tests').mkdir()
            for relative in ('ripley/player_availability_domain.py',
                             'tests/availability_fixture_loader.py',
                             'tests/generate_availability_actual.py'):
                shutil.copyfile(ROOT / relative, root / relative)
            run = subprocess.run([sys.executable, '-B', str(root / 'tests/generate_availability_actual.py'),
                                  '--controlled', str(controlled), '--actual', str(actual)],
                                 cwd=root, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            compare = subprocess.run([sys.executable, '-B', str(ORACLE), '--evidence', str(EVIDENCE),
                                      '--actual', str(actual)], capture_output=True, text=True)
            self.assertEqual(compare.returncode, 0, compare.stdout + compare.stderr)
            self.assertIn('RESULT: ACCEPTED - STRICT PASS 23 OF 23', compare.stdout)

    def test_import_boundaries(self):
        paths = [ROOT / 'ripley/player_availability_domain.py', ROOT / 'ripley/nflverse_injury_adapter.py',
                 ROOT / 'tests/availability_fixture_loader.py', GENERATOR]
        for p in paths:
            tree = ast.parse(p.read_text(encoding='utf-8'))
            imports = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.extend(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom):
                    imports.append(node.module or '')
            self.assertFalse(any('acceptance_comparator' in name for name in imports))
            self.assertFalse(any(isinstance(n, ast.Name) and n.id == 'reference_actual' for n in ast.walk(tree)))
            if p.name == 'player_availability_domain.py':
                self.assertFalse(any('nflverse' in name or name == 'csv' for name in imports))
                self.assertFalse(any(isinstance(n, ast.Name) and n.id in ('open', 'fixture_id') for n in ast.walk(tree)))
                self.assertNotIn('LITERAL_NA', p.read_text(encoding='utf-8'))
            if p.name in ('player_availability_domain.py', 'availability_fixture_loader.py'):
                for retired in ('reason_required', 'candidate_population', 'no_reliable_matching_id'):
                    self.assertNotIn(retired, p.read_text(encoding='utf-8'))

    def test_frozen_oracle_and_manifest_identities(self):
        self.assertEqual(hashlib.sha256(ORACLE.read_bytes()).hexdigest(),
                         '22e639408fd4968516593d2480025c0c93a9b167b725ac6cd0f3ea2958ff233f')
        self.assertEqual(hashlib.sha256((EVIDENCE / 'manifest.json').read_bytes()).hexdigest(),
                         'ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da')


if __name__ == '__main__':
    unittest.main()
