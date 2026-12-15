"""Fictional witnesses for rule attribution and closed validation."""

from copy import deepcopy
import json
from pathlib import Path
from types import MappingProxyType
import unittest
from unittest.mock import patch

from ripley.core import Ripley, content_hash
from ripley.player_availability_domain import normalize_case
from ripley.player_availability_hosting import run_controlled_case
from availability_fixture_loader import load_cases
from availability_rule_rederivation import derive_rule_ids, strip_rule_ids
from test_player_availability_stage_a import mapped, neutral_case, source_bytes


FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures' / 'nfl-availability'
SECTIONS = ('governing', 'flags', 'excluded_evidence')
RULE_IDS = {f'R-{i:02}' for i in range(1, 15)}


def attributed(result):
    return {section: [item['rule_id'] for item in result[section]] for section in SECTIONS}


def designation_pair(*, same_capture=False, literal='Out'):
    prior = next(row for row in mapped(source_bytes())['observations'] if row['field_type'] == 'designation')
    later = dict(prior, observation_id='fixture-later', literal_value=literal)
    if not same_capture:
        later['snapshot_id'] = 'fixture-later-snapshot'
    case = neutral_case([prior, later])
    if not same_capture:
        case['snapshots'].append(dict(case['snapshots'][0], snapshot_id=later['snapshot_id'],
                                      captured_at='2042-09-02T12:00:00Z'))
    return case


class AttributionTests(unittest.TestCase):
    def compare(self, case):
        result = normalize_case(case)
        self.assertEqual(attributed(result), derive_rule_ids(case, strip_rule_ids(result)))
        self.assertTrue(all(rule in RULE_IDS for labels in attributed(result).values() for rule in labels))
        return result

    def test_all_category_a_cases_match_frozen_r3_rule_overlay(self):
        expected = json.loads((FIXTURES / 'category-a-r3' / 'rule-identifiers.json').read_bytes())
        paths = sorted((FIXTURES / 'category-a-r2' / 'controlled').glob('*.json'))
        self.assertEqual(len(paths), 23)
        self.assertEqual(set(expected['cases']), {path.stem for path in paths})
        for path in paths:
            for label, case in load_cases(json.loads(path.read_bytes())):
                with self.subTest(fixture=path.stem, subcase=label):
                    result = self.compare(case)
                    self.assertEqual(attributed(result), expected['cases'][path.stem][label or path.stem])

    def test_same_output_needs_case_to_distinguish_chronology_and_replacement(self):
        chronological = designation_pair()
        replacement = deepcopy(chronological)
        replacement['snapshots'][0]['captured_at'] = replacement['snapshots'][1]['captured_at']
        replacement['evidence_policy'] = {'confirmed_update': {
            'earlier': replacement['observations'][0]['observation_id'], 'later': 'fixture-later'}}
        chrono_result = self.compare(chronological)
        update_result = self.compare(replacement)
        self.assertEqual(strip_rule_ids(chrono_result), strip_rule_ids(update_result))
        self.assertEqual(attributed(chrono_result)['governing'], ['R-08'])
        self.assertEqual(attributed(update_result)['governing'], ['R-09'])
        replacement.pop('evidence_policy')
        self.assertNotEqual(derive_rule_ids(replacement, strip_rule_ids(update_result)), attributed(update_result))

    def test_supplier_assigned_with_and_without_source_declaration(self):
        for shape in ('same', 'later', 'only'):
            with self.subTest(shape=shape):
                baseline_case = designation_pair(same_capture=shape != 'later', literal='Probable')
                if shape == 'only':
                    baseline_case['observations'].pop(0)
                baseline = self.compare(baseline_case)
                self.assertIn('UNSUPPORTED_VALUE', baseline['review_reasons'])
                self.assertEqual(bool(baseline['conflicts']), shape == 'same')
                self.assertTrue(all('authority' not in record for record in baseline['values']))
                declared_case = deepcopy(baseline_case)
                source = declared_case['observations'][0]['source_id']
                declared_case['evidence_policy'] = {'supplier_assigned_literals': {source: ['Probable']}}
                result = self.compare(declared_case)
                self.assertEqual(result['review_reasons'], [])
                self.assertEqual(result['conflicts'], [])
                self.assertEqual(result['values'][-1]['authority'], 'SUPPLIER_ASSIGNED')
                self.assertEqual(attributed(result)['governing'], ['R-14'])
                observation_id = result['governing'][0]['observation_id']
                if shape == 'same':
                    self.assertEqual(observation_id, result['values'][0]['observation_id'])
                else:
                    self.assertIsNone(observation_id)
                if shape == 'later':
                    self.assertEqual(result['observation_history'][0], result['values'][0]['observation_id'])


class ClosedValidatorTests(unittest.TestCase):
    def test_unknown_nested_key_state_and_rule_each_block_the_run(self):
        case = designation_pair()
        good = normalize_case(case)
        envelope = {'evidence_class': 'controlled_fictional', 'declared_at': case['cutoff'],
                    'evidence_references': ['fictional'], 'case': case}
        for section, key, bad in (('governing', 'unknown', 'unknown'),
                                  ('governing', 'missing_state', 'UNLISTED_STATE'),
                                  ('governing', 'rule_id', 'R-99')):
            with self.subTest(key=key):
                invalid = deepcopy(good)
                invalid[section][0][key] = bad
                with patch('ripley.player_availability_domain.normalize_case', return_value=invalid):
                    result = run_controlled_case(Ripley(), envelope)
                self.assertEqual(result['outcome'], 'blocked_validation_failure')
                self.assertEqual(result['failure'].data['message'], 'NESTED_OUTPUT_SCHEMA_MISMATCH')
                self.assertIsNone(result['approval'])

    def test_no_declared_schema_preserves_existing_top_level_contract(self):
        class LegacyAdapter:
            domain_id = 'fictional-legacy-output'
            version = '1'
            expected_output = {'answer': MappingProxyType}

            def snapshot_metadata(self, inputs):
                return {'observed_at': '2042-09-01T12:00:00Z', 'sources': ('fictional',),
                        'data_quality': 'fictional'}

            def predict(self, inputs):
                return {'answer': {'old_nested_field': 'unchanged'}}

        result = Ripley().run(LegacyAdapter(), {})
        self.assertEqual(result['outcome'], 'pending_owner_approval')
        self.assertEqual(result['validation'].data['validator_version'], '1')
        self.assertEqual(result['validation'].data['ruleset'], 'output-shape-v1')
        self.assertEqual(result['validation'].data['contract_hash'], content_hash({'answer': 'mappingproxy'}))
