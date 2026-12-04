"""Bounded fictional-only inline hosting proof; not a production Worker.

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
