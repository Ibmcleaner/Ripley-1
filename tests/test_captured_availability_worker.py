"""Single-week Worker proof using only generated fictional captures."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

from ripley.capture import capture_file, _object_path
from ripley.core import MockWorker, Ripley, canonical_json, content_hash
from ripley.isolation import ProcessObservation, observe_subprocess
from ripley.player_availability_domain import normalize_case
from ripley.player_availability_hosting import (CapturedAvailabilityAdapter,
    CapturedAvailabilityWorker, TestAvailabilityWorker as GuardWorker)
from ripley.storage import SQLiteLedger
from test_partition import (CUTOFF, KICKOFF, RECEIVED, REQUEST, START, TF_RECEIVED, assemble,
                            game, injury, partition, schedule, weekly)


CANARIES = {
    'RIPLEY_SPORTSDATAIO_API_KEY': 'fictional-vendor-environment-canary',
    'RIPLEY_TEST_UNRELATED_PARENT_VALUE': 'fictional-unrelated-environment-canary',
}


class CapturedAvailabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / 'ledger.sqlite'
        self.store = self.root / 'store'
        self.ledger = SQLiteLedger(self.db)
        self.engine = Ripley(self.ledger, capture_store=self.store)
        self.adapter = CapturedAvailabilityAdapter()

    def capture(self, name, raw):
        source = self.root / name
        source.write_bytes(raw)
        return capture_file(self.ledger, self.store, source, approved_root=self.root,
                            source_id='fictional-sportsdataio', source_location=name,
                            supplied_by='fictional-fixture', content_type='application/json')

    def bundle(self, *, change=None, schedule_received=RECEIVED, weekly_received=RECEIVED):
        entries, receipts = [], []
        for ref, endpoint, raw, start, received, dep, season in (
            ('fictional-week', 'injuries-week', [injury(1, 10)], REQUEST, weekly_received,
             'fictional-timeframe', None),
            ('fictional-timeframe', 'timeframes-current', {'ApiSeason': '2030REG', 'ApiWeek': '1'},
             START, TF_RECEIVED, None, None),
            ('fictional-schedule', 'schedules-basic', [game(100, 10, 11)],
             REQUEST, schedule_received, None, '2030REG'),
        ):
            receipt = self.capture(ref, json.dumps(raw).encode('utf-8'))
            receipts.append(receipt)
            entries.append(dict(capture_id=ref, endpoint=endpoint, bytes=receipt.data['size_bytes'],
                                sha256=receipt.data['sha256'], request_started_at_utc=start,
                                response_received_at_utc=received, depends_on_capture_id=dep,
                                requested_season=season))
        if change:
            change(entries)
        manifest = self.capture('acquisition', b'\r\n'.join(canonical_json(entry) for entry in entries))
        receipts.append(manifest)
        inputs = dict(game_id=100, cutoff=CUTOFF, evaluation_at=CUTOFF,
                      evidence_policy='fictional-availability-by-capture',
                      acquisition_capture_id=manifest.id)
        refs = [dict(capture_id=r.id, receipt_hash=r.content_hash) for r in receipts]
        return inputs, refs, receipts

    def execute(self, bundle, worker=None, execution='subprocess'):
        inputs, refs, _ = bundle
        worker = worker or CapturedAvailabilityWorker()
        return self.engine.run(self.adapter, inputs, worker=worker, allowed_workers=(worker.identity,),
                               execution=execution, capture_references=refs)

    def packet(self):
        return next(r.data['packet'] for r in self.ledger.records.values()
                    if r.kind == 'execution_request')

    def wire_packet(self, receipts):
        packet = dict(self.packet())
        source = {r.id: r for r in receipts}
        packet['evidence'] = [dict(item, text=_object_path(self.store, source[item['capture_id']]
            .data['sha256']).read_bytes().decode('utf-8')) for item in packet['evidence']]
        packet['deadline_at'] = None
        return packet

    def test_valid_durable_bundle_and_rederivation(self):
        bundle = self.bundle()
        result = self.execute(bundle)
        self.assertEqual(result['outcome'], 'pending_owner_approval', result['failure'])
        output = result['result'].data['output']['availability_result']
        batch = weekly(injury(1, 10))
        case, _ = assemble(batch, partition(batch, schedule(game(100, 10, 11))), 100)
        self.assertEqual(content_hash(output['stage_a']), content_hash(normalize_case(case)))
        self.assertEqual(content_hash(output['stage_a']),
                         'a722b3cf4cb3457c779048775ac4a13fdac071123b5970bcd65a75fa28f10afd')
        self.assertEqual(output['stage_a']['values'][0]['literal_value'], 'Out')
        self.assertEqual({item['capture_id'] for item in output['capture_citations']},
                         {entry['capture_id'] for entry in bundle[1]})
        self.assertEqual([item['acquisition_capture_ref'] for item in output['capture_citations']],
                         [None, 'fictional-week', 'fictional-timeframe', 'fictional-schedule'])
        pinned = self.packet()['evidence']
        for item in pinned:
            receipt = self.ledger.records[item['capture_id']]
            self.assertEqual(dict(item), dict(capture_id=receipt.id, receipt_hash=receipt.content_hash,
                             content_sha256=receipt.data['sha256'], size_bytes=receipt.data['size_bytes']))
        self.assertEqual(SQLiteLedger(self.db).records[result['result'].id].content_hash,
                         result['result'].content_hash)
        self.assertEqual(self.execute(bundle)['outcome'], 'duplicate_of_existing_task')

    def test_parameters_and_subprocess_are_mandatory(self):
        inputs, refs, receipts = self.bundle()
        for bad, mode in ((dict(inputs, case={}), 'subprocess'),
                          (dict(inputs, acquisition_capture_id=str(uuid.uuid4())), 'subprocess'),
                          (inputs, 'inline')):
            with self.subTest(inputs=bad, execution=mode):
                with self.assertRaises(ValueError):
                    self.execute((bad, refs, receipts), execution=mode)
        self.assertFalse(any(r.kind == 'execution_attempt' for r in self.ledger.records.values()))

    def test_captured_adapter_refuses_mock_before_ledger_writes(self):
        prior_records = tuple(self.ledger.records)
        for mode in ('inline', 'subprocess'):
            with self.subTest(execution=mode):
                with self.assertRaisesRegex(ValueError, '^WORKER_EVIDENCE_KIND_MISMATCH$'):
                    self.execute(({'case': {}}, (), ()), MockWorker(), execution=mode)
        self.assertEqual(tuple(self.ledger.records), prior_records)

    def test_evidence_fed_dependency_boundary(self):
        source = Path(sys.modules[CapturedAvailabilityAdapter.__module__].__file__)
        tree = ast.parse(source.read_text(encoding='utf-8'))
        path = {'CapturedAvailabilityAdapter', 'CapturedAvailabilityWorker',
                '_descriptor_fields', '_bind_acquisition_record'}
        imports = set()
        for top in tree.body:
            if not isinstance(top, (ast.Import, ast.ImportFrom)) and getattr(top, 'name', None) not in path:
                continue
            for node in ast.walk(top):
                if isinstance(node, ast.Import):
                    imports.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    prefix = '.' * node.level + (node.module or '')
                    imports.update(f'{prefix}:{alias.name}' for alias in node.names)
        self.assertEqual(imports, {
            'collections.abc:Mapping', 'datetime:datetime', 'types:MappingProxyType',
            '.core:IndependentValidator', '.core:Ledger', '.core:MockWorker',
            '.core:canonical_json', '.core:freeze', '.core:decode_protocol_object',
            '.availability_output_schema:CAPTURED_OUTPUT',
            '.:player_availability_domain',
            '.sportsdataio_injury_reader:CaptureDescriptor',
            '.sportsdataio_injury_reader:read_weekly_capture',
            '.sportsdataio_partition_assembler:assemble_partitioned_case',
            '.sportsdataio_schedule_adapter:ScheduleDescriptor',
            '.sportsdataio_schedule_adapter:partition_batch_games',
            '.sportsdataio_schedule_adapter:read_schedule_capture',
        })

    def test_existing_capture_failure_codes(self):
        inputs, refs, receipts = self.bundle()
        for expected, ref in (
            ('receipt_missing', dict(refs[0], capture_id=str(uuid.uuid4()))),
            ('receipt_hash_mismatch', dict(refs[0], receipt_hash='0'*64)),
            ('artifact_mismatched', refs[0]),
        ):
            with self.subTest(expected=expected):
                if expected == 'artifact_mismatched':
                    _object_path(self.store, receipts[0].data['sha256']).write_bytes(b'tampered')
                report = self.execute((inputs, [ref, *refs[1:]], receipts))
                self.assertEqual(report['outcome'], 'blocked_capture_verification')
                self.assertIn(expected, canonical_json(report['capture_verification'].data).decode())
                self.assertIsNone(report['attempt'])

    def test_schedule_cutoff_equality_and_after(self):
        at_cutoff = self.execute(self.bundle(schedule_received=CUTOFF))
        self.assertEqual(at_cutoff['outcome'], 'pending_owner_approval')
        after_cutoff = self.execute(self.bundle(schedule_received='2030-01-01T10:04:00.000001+00:00'))
        self.assertEqual(after_cutoff['outcome'], 'blocked_worker_failure')
        self.assertIsNone(after_cutoff['result'])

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
                bundle = self.bundle()
                bundle[0].update(evaluation_at=evaluation, cutoff=cutoff)
                run = self.execute(bundle)
                if label in ('equal', 'after'):
                    self.assertEqual(run['outcome'], 'blocked_worker_failure')
                    self.assertEqual(run['failure'].data['error']['message'],
                                     'ASSEMBLY_GAME_INELIGIBLE')
                    self.assertIsNone(run['result'])
                    self.assertIsNone(run['evidence'])
                    self.assertIsNone(run['approval'])
                    self.assertEqual(self.ledger.task_state(run['task'].id), 'blocked')
                else:
                    self.assertEqual(run['outcome'], 'pending_owner_approval')
                    stage = run['result'].data['output']['availability_result']['stage_a']
                    self.assertIsNotNone(run['evidence'])
                    self.assertIsNotNone(run['approval'])
                    if label == 'cutoff_after':
                        self.assertEqual(stage['safe_disposition'], 'REJECTED_BEFORE_PLAYER_EVALUATION')
                        self.assertEqual([flag['code'] for flag in stage['flags']], ['INVALID_CUTOFF'])
                        self.assertFalse(stage['player_evaluation_performed'])
                        self.assertFalse(stage['eligibility_evaluation_performed'])
                        self.assertEqual(stage['supported_players'], ())
                        self.assertEqual(stage['values'], ())
                    else:
                        self.assertNotIn('INVALID_CUTOFF', [flag['code'] for flag in stage['flags']])
                        self.assertTrue(stage['supported_players'])
                for kind, record in (('evidence', run['evidence']), ('approval', run['approval'])):
                    self.assertEqual(sum(r.kind == kind and r.data.get('task_id') == run['task'].id
                                         for r in self.ledger.records.values()), int(record is not None))

    def test_weekly_capture_after_cutoff_yields_no_qualifying_evidence(self):
        report = self.execute(self.bundle(weekly_received='2030-01-01T10:04:00.000001+00:00'))
        self.assertEqual(report['outcome'], 'pending_owner_approval')
        stage_a = report['result'].data['output']['availability_result']['stage_a']
        self.assertEqual(stage_a['safe_disposition'], 'NO_QUALIFYING_EVIDENCE')
        self.assertEqual(stage_a['eligible_evidence'], ())
        self.assertEqual(stage_a['governing'], ())

    def test_host_packet_boundary_empty_directory_and_byte_integrity(self):
        bundle = self.bundle()
        original = self.execute(bundle)['result'].data['output']
        packet = self.wire_packet(bundle[2])
        empty = self.root / 'empty'
        empty.mkdir()
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]))

        def launch(value):
            return subprocess.run([sys.executable, '-B', '-m', 'ripley.worker_host'],
                                  input=canonical_json(value), capture_output=True,
                                  cwd=empty, env=env, check=False, timeout=15)

        response = launch(packet)
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertEqual(content_hash(json.loads(response.stdout)['output']), content_hash(original))
        self.assertEqual(response.stderr, b'')
        self.assertEqual(launch(dict(packet, private='host-only')).returncode, 2)
        packet['evidence'][0]['text'] += ' '
        self.assertEqual(launch(packet).returncode, 2)
        self.assertEqual(list(empty.iterdir()), [])

    def test_guard_attempt_blocks_run_without_result(self):
        with patch.dict(os.environ, dict(CANARIES, RIPLEY_ENABLE_TEST_WORKERS='1')):
            report = self.execute(self.bundle(), GuardWorker())
        self.assertEqual(report['outcome'], 'blocked_host_failure')
        self.assertEqual(report['failure'].data['returncode'], 3)
        self.assertIn('network_guard_attempts=1', str(report['failure'].data['diagnostics']))
        self.assertEqual(report['results'], ())
        ledger_bytes = canonical_json(tuple(record.data for record in self.ledger.records.values()))
        for value in CANARIES.values():
            self.assertNotIn(value.encode(), ledger_bytes)

    def test_evidence_worker_environment_and_output_are_clean(self):
        popen = subprocess.Popen
        streams = []

        def launch(*args, **kwargs):
            expected = ({'SystemRoot': os.environ['SystemRoot']}
                        if os.name == 'nt' and 'SystemRoot' in os.environ else {})
            self.assertEqual(kwargs['env'], expected)
            child = popen(*args, **kwargs)
            communicate = child.communicate

            def observe(*args, **kwargs):
                result = communicate(*args, **kwargs)
                streams.extend(result)
                return result

            child.communicate = observe
            return child

        with patch.dict(os.environ, dict(CANARIES, RIPLEY_ENABLE_TEST_WORKERS='1')), \
                patch('ripley.isolation.subprocess.Popen', side_effect=launch):
            result = self.execute(self.bundle())
        self.assertEqual(result['outcome'], 'pending_owner_approval', result['failure'])
        findings = result['result'].data['output']['availability_result']
        self.assertEqual(content_hash(findings['stage_a']),
                         'a722b3cf4cb3457c779048775ac4a13fdac071123b5970bcd65a75fa28f10afd')
        self.assertEqual(len(streams), 2)
        self.assertTrue(streams[0])
        ledger_bytes = canonical_json(tuple(record.data for record in self.ledger.records.values()))
        for value in CANARIES.values():
            for payload in (*streams, canonical_json(result['result'].data), ledger_bytes):
                self.assertNotIn(value.encode(), payload)
        request = next(record for record in self.ledger.records.values()
                       if record.kind == 'execution_request')
        self.assertEqual(request.data['runtime']['python_version'], sys.version)
        self.assertEqual(request.data['runtime']['platform'], sys.platform)
        self.assertEqual(request.data['runtime']['dependency_versions'], {})

    def test_provider_launch_preserves_implicit_inheritance(self):
        with patch.dict(os.environ, CANARIES), patch('ripley.isolation.subprocess.Popen',
                                                   side_effect=OSError('fictional')) as start:
            result = observe_subprocess({'worker_identity': 'anthropic-worker'},
                                        None, None, None, '1.1')
        self.assertEqual(result.failure['stage'], 'host_failure')
        start.assert_called_once()
        self.assertNotIn('env', start.call_args.kwargs)

    def test_top_level_extra_output_is_rejected(self):
        with patch('ripley.isolation.observe_subprocess', return_value=ProcessObservation(
                result={'output': {'availability_result': {}, 'extra': 1}})):
            report = self.execute(self.bundle())
        self.assertEqual(report['outcome'], 'blocked_budget_exhausted')
        self.assertFalse(report['validation'].data['passed'])

    def test_manifest_role_confusion_and_missing_payload(self):
        for change, code in (
            (lambda rows: rows[0].update(endpoint='schedules-basic'), 'CAPTURE_ENDPOINT_MISMATCH'),
            (lambda rows: rows.pop(), 'ACQUISITION_PAYLOAD_MISMATCH'),
            (lambda rows: rows[0].update(bytes=0), 'ACQUISITION_PAYLOAD_MISMATCH'),
        ):
            with self.subTest(code=code):
                report = self.execute(self.bundle(change=change))
                self.assertEqual(report['outcome'], 'blocked_worker_failure')
                self.assertEqual(report['failure'].data['error']['message'], code)

    def test_evidence_size_and_reference_count_limits(self):
        inputs, refs, receipts = self.bundle()
        record = self.capture('large', b' ' * (1048576 + 1))
        refs[0] = dict(capture_id=record.id, receipt_hash=record.content_hash)
        report = self.execute((inputs, refs, receipts))
        self.assertEqual(report['outcome'], 'blocked_evidence_delivery')
        self.assertEqual(report['failure'].data['message'], 'artifact_too_large')
        self.assertIsNone(report['attempt'])
        with self.assertRaisesRegex(ValueError, '^invalid capture references$'):
            self.execute((inputs, refs * 4 + refs[:1], receipts))
