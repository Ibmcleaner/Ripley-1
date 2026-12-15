"""Stage B proof of Stage A in existing fictional inline governance."""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import MappingProxyType
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))

from ripley.core import Ledger, Ripley, MockWorker, IndependentValidator, canonical_json, content_hash, freeze
from ripley import player_availability_domain as domain
from ripley import player_availability_hosting as hosting
from availability_fixture_loader import load_cases

EVIDENCE = ROOT / 'fixtures/nfl-availability/category-a-r2'
ORACLE = ROOT / 'tests/availability_acceptance_comparator.py'
RULES_HASH = 'f993dce9a3f9abbf36260e1b689fb620340f4bb1a93242fee98b5092c56507a0'
MANIFEST_HASH = 'ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da'
ORACLE_HASH = '22e639408fd4968516593d2480025c0c93a9b167b725ac6cd0f3ea2958ff233f'
CASES = tuple([f'F{i:02d}' for i in range(1, 17)] + [f'N{i:02d}' for i in range(1, 8)])
DECLARED_AT = '2040-01-01T00:00:00Z'  # fixed fictional proof metadata, not source publication time
CHAIN = ('snapshot', 'task', 'task_transition', 'execution_attempt', 'result',
         'validation', 'review', 'task_transition', 'evidence', 'approval', 'task_transition')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def controlled_cases(root, case_id, manifest):
    raw = (root / 'controlled' / (case_id + '.json')).read_bytes()
    record = manifest['controlled/' + case_id + '.json']
    if len(raw) != record['bytes'] or sha(raw) != record['sha256']:
        raise ValueError('controlled fixture identity mismatch')
    fixture = json.loads(raw)
    if fixture['fixture_id'] != case_id or fixture['evidence_class'] != 'CONTROLLED':
        raise ValueError('controlled fixture declaration mismatch')
    for label, case in load_cases(fixture):
        yield label, {'evidence_class': 'controlled_fictional', 'declared_at': DECLARED_AT,
                      'evidence_references': ['sha256:' + sha(raw)], 'case': case}


def manifest_records(root):
    raw = (root / 'manifest.json').read_bytes()
    if len(raw) != 8296 or sha(raw) != MANIFEST_HASH:
        raise ValueError('frozen manifest identity mismatch')
    records = json.loads(raw)['files']
    by_name = {r['filename']: r for r in records}
    want = {f'controlled/{c}.json' for c in CASES} | {f'expected/{c}.expected.json' for c in CASES}
    if len(records) != 46 or set(by_name) != want:
        raise ValueError('manifest population mismatch')
    return by_name


def generate_governed(evidence, actual):
    """Test-only actual generation; run in a copy without answers or comparator."""
    evidence, actual = Path(evidence), Path(actual)
    if (evidence / 'expected').exists() or (ROOT / 'tests/availability_acceptance_comparator.py').exists():
        raise ValueError('actual-generation environment contains acceptance oracle material')
    if any(actual.iterdir()):
        raise ValueError('actual-result directory must be empty')
    manifest = manifest_records(evidence)
    if {p.name for p in (evidence / 'controlled').iterdir()} != {c + '.json' for c in CASES}:
        raise ValueError('controlled input population mismatch')
    count = 0
    for case_id in CASES:
        parts = []
        for label, envelope in controlled_cases(evidence, case_id, manifest):
            engine = Ripley()
            direct = domain.normalize_case(freeze(envelope['case']))
            # Spy on actual delegation for each case; the independently computed direct
            # result above is not returned by the spy or used to fabricate actuals.
            with patch.object(domain, 'normalize_case', wraps=domain.normalize_case) as delegated:
                run = hosting.run_controlled_case(engine, envelope)
                delegated.assert_called_once()
                if delegated.call_args.args[0] is not run['snapshot'].data['inputs']['case']:
                    raise AssertionError('governed frozen case not delegated directly')
            if (run['outcome'] != 'pending_owner_approval' or
                    engine.ledger.task_state(run['task'].id) != 'pending_owner_approval' or
                    not run['validation'].data['passed'] or
                    run['approval'].data['status'] != 'pending_owner_approval'):
                raise AssertionError('unexpected governed state')
            if tuple(r.kind for r in engine.ledger.records.values()) != CHAIN:
                raise AssertionError('unexpected governance record population')
            governed = run['result'].data['output']['availability_result']
            if canonical_json(governed) != canonical_json(direct):
                raise AssertionError('direct/governed payload mismatch')
            legacy = json.loads(canonical_json(governed))
            for key in ('governing', 'flags', 'excluded_evidence'):
                for entry in legacy[key]:
                    entry.pop('rule_id')
            parts.append((label, legacy))
            count += 1
        if case_id == 'N03':
            if [label for label, _ in parts] != ['N03-A', 'N03-B', 'N03-C']:
                raise AssertionError('unexpected independent subcase population')
            value = {'subcases': [dict(part, id=label) for label, part in parts]}
        else:
            if len(parts) != 1 or parts[0][0] is not None:
                raise AssertionError('unexpected ordinary case population')
            value = parts[0][1]
        (actual / (case_id + '.actual.json')).write_bytes(canonical_json(value) + b'\n')
    if count != 25:
        raise AssertionError('governed execution population mismatch')
    print('GOVERNED EXECUTIONS: 25/25 pending_owner_approval')
    print('DIRECT/GOVERNED EQUIVALENCE: 25/25 EXACT MATCH')


class StageBTests(unittest.TestCase):
    def envelope(self, case_id='F16'):
        return next(controlled_cases(EVIDENCE, case_id, manifest_records(EVIDENCE)))[1]

    def run_case(self, envelope=None, engine=None, **kwargs):
        engine = Ripley() if engine is None else engine
        return engine, hosting.run_controlled_case(engine, self.envelope() if envelope is None else envelope, **kwargs)

    def test_rules_hash_and_frozen_contract(self):
        self.assertEqual(sha(Path(domain.__file__).read_bytes()), RULES_HASH)
        self.assertIs(type(freeze({})), MappingProxyType)
        a = hosting.PlayerAvailabilityRulesAdapter()
        self.assertEqual((a.domain_id, a.version, a.task_type, a.replay_policy),
                         ('player-availability-rules', '1', 'reconcile', 'no'))
        self.assertEqual(a.expected_output, {'availability_result': MappingProxyType})

    def test_frozen_evidence_and_comparator(self):
        self.assertEqual(sha(ORACLE.read_bytes()), ORACLE_HASH)
        records = manifest_records(EVIDENCE)
        actual = {p.relative_to(EVIDENCE).as_posix() for p in EVIDENCE.rglob('*') if p.is_file()}
        self.assertEqual(actual, set(records) | {'manifest.json'})
        for path, record in records.items():
            data = (EVIDENCE / path).read_bytes()
            self.assertEqual((len(data), sha(data)), (record['bytes'], record['sha256']))
        run = subprocess.run([sys.executable, '-B', str(ORACLE), '--evidence', str(EVIDENCE), '--self-test'],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        for line in ('SELF-TEST CHECKS: 78', 'SELF-TEST MISSES: 0', 'SELF-TEST RESULT: PASS'):
            self.assertIn(line, run.stdout)

    def test_dependency_boundary(self):
        tree = ast.parse(Path(hosting.__file__).read_text(encoding='utf-8'))
        # Module imports affect both proofs. The remaining checks describe the
        # original inline path, which must still run from its minimal file set.
        tree.body = [node for node in tree.body
                     if isinstance(node, (ast.Import, ast.ImportFrom))
                     or getattr(node, 'name', None) in
                     ('PlayerAvailabilityRulesAdapter', 'run_controlled_case')]
        imports = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imports.update(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom):
                imports.add(n.module or '')
                imports.update(a.name for a in n.names)
        self.assertEqual(imports, {'collections.abc', 'Mapping', 'datetime', 'types',
                                   'MappingProxyType', 'core', 'IndependentValidator', 'Ledger',
                                   'MockWorker', 'canonical_json', 'freeze', '', 'player_availability_domain',
                                   'availability_output_schema', 'RULES_OUTPUT'})
        self.assertFalse(any(isinstance(n, ast.Name) and n.id in ('open', 'reference_actual', 'fixture_id')
                             for n in ast.walk(tree)))
        # No domain vocabulary tables or domain-value branching in the hosting module.
        literals = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertFalse(literals & {'DNP', 'LP', 'FP', 'Out', 'Doubtful', 'Questionable', 'BLANK',
                                     'UNKNOWN', 'UNLISTED', 'ELIGIBILITY_UNESTABLISHED', 'N07'})
        self.assertFalse(any(isinstance(n, ast.ExceptHandler) for n in ast.walk(tree)))
        for n in ast.walk(tree):
            if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Subscript):
                self.fail('hosting module must not inspect nested domain values')

    def test_delegation_sentinel(self):
        sentinel = {'opaque': ['sentinel', {'exact': True}]}
        with patch.object(domain, 'normalize_case', return_value=sentinel) as delegated:
            engine, run = self.run_case()
        delegated.assert_called_once()
        self.assertIs(delegated.call_args.args[0], run['snapshot'].data['inputs']['case'])
        self.assertIs(type(delegated.call_args.args[0]), MappingProxyType)
        self.assertEqual(canonical_json(run['result'].data['output']), canonical_json({'availability_result': sentinel}))
        self.assertEqual(run['outcome'], 'blocked_validation_failure')
        self.assertEqual(run['failure'].data['message'], 'NESTED_OUTPUT_SCHEMA_MISMATCH')

    def test_governed_population_and_external_comparator(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            for relative in ('ripley/__init__.py', 'ripley/core.py', 'ripley/workers.py',
                             'ripley/player_availability_domain.py', 'ripley/player_availability_hosting.py',
                             'ripley/availability_output_schema.py',
                             'tests/availability_fixture_loader.py', 'tests/test_player_availability_stage_b.py'):
                target = temp / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            controlled = temp / 'evidence' / 'controlled'
            controlled.mkdir(parents=True)
            for case_id in CASES:
                shutil.copyfile(EVIDENCE / 'controlled' / (case_id + '.json'), controlled / (case_id + '.json'))
            shutil.copyfile(EVIDENCE / 'manifest.json', controlled.parent / 'manifest.json')
            actual = temp / 'actual'
            actual.mkdir()
            generated = subprocess.run([sys.executable, '-B', str(temp / 'tests/test_player_availability_stage_b.py'),
                                        '--generate', str(controlled.parent), str(actual)],
                                       cwd=temp, capture_output=True, text=True)
            self.assertEqual(generated.returncode, 0, generated.stdout + generated.stderr)
            self.assertIn('GOVERNED EXECUTIONS: 25/25 pending_owner_approval', generated.stdout)
            self.assertIn('DIRECT/GOVERNED EQUIVALENCE: 25/25 EXACT MATCH', generated.stdout)
            compare = subprocess.run([sys.executable, '-B', str(ORACLE), '--evidence', str(EVIDENCE),
                                      '--actual', str(actual)], capture_output=True, text=True)
            self.assertEqual(compare.returncode, 0, compare.stdout + compare.stderr)
            self.assertIn('RESULT: ACCEPTED - STRICT PASS 23 OF 23', compare.stdout)
            print(generated.stdout.rstrip())
            print(compare.stdout.rstrip())

    def test_f16_record_chain(self):
        inputs = self.envelope()
        original = canonical_json(inputs)
        engine, run = self.run_case(inputs)
        ledger = engine.ledger
        self.assertIs(type(ledger), Ledger)
        self.assertIs(type(engine.validator), IndependentValidator)
        self.assertEqual(tuple(r.kind for r in ledger.records.values()), CHAIN)
        self.assertEqual(run['outcome'], 'pending_owner_approval')
        self.assertEqual(ledger.task_state(run['task'].id), 'pending_owner_approval')
        for r in ledger.records.values():
            self.assertEqual(r.content_hash, content_hash({'kind': r.kind, 'data': r.data, 'supersedes': r.supersedes}))
        s, t, a, r, v, rev, e, p = (run[k] for k in ('snapshot', 'task', 'attempt', 'result', 'validation',
                                                      'review', 'evidence', 'approval'))
        self.assertEqual(canonical_json(s.data['inputs']), original)
        self.assertEqual(s.data['observed_at'], DECLARED_AT)
        self.assertEqual(s.data['sources'], tuple(inputs['evidence_references']))
        self.assertEqual(s.data['data_quality'], 'fictional-controlled')
        self.assertNotIn('capture_references', s.data)
        self.assertEqual((s.data['domain_id'], s.data['domain_version']), ('player-availability-rules', '1'))
        self.assertEqual((t.data['input_snapshot_id'], t.data['task_type'], t.data['replay_policy']), (s.id, 'reconcile', 'no'))
        self.assertEqual(t.data['allowed_workers'], ('mock-worker',))
        self.assertEqual(t.data['expected_output'], ('availability_result',))
        self.assertEqual(t.data['resource_ceiling'], 'no external calls')
        self.assertEqual(t.data['task_key'], content_hash({'domain_id': 'player-availability-rules',
            'domain_version': '1', 'task_type': 'reconcile', 'inputs': s.data['inputs']}))
        self.assertEqual((a.data['task_id'], a.data['worker'], a.data['execution'], a.data['attempt_number']),
                         (t.id, 'mock-worker', 'inline', 1))
        self.assertEqual((r.data['task_id'], r.data['attempt_id'], r.data['input_snapshot_id'],
                          r.data['worker'], r.data['execution'], r.data['cost']),
                         (t.id, a.id, s.id, 'mock-worker', 'deterministic', 0))
        self.assertEqual(canonical_json(r.data['output']['availability_result']),
                         canonical_json(domain.normalize_case(freeze(inputs['case']))))
        self.assertEqual((v.data['result_id'], v.data['result_hash'], v.data['validator'], v.data['validator_version'],
                          v.data['ruleset'], v.data['passed']),
                         (r.id, r.content_hash, 'independent-validator', '2', 'closed-output-shape-v2', True))
        self.assertEqual(v.data['contract_hash'], content_hash({'top_level': {'availability_result': 'mappingproxy'},
            'closed_schema': hosting.PlayerAvailabilityRulesAdapter().independent_output_schema}))
        self.assertEqual((rev.data['result_id'], rev.data['validation_id'], rev.data['result_hash'],
                          rev.data['validation_hash'], rev.data['decision']),
                         (r.id, v.id, r.content_hash, v.content_hash, 'acceptable'))
        self.assertEqual(set(e.data), {'task_id', 'snapshot_id', 'result_id', 'validation_id', 'review_id', 'hashes'})
        self.assertEqual(tuple(e.data[k] for k in ('task_id', 'snapshot_id', 'result_id', 'validation_id', 'review_id')),
                         (t.id, s.id, r.id, v.id, rev.id))
        self.assertEqual(dict(e.data['hashes']), {record.id: record.content_hash for record in (t, s, r, v, rev)})
        self.assertNotIn(a.id, e.data['hashes'])
        self.assertEqual((p.data['evidence_id'], p.data['evidence_hash'], p.data['task_id'], p.data['result_hash'],
                          p.data['status'], p.data['authority']),
                         (e.id, e.content_hash, t.id, r.content_hash, 'pending_owner_approval', 'owner'))
        self.assertIsNone(p.supersedes)
        transitions = [x for x in ledger.records.values() if x.kind == 'task_transition']
        states = ('submitted', 'running', 'validated', 'pending_owner_approval')
        for i, x in enumerate(transitions):
            self.assertEqual((x.data['task_id'], x.data['from_state'], x.data['to_state'],
                              x.data['preceding_transition_id']),
                             (t.id, states[i], states[i+1], transitions[i-1].id if i else None))
            self.assertNotIn(x.id, e.data['hashes'])
        inputs['case']['observations'].clear()
        self.assertEqual(canonical_json(s.data['inputs']), original)

    def test_fresh_ledger_determinism_and_identity_binding(self):
        envelope = self.envelope()
        _, first = self.run_case(envelope)
        _, second = self.run_case(envelope)
        self.assertNotEqual(first['task'].id, second['task'].id)
        self.assertEqual(first['snapshot'].content_hash, second['snapshot'].content_hash)
        self.assertEqual(first['task'].data['task_key'], second['task'].data['task_key'])
        self.assertEqual(canonical_json(first['result'].data['output']), canonical_json(second['result'].data['output']))
        self.assertNotEqual(first['result'].content_hash, second['result'].content_hash)
        changed = copy.deepcopy(envelope)
        changed['case']['observations'].pop()
        _, third = self.run_case(changed)
        self.assertNotEqual(first['snapshot'].content_hash, third['snapshot'].content_hash)
        self.assertNotEqual(first['task'].data['task_key'], third['task'].data['task_key'])
        self.assertNotEqual(canonical_json(first['result'].data['output']), canonical_json(third['result'].data['output']))
        self.assertEqual(canonical_json(third['result'].data['output']['availability_result']),
                         canonical_json(domain.normalize_case(freeze(changed['case']))))
        altered = copy.deepcopy(envelope)
        # Different public fictional reference; a declaration change, not source verification.
        altered['evidence_references'] = ['sha256:' + sha((EVIDENCE / 'controlled/F01.json').read_bytes())]
        _, fourth = self.run_case(altered)
        self.assertNotEqual(first['snapshot'].content_hash, fourth['snapshot'].content_hash)
        self.assertNotEqual(first['task'].data['task_key'], fourth['task'].data['task_key'])
        self.assertEqual(canonical_json(first['result'].data['output']), canonical_json(fourth['result'].data['output']))

    def test_same_ledger_pending_duplicate(self):
        envelope = self.envelope()
        with patch.object(domain, 'normalize_case', wraps=domain.normalize_case) as delegated:
            engine, first = self.run_case(envelope)
            before = tuple(engine.ledger.records)
            _, again = self.run_case(envelope, engine)
            delegated.assert_called_once()
        self.assertEqual(again['outcome'], 'duplicate_of_existing_task')
        self.assertEqual(again['task'].id, first['task'].id)
        self.assertEqual(tuple(engine.ledger.records)[:-1], before)
        added = tuple(engine.ledger.records.values())[-1]
        self.assertEqual((added.kind, added.data['task_id']), ('duplicate_submission', first['task'].id))
        self.assertIsNone(again['snapshot'])
        self.assertIsNone(again['attempt'])

    def test_declaration_and_envelope_refusals_before_records(self):
        for variant in ('missing', 'wrong', 'extra'):
            with self.subTest(variant=variant):
                e = self.envelope()
                if variant == 'missing':
                    del e['evidence_class']
                elif variant == 'wrong':
                    e['evidence_class'] = 'undeclared'
                else:
                    e['unexpected'] = 'fixture-only'
                engine = Ripley()
                with self.assertRaises(ValueError):
                    hosting.run_controlled_case(engine, e)
                self.assertFalse(engine.ledger.records)
                with self.assertRaises(ValueError):
                    engine.run(hosting.PlayerAvailabilityRulesAdapter(), e, correction_budget=0)
                self.assertFalse(engine.ledger.records)

    def assert_blocked(self, engine, run, outcome):
        self.assertEqual(run['outcome'], outcome)
        self.assertEqual(engine.ledger.task_state(run['task'].id), 'blocked')
        self.assertIsNone(run['evidence'])
        self.assertIsNone(run['approval'])
        self.assertFalse(any(r.kind in ('evidence', 'approval') for r in engine.ledger.records.values()))
        self.assertEqual(sum(r.kind == 'execution_attempt' for r in engine.ledger.records.values()), 1)
        self.assertEqual(run['corrections'], ())

    def test_missing_neutral_field(self):
        e = self.envelope()
        del e['case']['game']
        engine, run = self.run_case(e)
        self.assert_blocked(engine, run, 'blocked_worker_failure')
        self.assertIsNone(run['result'])

    def test_rules_exception(self):
        with patch.object(domain, 'normalize_case', side_effect=RuntimeError('fictional test failure')):
            engine, run = self.run_case()
        self.assert_blocked(engine, run, 'blocked_worker_failure')
        self.assertEqual(run['failure'].data['message'], 'fictional test failure')
        self.assertIsNone(run['result'])

    def test_invalid_envelope_output(self):
        with patch.object(hosting.PlayerAvailabilityRulesAdapter, 'predict', return_value={'wrong': {}}):
            engine, run = self.run_case()
        self.assert_blocked(engine, run, 'blocked_budget_exhausted')
        self.assertFalse(run['validation'].data['passed'])
        self.assertEqual(run['blocked'].data['budget'], 0)

    def test_nonserializable_output(self):
        with patch.object(domain, 'normalize_case', return_value={'opaque': object()}):
            engine, run = self.run_case()
        self.assert_blocked(engine, run, 'blocked_worker_failure')
        self.assertIsNone(run['result'])

    def test_non_json_input_refused(self):
        e = self.envelope()
        e['case']['unexpected'] = object()
        engine = Ripley()
        with self.assertRaises(TypeError):
            hosting.run_controlled_case(engine, e)
        self.assertFalse(engine.ledger.records)

    def test_unsupported_mode_refused(self):
        engine = Ripley()
        for mode in ('subprocess', 'invalid'):
            with self.subTest(mode=mode), patch.object(engine, 'run', side_effect=AssertionError('must not enter Core')):
                with self.assertRaises(ValueError):
                    hosting.run_controlled_case(engine, self.envelope(), execution=mode)
            self.assertFalse(engine.ledger.records)

    def test_worker_not_allowed(self):
        class OtherWorker(MockWorker):
            identity = 'not-allowed'
        engine = Ripley()
        with self.assertRaises(PermissionError):
            hosting.run_controlled_case(engine, self.envelope(), worker=OtherWorker())
        self.assertFalse(engine.ledger.records)

    def test_n07_domain_disposition_not_runtime_approval(self):
        engine, run = self.run_case(self.envelope('N07'))
        result = run['result'].data['output']['availability_result']
        self.assertEqual(result['safe_disposition'], 'REJECTED_BEFORE_PLAYER_EVALUATION')
        self.assertIs(result['player_evaluation_performed'], False)
        self.assertIs(result['eligibility_evaluation_performed'], False)
        self.assertTrue(run['validation'].data['passed'])
        self.assertEqual(engine.ledger.task_state(run['task'].id), 'pending_owner_approval')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--generate':
        parser = argparse.ArgumentParser()
        parser.add_argument('--generate', nargs=2, required=True, metavar=('EVIDENCE', 'ACTUAL'))
        args = parser.parse_args()
        generate_governed(*args.generate)
    else:
        unittest.main()
