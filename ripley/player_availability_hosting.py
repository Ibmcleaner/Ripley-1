"""Bounded fictional availability hosting proofs.

The existing mock-worker label and fictional declaration are proof metadata,
not authenticated provenance or a privacy control.
"""
from collections.abc import Mapping
from datetime import datetime
from types import MappingProxyType

from .core import IndependentValidator, Ledger, MockWorker, canonical_json, freeze
from . import player_availability_domain


class PlayerAvailabilityRulesAdapter:
    domain_id = 'player-availability-rules'
    version = '1'
    task_type = 'reconcile'
    replay_policy = 'no'
    expected_output = {'availability_result': MappingProxyType}

    @property
    def independent_output_schema(self):
        from .availability_output_schema import RULES_OUTPUT

        return RULES_OUTPUT

    @staticmethod
    def _check_envelope(inputs):
        # Declaration is a tripwire, not evidence that data is actually fictional.
        if not isinstance(inputs, Mapping) or inputs.get('evidence_class') != 'controlled_fictional':
            raise ValueError('controlled fictional declaration required')
        if set(inputs) != {'evidence_class', 'declared_at', 'evidence_references', 'case'}:
            raise ValueError('invalid hosting envelope fields')
        declared_at = inputs['declared_at']
        if not isinstance(declared_at, str) or datetime.fromisoformat(declared_at.replace('Z', '+00:00')).utcoffset() is None:
            raise ValueError('declared instant with offset required')
        references = inputs['evidence_references']
        if (not isinstance(references, (list, tuple)) or not references or
                not all(isinstance(ref, str) and ref for ref in references)):
            raise ValueError('declared evidence references required')
        if not isinstance(inputs['case'], Mapping):
            raise ValueError('neutral case mapping required')

    def snapshot_metadata(self, inputs):
        self._check_envelope(inputs)
        return {'observed_at': inputs['declared_at'],
                'sources': inputs['evidence_references'],
                'data_quality': 'fictional-controlled'}

    def predict(self, inputs):
        self._check_envelope(inputs)
        # Pass the original frozen neutral mapping, without thawing or rewriting.
        output = {'availability_result': player_availability_domain.normalize_case(inputs['case'])}
        # Check representability before Core inserts a Result; do not replace the payload.
        canonical_json(freeze(output))
        return output


def run_controlled_case(engine, inputs, *, execution='inline', worker=None):
    """Bounded entry point; no Capture, durable store, or provider dispatch.

    The calling test harness owns fictional-input selection. The declaration
    check precedes even Core's duplicate-submission path.
    """
    if execution != 'inline':
        raise ValueError('only inline execution is admitted')
    if worker is None:
        worker = MockWorker()
    if type(worker) is not MockWorker or worker.identity != 'mock-worker':
        raise PermissionError('only the existing mock-worker is admitted')
    if type(engine.ledger) is not Ledger or engine.capture_store is not None:
        raise ValueError('in-memory Ledger without Capture required')
    if type(engine.validator) is not IndependentValidator:
        raise ValueError('existing independent validator required')
    adapter = PlayerAvailabilityRulesAdapter()
    adapter._check_envelope(inputs)
    return engine.run(adapter, inputs, worker=worker, allowed_workers=('mock-worker',),
                      correction_budget=0, execution='inline')


class CapturedAvailabilityAdapter:
    domain_id = 'captured-player-availability'
    version = '1'
    task_type = 'reconcile'
    replay_policy = 'safe'
    requires_evidence = True
    timeout_seconds = 15
    expected_output = {'availability_result': MappingProxyType}

    @property
    def independent_output_schema(self):
        from .availability_output_schema import CAPTURED_OUTPUT

        return CAPTURED_OUTPUT

    @staticmethod
    def check_evidence_inputs(inputs, capture_ids):
        _check_captured_inputs(inputs, capture_ids, 'fictional-availability-by-capture', (4,))

    def snapshot_metadata(self, inputs):
        return {'observed_at': inputs['evaluation_at'], 'sources': ('captured-evidence',),
                'data_quality': 'fictional-controlled'}

    def reconcile(self, inputs, evidence):
        from .sportsdataio_injury_reader import CaptureDescriptor, read_weekly_capture
        from .sportsdataio_partition_assembler import assemble_partitioned_case
        from .sportsdataio_schedule_adapter import (ScheduleDescriptor, partition_batch_games,
                                                    read_schedule_capture)

        entries, citations = _bind_acquisition_record(evidence, inputs['acquisition_capture_id'])
        linked = [entry for entry in entries.values() if entry[0]['depends_on_capture_id'] is not None]
        if len(linked) != 1:
            raise ValueError('ACQUISITION_DEPENDENCY_INVALID')
        weekly, weekly_bytes = linked[0]
        timeframe_ref = weekly['depends_on_capture_id']
        if timeframe_ref not in entries or timeframe_ref == weekly['capture_id']:
            raise ValueError('ACQUISITION_DEPENDENCY_INVALID')
        timeframe, timeframe_bytes = entries[timeframe_ref]
        schedule, schedule_bytes = next(pair for ref, pair in entries.items()
                                        if ref not in (weekly['capture_id'], timeframe_ref))
        batch = read_weekly_capture(weekly_bytes,
            CaptureDescriptor(*_descriptor_fields(weekly), timeframe_ref),
            timeframe_bytes, CaptureDescriptor(*_descriptor_fields(timeframe)))
        snapshot = read_schedule_capture(schedule_bytes,
            ScheduleDescriptor(*_descriptor_fields(schedule), schedule.get('requested_season')))
        partition = partition_batch_games(batch, snapshot, cutoff=inputs['cutoff'],
                                          evaluation_at=inputs['evaluation_at'])
        case, _ = assemble_partitioned_case(batch, partition, inputs['game_id'],
                                             evidence_policy={'availability_by_capture': True})
        result = player_availability_domain.normalize_case(case)
        if set(result) - _STAGE_A_KEYS:
            raise ValueError('AVAILABILITY_RESULT_INVALID')
        return {'availability_result': {'stage_a': result, 'capture_citations': citations}}


_STAGE_A_KEYS = frozenset((
    'supported_players', 'unresolved_observations', 'eligible_evidence', 'observation_history',
    'review_reasons', 'values', 'governing', 'excluded_evidence', 'superseded', 'conflicts',
    'flags', 'safe_disposition', 'human_review_required', 'player_evaluation_performed',
    'eligibility_evaluation_performed',
))


def _check_captured_inputs(inputs, capture_ids, policy, bundle_sizes):
    if (not isinstance(inputs, Mapping) or set(inputs) != {
            'game_id', 'cutoff', 'evaluation_at', 'evidence_policy', 'acquisition_capture_id'}
            or type(inputs['game_id']) is not int or inputs['evidence_policy'] != policy
            or not isinstance(inputs['acquisition_capture_id'], str)):
        raise ValueError('AVAILABILITY_PARAMETERS_INVALID')
    if len(capture_ids) not in bundle_sizes or inputs['acquisition_capture_id'] not in capture_ids:
        raise ValueError('AVAILABILITY_BUNDLE_INVALID')
    for key in ('cutoff', 'evaluation_at'):
        try:
            instant = datetime.fromisoformat(inputs[key].replace('Z', '+00:00'))
            if instant.utcoffset() is None:
                raise ValueError
        except (AttributeError, TypeError, ValueError):
            raise ValueError('AVAILABILITY_PARAMETERS_INVALID') from None


def _descriptor_fields(entry):
    return (entry['capture_id'], entry['endpoint'], entry['bytes'], entry['sha256'],
            entry['request_started_at_utc'], entry['response_received_at_utc'])


def _bind_acquisition_record(evidence, acquisition_id, expected_payloads=3, *, pair_identical=False):
    from .core import decode_protocol_object

    payloads = {}
    for item in evidence:
        if item['capture_id'] == acquisition_id:
            manifest = item['text']
        else:
            key = (item['content_sha256'], item['size_bytes'])
            if key in payloads and not pair_identical:
                raise ValueError('ACQUISITION_PAYLOAD_AMBIGUOUS')
            payloads.setdefault(key, []).append(item)
    if pair_identical:
        for bucket in payloads.values():
            # Pop the lowest ledger identifier first, independently of delivery order.
            bucket.sort(key=lambda item: item['capture_id'], reverse=True)
    entries = {}
    citations = [{'capture_id': acquisition_id, 'acquisition_capture_ref': None}]
    for line in manifest.split('\n'):
        if not line.strip():
            continue
        try:
            entry = decode_protocol_object(line.lstrip().encode('utf-8'))
            ref, endpoint, size, digest, start, received = _descriptor_fields(entry)
            dependency = entry['depends_on_capture_id']
            if (not all(isinstance(value, str) and value for value in
                        (ref, endpoint, digest, start, received))
                    or type(size) is not int or ref in entries
                    or (dependency is not None and not isinstance(dependency, str))):
                raise ValueError
        except (KeyError, TypeError, ValueError, RecursionError):
            raise ValueError('ACQUISITION_RECORD_INVALID') from None
        key = (digest, size)
        if key not in payloads:
            raise ValueError('ACQUISITION_PAYLOAD_MISMATCH')
        bucket = payloads[key]
        item = bucket.pop()
        if not bucket:
            del payloads[key]
        entries[ref] = (entry, item['text'].encode('utf-8'))
        citations.append({'capture_id': item['capture_id'], 'acquisition_capture_ref': ref})
    if payloads or len(entries) != expected_payloads:
        raise ValueError('ACQUISITION_PAYLOAD_MISMATCH')
    return entries, citations


class CapturedAvailabilityWorker:
    identity = 'player-availability-worker'

    def produce(self, task, snapshot, adapter):
        return adapter.reconcile(snapshot['inputs'], snapshot['evidence'])


class TestAvailabilityWorker(CapturedAvailabilityWorker):
    identity = 'test-availability-worker'

    def produce(self, task, snapshot, adapter):
        import os
        import socket

        if any(name in os.environ for name in
               ('RIPLEY_SPORTSDATAIO_API_KEY', 'RIPLEY_TEST_UNRELATED_PARENT_VALUE')):
            raise RuntimeError('unexpected inherited environment')
        with socket.create_connection(('127.0.0.1', 1), timeout=0.1):
            raise AssertionError('connect unexpectedly succeeded')


class CapturedAvailabilityHistoryAdapter(CapturedAvailabilityAdapter):
    domain_id = 'captured-player-availability-history'
    version = '1'
    expected_output = {'availability_history_result': MappingProxyType}
    fictional_policy = 'fictional-availability-history'
    owner_local_policy = 'owner-local-licensed-availability-history'

    @property
    def independent_output_schema(self):
        from .availability_output_schema import HISTORY_OUTPUT

        return HISTORY_OUTPUT

    @classmethod
    def check_evidence_inputs(cls, inputs, capture_ids):
        policy = cls.fictional_policy
        if isinstance(inputs, Mapping) and inputs.get('evidence_policy') == cls.owner_local_policy:
            authorization = inputs.get('authorization_ref')
            if type(authorization) is not str or len(authorization) != 20 or not authorization.endswith('Z'):
                raise ValueError('AVAILABILITY_PARAMETERS_INVALID')
            utc_text = authorization[:-1] + '+00:00'
            try:
                instant = datetime.fromisoformat(utc_text)
            except ValueError:
                raise ValueError('AVAILABILITY_PARAMETERS_INVALID') from None
            if instant.isoformat(timespec='seconds') != utc_text:
                raise ValueError('AVAILABILITY_PARAMETERS_INVALID')
            # The timestamp references an owner decision held outside the engine.
            inputs = {key: value for key, value in inputs.items() if key != 'authorization_ref'}
            policy = cls.owner_local_policy
        _check_captured_inputs(inputs, capture_ids, policy, range(4, 17, 2))

    def snapshot_metadata(self, inputs):
        metadata = super().snapshot_metadata(inputs)
        if inputs['evidence_policy'] == self.owner_local_policy:
            metadata['data_quality'] = 'owner-local-unreviewed'
        return metadata

    def reconcile(self, inputs, evidence):
        from .sportsdataio_history_assembler import assemble_game_history
        from .sportsdataio_injury_reader import CaptureDescriptor, read_weekly_capture
        from .sportsdataio_option_c_report import report_game_history
        from .sportsdataio_schedule_adapter import (ScheduleDescriptor, partition_batch_games,
                                                    read_schedule_capture)

        entries, citations = _bind_acquisition_record(evidence, inputs['acquisition_capture_id'],
                                                      expected_payloads=len(evidence) - 1, pair_identical=True)
        schedule, dependencies = _history_roles(entries)
        schedule_entry, schedule_body = schedule
        snapshot = read_schedule_capture(schedule_body, ScheduleDescriptor(
            *_descriptor_fields(schedule_entry), schedule_entry.get('requested_season')))
        partitions = []
        for weekly_ref, timeframe_ref in dependencies:
            weekly, weekly_body = entries[weekly_ref]
            timeframe, timeframe_body = entries[timeframe_ref]
            batch = read_weekly_capture(weekly_body, CaptureDescriptor(*_descriptor_fields(weekly), timeframe_ref),
                                        timeframe_body, CaptureDescriptor(*_descriptor_fields(timeframe)))
            partitions.append((snapshot, partition_batch_games(batch, snapshot, cutoff=inputs['cutoff'],
                                                               evaluation_at=inputs['evaluation_at'])))
        assembled = assemble_game_history(partitions, inputs['game_id'],
                                          evidence_policy={'availability_by_capture': True})
        report = report_game_history(assembled)
        players = report['players']
        report['players'] = [{'identity': identity, **players[identity]} for identity in sorted(players)]
        stage_a = player_availability_domain.normalize_case(assembled[0])
        if set(stage_a) - _STAGE_A_KEYS:
            raise ValueError('AVAILABILITY_RESULT_INVALID')
        return {'availability_history_result': _history_json({
            'option_c_report': report, 'stage_a': stage_a, 'capture_citations': citations,
        })}


def _history_roles(entries):
    schedules, timeframes, dependencies = [], set(), []
    for ref, (entry, _) in entries.items():
        endpoint, dependency = entry['endpoint'], entry['depends_on_capture_id']
        if endpoint == 'injuries-week' and dependency:
            dependencies.append((ref, dependency))
        elif endpoint == 'timeframes-current' and dependency is None:
            timeframes.add(ref)
        elif endpoint == 'schedules-basic' and dependency is None:
            schedules.append(entries[ref])
        else:
            raise ValueError('AVAILABILITY_HISTORY_BUNDLE_INVALID')
    linked = {dependency for _, dependency in dependencies}
    if len(schedules) != 1 or not 1 <= len(dependencies) <= 7 or linked != timeframes or len(linked) != len(dependencies):
        raise ValueError('AVAILABILITY_HISTORY_BUNDLE_INVALID')
    return schedules[0], dependencies


def _history_json(value):
    if isinstance(value, Mapping):
        return {key: _history_json(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return sorted((_history_json(item) for item in value), key=canonical_json)
    if isinstance(value, (tuple, list)):
        return [_history_json(item) for item in value]
    return value


class CapturedAvailabilityHistoryWorker(CapturedAvailabilityWorker):
    identity = 'player-availability-history-worker'


class TestAvailabilityHistoryWorker(TestAvailabilityWorker):
    identity = 'test-availability-history-worker'
