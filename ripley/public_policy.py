"""Public-copy v1 policy. No transport, clock inference or owner decisions."""
import csv
import io

from . import agent_workers as agents
from .agent_loop import link, resolve
from .core import content_hash

POLICY = 'public-injury-v1'
COLUMNS = {'practice': 'practice_status', 'designation': 'report_status'}
VALUES = {
    'practice': {'Full Participation in Practice': 'FP',
                 'Limited Participation in Practice': 'LP',
                 'Did Not Participate In Practice': 'DNP'},
    'designation': {word: word for word in ('Questionable', 'Doubtful', 'Out')},
}


class _Public:
    version = POLICY

    @classmethod
    def check_evidence_inputs(cls, inputs, capture_ids):
        super().check_evidence_inputs(inputs, capture_ids)
        if (len(capture_ids) != 1 or set(inputs['slot']) !=
                {'run', 'item', 'offset', 'digest', 'retrieved_at'}):
            raise ValueError('INVALID_AGENT_INPUT')

    def snapshot_metadata(self, inputs):
        return {'observed_at': inputs['slot']['retrieved_at'],
                'sources': ('public-injury',), 'data_quality': POLICY}


class Collector(_Public, agents.CollectorAdapter):
    domain_id = 'public-injury-collector'


class Reviewer(_Public, agents.ReviewerAdapter):
    domain_id = 'public-injury-reviewer'


class Manager(_Public, agents.ManagerAdapter):
    domain_id = 'public-injury-manager'


ADAPTERS = {a.role: a for a in (Collector, Reviewer, Manager)}


def bound(ledger, adapter, worker, inputs, references):
    """Only a coordinator-created binding can bypass creation of a pending approval."""
    if type(adapter) not in ADAPTERS.values():
        return False
    role = adapter.role
    run = resolve(ledger, inputs['slot']['run'], 'public_run')
    package = resolve(ledger, run.data['package'], 'public_package')
    item = resolve(ledger, inputs['slot']['item'], 'public_item')
    if (type(worker) is not agents.ROLES[role] or worker.identity != type(worker).identity or
            type(adapter) is not ADAPTERS[role] or run.data['policy'] != POLICY or
            item.data['run'] != link(run) or item.data['target'] != inputs['target'] or
            item.data['offset'] != inputs['slot']['offset'] or
            inputs['dataset'] != package.data['dataset'] or
            references != (package.data['refs'][run.data['latest']],) or
            inputs['slot']['digest'] != run.data['latest'] or
            inputs['slot']['retrieved_at'] != run.data['retrieved_at'] or
            any(r.kind == 'public_report' and r.data['run'] == link(run)
                for r in ledger.records.values())):
        raise ValueError('INVALID_AGENT_BINDING')
    return True


def subject(identifier):
    return content_hash(['public-subject', identifier])


def literal(text, field, offset, opaque):
    rows = csv.DictReader(io.StringIO(text, newline=''), strict=True)
    row = next((r for i, r in enumerate(rows) if i == offset), None)
    if not row or not row['gsis_id'].strip() or subject(row['gsis_id']) != opaque:
        raise ValueError('EVIDENCE_MISMATCH')
    return row[COLUMNS[field]]


def produce(worker, adapter, snapshot):
    """Only the selected verified slice enters the existing evidence envelope."""
    if type(adapter) not in ADAPTERS.values() or type(worker) is not agents.ROLES[adapter.role]:
        raise ValueError('INVALID_AGENT_BINDING')
    inputs = snapshot['inputs']
    target, slot = inputs['target'], inputs['slot']
    source, = snapshot['evidence']
    if source['capture_id'] != inputs['primary'] or source['content_sha256'] != slot['digest']:
        raise ValueError('EVIDENCE_MISMATCH')
    field = target['field']
    raw = literal(source['text'], field, slot['offset'], target['subject'])
    code = VALUES[field].get(raw)
    # The fixed policy handles missing source time. Do not feed an invented time
    # into the fictional inspector, even as an intermediate value.
    response = inputs['recording']
    if adapter.role == 'collect' and response.get('value') is not None:
        # Keep even a wrong-field proposal for the deterministic mismatch check.
        pointer = response.get('pointer')
        return dict(value=response['value'], reason=response.get('error', 'OK'),
                    citation=inputs['primary'] + '#' + pointer if pointer else None,
                    uncertainty=response.get('uncertainty', 'uncertain'))
    if adapter.role == 'review':
        claim = inputs['context']['candidate']
        if content_hash(claim) != inputs['context']['candidate_hash']:
            raise ValueError('INVALID_AGENT_BINDING')
        if 'error' in response:
            return {'verdict': 'REJECT', 'reason': response['error']}
        if code is None:
            return {'verdict': 'UNRESOLVED', 'reason': 'UNSUPPORTED_FACT'}
        if claim['value'] is not None and (claim['value'] != code or
                claim['citation'] != inputs['primary'] + '#/facts/' + field):
            return {'verdict': 'REJECT', 'reason': 'EVIDENCE_MISMATCH'}
        return dict(response)
    return worker.decide(inputs, {}, response)


def gate(target, raw, primary, claim, review):
    field = target['field']
    expected = VALUES[field].get(raw)
    if expected is None:
        return 'UNRESOLVED', 'UNSUPPORTED_FACT'
    if claim['value'] is not None and (claim['value'] != expected or
            claim['citation'] != primary + '#/facts/' + field):
        return 'REJECTED', 'EVIDENCE_MISMATCH'
    if claim['reason'] != 'OK':
        return 'REJECTED', claim['reason']
    if claim['value'] is None:
        return 'UNRESOLVED', 'EVIDENCE_MISSING'
    if claim['uncertainty'] != 'none stated':
        return 'UNRESOLVED', 'UNCERTAINTY_UNRESOLVED'
    if review['verdict'] != 'ACCEPT':
        return ('REJECTED' if review['verdict'] == 'REJECT' else 'UNRESOLVED',
                review['reason'])
    return 'ACCEPTED', 'OK'


def final(status, reason, recommendation):
    if reason in ('UNSUPPORTED_FACT', 'EVIDENCE_MISMATCH'):
        return status, reason
    if reason in ('TIMESTAMP_MISSING', 'TIMESTAMP_INVALID', 'SOURCE_MISSING',
                  'AFTER_CUTOFF', 'REVIEW_REJECTED', 'GAME_PERIOD_MISMATCH'):
        return 'UNRESOLVED', 'ALTERNATE_UNAVAILABLE'
    if recommendation['reason'] in ('INVALID_OUTPUT', 'ACTION_NOT_ALLOWED'):
        return 'REJECTED', recommendation['reason']
    if status == 'ACCEPTED' and recommendation['action'] != 'COMPLETE':
        return 'UNRESOLVED', 'ACTION_NOT_ALLOWED'
    return status, reason


def _release_fields(ledger, stage, decision):
    """Reconstruct the release from the exact task, finding, gate and disposition."""
    event = resolve(ledger, link(stage), 'public_stage')
    result = resolve(ledger, link(decision), 'public_disposition')
    gate_record = resolve(ledger, result.data['gate'], 'public_gate')
    role = event.data['role']
    evidence = resolve(ledger, event.data['evidence'], 'evidence')
    task = ledger.records[evidence.data['task_id']]
    snap = ledger.records[task.data['input_snapshot_id']]
    slot = snap.data['inputs']['slot']
    finding = ledger.records[evidence.data['result_id']]
    run = resolve(ledger, slot['run'], 'public_run')
    if (run.data['policy'] != POLICY or gate_record.data['policy'] != POLICY or
            gate_record.data['run'] != link(run) or
            finding.kind != 'result' or finding.data['worker'] != agents.ROLES[role].identity or
            finding.content_hash != evidence.data['hashes'][finding.id] or
            finding.data['output']['decision'] != event.data['finding'] or
            task.kind != 'task' or task.data['domain_version'] != POLICY or
            task.data['domain_id'] != ADAPTERS[role].domain_id or
            task.data['allowed_workers'] != (agents.ROLES[role].identity,) or
            evidence.data['snapshot_id'] != snap.id or
            event.data['run'] != slot['run'] or result.data['run'] != slot['run'] or
            gate_record.data['item'] != slot['item'] or result.data['item'] != slot['item'] or
            event.data['item'] != slot['item'] or link(stage) not in result.data['stages']):
        raise ValueError('INVALID_STAGE_RELEASE')
    return dict(policy=POLICY, task_id=task.id, run=slot['run'],
        stage=link(stage), role=role, evidence=link(evidence), gate=link(gate_record),
        disposition=link(decision), status='policy_released')


def release(ledger, stage, decision):
    data = _release_fields(ledger, stage, decision)
    if ledger.task_state(data['task_id']) != 'validated':
        raise ValueError('INVALID_STAGE_RELEASE')
    return ledger.add('stage_release', data)


def stage_state(ledger, task):
    releases = [r for r in ledger.records.values() if r.kind == 'stage_release'
                and r.data.get('task_id') == task.id]
    if not releases:
        return 'validated'
    record, = releases
    data = resolve(ledger, link(record), 'stage_release').data
    fields = _release_fields(ledger, resolve(ledger, data['stage'], 'public_stage'),
                             resolve(ledger, data['disposition'], 'public_disposition'))
    if data != fields:
        raise ValueError('INVALID_STAGE_RELEASE')
    return 'policy_released'
