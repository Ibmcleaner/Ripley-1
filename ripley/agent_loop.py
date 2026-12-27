"""Single-writer coordinator. Recorded by default. No provider transport here."""
from dataclasses import dataclass, field
from time import monotonic_ns

from .core import MAX_CAPTURE_REFERENCES, content_hash, freeze
from .datasets import create_source_dataset, verify_source_dataset
from .grounding import _capture_evidence


def link(record):
    return {'id': record.id, 'hash': record.content_hash}


def resolve(ledger, ref, kind):
    record = ledger.records.get(ref['id'])
    if (record is None or record.kind != kind or record.content_hash != ref['hash']
            or content_hash(dict(kind=record.kind, data=record.data,
                                 supersedes=record.supersedes)) != record.content_hash):
        raise ValueError('EVIDENCE_MISMATCH')
    return record


def documents(engine, protocol, refs):
    docs = {}
    for ref in refs:
        item, raw = _capture_evidence(engine.ledger, engine.capture_store, ref)
        if item['reason'] != 'verified':
            raise ValueError('EVIDENCE_MISSING')
        doc = protocol.parse_source(raw)
        protocol.verify_origin(doc, engine.ledger.records[ref['capture_id']].data)
        docs[ref['capture_id']] = doc
    return docs


@dataclass
class State:
    engine: object
    protocol: object
    target: object
    key: str
    packages: tuple
    cap_units: int
    stage_source: object = None
    used_units: int = 0
    index: int = 0
    slot: object = None
    docs: dict = field(default_factory=dict)
    stages: dict = field(default_factory=dict)
    gate: object = None
    terminal: object = None
    step: str = 'reserve'

    @property
    def ledger(self):
        return self.engine.ledger

    @property
    def package(self):
        return self.packages[self.index]


def _finish(s, status, reason):
    data = {'item': s.key, 'target': s.target, 'status': status, 'reason': reason,
            'slot': link(s.slot) if s.slot else None, 'policy': s.protocol.POLICY,
            'stages': {role: link(r) for role, r in s.stages.items()},
            'gate': link(s.gate) if s.gate else None}
    s.terminal = s.ledger.add('agent_disposition', data)
    return 'done'


def _reserve(s):
    prior = [r for r in s.ledger.records.values()
             if r.kind == 'agent_slot' and r.data['item'] == s.key]
    if len(prior) >= 2:
        return _finish(s, 'UNRESOLVED', 'ATTEMPT_BUDGET_EXHAUSTED')
    primary = s.package['primary']
    previous = prior[0] if prior else None
    if previous:
        if s.index == 0:
            # Only an explicit later revision may follow a completed acceptance.
            prior_acceptance = any(r.kind == 'agent_disposition'
                and r.data['slot'] == link(previous) and r.data['status'] == 'ACCEPTED'
                for r in s.ledger.records.values())
            if not prior_acceptance or primary == previous.data['primary']:
                return _finish(s, 'UNRESOLVED', 'ACTION_NOT_ALLOWED')
        elif primary == previous.data['primary']:
            return _finish(s, 'UNRESOLVED', 'ALTERNATE_UNAVAILABLE')
    ids = [primary, *s.package.get('also', ())]
    if previous:
        ids.extend(r['capture_id'] for r in previous.data['references'])
    if len(set(ids)) > MAX_CAPTURE_REFERENCES:
        return _finish(s, 'REJECTED', 'EVIDENCE_MISSING')
    refs = []
    for cid in dict.fromkeys(ids):
        r = s.ledger.records.get(cid)
        if not r or r.kind != 'capture':
            return _finish(s, 'REJECTED', 'EVIDENCE_MISSING')
        refs.append({'capture_id': cid, 'receipt_hash': r.content_hash})
    # Durable reservation precedes every invocation, even on failure or restart.
    s.slot = s.ledger.add('agent_slot', {'item': s.key, 'target': s.target,
        'ordinal': len(prior) + 1, 'primary': primary, 'references': refs,
        'digests': {cid: s.ledger.records[cid].data['sha256'] for cid in dict.fromkeys(ids)},
        'previous': link(previous) if previous else None})
    try:
        s.docs = documents(s.engine, s.protocol, refs)
        if previous:
            old = s.docs[previous.data['primary']]
            if s.index and not s.protocol.distinct(s.docs[primary], old):
                return _finish(s, 'UNRESOLVED', 'ALTERNATE_UNAVAILABLE')
            if not s.index and not s.protocol.later(s.docs[primary], old):
                return _finish(s, 'UNRESOLVED', 'ACTION_NOT_ALLOWED')
    except (TypeError, ValueError, RecursionError):
        return _finish(s, 'REJECTED', 'EVIDENCE_MISSING')
    return 'collect'


def _invoke(s, role, context):
    protocol = s.protocol
    worker = protocol.ROLES[role]()
    adapter = worker.adapter()
    refs = s.slot.data['references']
    if role == 'collect':
        refs = refs[:1]
    dataset = create_source_dataset(s.ledger, s.engine.capture_store, refs)
    common = {'item': s.key, 'slot': link(s.slot), 'dataset': link(dataset),
              'agent': worker.identity, 'version': adapter.version, 'role': role,
              'model': protocol.MODEL, 'instruction': worker.identity + '/v1',
              'policy': protocol.POLICY, 'sources': protocol.metadata(s.docs, refs, s.target)}
    start = monotonic_ns()
    run, output, reason = None, None, 'COST_CAP_REACHED'
    reserved = 0
    response = None
    accounting = dict(cost_reserved=0, accounting='synthetic')
    if s.stage_source is not None:
        response, metadata = s.stage_source.propose(role, s, context, refs)
        common.update(metadata)
        reason = common.get('refusal', 'EXECUTION_FAILED')
        accounting = {}
    elif s.used_units < s.cap_units:
        # Synthetic fixture units only. This does not implement paid accounting.
        s.used_units += 1
        reserved = 1
        response = protocol.recording(role, s.package['responses'].get(role))
    if response is not None:
        inputs = {'target': s.target, 'primary': s.slot.data['primary'],
                  'slot': link(s.slot), 'dataset': link(dataset),
                  'context': context, 'recording': response}
        run = s.engine.run(adapter, inputs, worker, (worker.identity,), correction_budget=0,
                           execution='subprocess', capture_references=refs)
        reason = 'EXECUTION_FAILED'
        if run['outcome'] == 'pending_owner_approval':
            output = run['result'].data['output']['decision']
            reason = output['reason']
    related = {k: link(run[k]) for k in ('task', 'snapshot', 'attempt', 'failure',
               'result', 'validation', 'review', 'evidence', 'approval') if run and run[k]}
    stage = s.ledger.add('agent_review' if role == 'review' else 'agent_decision',
        dict(common, core=related, finding=output, reason=reason,
             context_hash=content_hash(context), duration_ns=monotonic_ns() - start,
             reserved_units=reserved, remaining_units=s.cap_units - s.used_units,
             used_units=s.used_units, cap_units=s.cap_units,
             **accounting,
             outcome=run['outcome'] if run else 'refused'))
    s.stages[role] = stage
    return output


def _failure(s, role):
    return _finish(s, 'UNRESOLVED', s.stages[role].data['reason'])


def _collect(s):
    claim = _invoke(s, 'collect', {})
    if claim is None:
        return _failure(s, 'collect')
    if claim['reason'] in ('ACTION_NOT_ALLOWED', 'INVALID_OUTPUT'):
        return _finish(s, 'REJECTED', claim['reason'])
    return 'review'


def _review(s):
    candidate = s.stages['collect'].data['finding']
    review = _invoke(s, 'review', {'candidate': candidate, 'candidate_hash': content_hash(candidate)})
    if review is None:
        return _failure(s, 'review')
    if review['reason'] in ('ACTION_NOT_ALLOWED', 'INVALID_OUTPUT'):
        return _finish(s, 'REJECTED', review['reason'])
    return 'gate'


def _gate(s):
    claim = s.stages['collect'].data['finding']
    review = s.stages['review'].data['finding']
    result = s.protocol.gate(s.target, s.docs, s.slot.data, claim, review)
    s.gate = s.ledger.add('agent_gate', dict(result, item=s.key, slot=link(s.slot),
        collector=link(s.stages['collect']), reviewer=link(s.stages['review']),
        policy=s.protocol.POLICY))
    return 'manage'


def _manage(s):
    gate = s.gate.data
    remaining = 2 - s.slot.data['ordinal']
    available = s.index + 1 < len(s.packages)
    recommendation = _invoke(s, 'manage', {'gate': gate['status'], 'reason': gate['reason'],
                                           'remaining': remaining, 'alternate': available})
    if recommendation is None:
        return _failure(s, 'manage')
    action = recommendation['action']
    if recommendation['reason'] in ('ACTION_NOT_ALLOWED', 'INVALID_OUTPUT'):
        return _finish(s, 'REJECTED', recommendation['reason'])
    if action == 'COMPLETE':
        if gate['status'] != 'ACCEPTED':
            return _finish(s, 'UNRESOLVED', 'ACTION_NOT_ALLOWED')
        return _finish(s, 'ACCEPTED', 'OK')
    if action == 'REQUEST_ALTERNATE':
        if not remaining or gate['status'] == 'ACCEPTED' or not gate['retryable']:
            return _finish(s, 'UNRESOLVED', 'ACTION_NOT_ALLOWED')
        if not available:
            return _finish(s, 'UNRESOLVED', 'ALTERNATE_UNAVAILABLE')
        s.index += 1
        s.stages, s.gate, s.slot = {}, None, None
        return 'reserve'
    if gate['status'] == 'ACCEPTED':
        return _finish(s, 'UNRESOLVED', 'ACTION_NOT_ALLOWED')
    if not remaining and gate['retryable']:
        return _finish(s, 'UNRESOLVED', 'ATTEMPT_BUDGET_EXHAUSTED')
    return _finish(s, gate['status'], gate['reason'])


GRAPH = {'reserve': (_reserve, ('collect', 'done')),
         'collect': (_collect, ('review', 'done')),
         'review': (_review, ('gate', 'done')),
         'gate': (_gate, ('manage',)),
         'manage': (_manage, ('reserve', 'done'))}


def run_item(engine, protocol, target, packages, *, synthetic_units=6):
    """One request and at most one alternate. Callers supply no stage functions."""
    return _execute(engine, protocol, target, packages, synthetic_units, None)


def _execute(engine, protocol, target, packages, synthetic_units, stage_source):
    protocol.check_target(target)
    if (not isinstance(packages, (list, tuple)) or not 1 <= len(packages) <= 2
            or type(synthetic_units) is not int or synthetic_units < 0):
        raise ValueError('INVALID_LOOP_INPUT')
    target = freeze(dict(target, cutoff=protocol.instant(target['cutoff']).isoformat()))
    s = State(engine, protocol, target, content_hash(target), freeze(packages), synthetic_units, stage_source)
    while s.step != 'done':
        step, allowed = GRAPH[s.step]
        following = step(s)
        if following not in allowed:
            raise ValueError('ACTION_NOT_ALLOWED')
        s.step = following
    return s.terminal


def health(ledger, item):
    """Read-only projection from durable Core and loop records."""
    events = []
    for r in ledger.records.values():
        if not r.kind.startswith('agent_') or r.data.get('item') != item:
            continue
        data = r.data
        if r.kind in ('agent_decision', 'agent_review'):
            task = data['core'].get('task')
            events.append(dict(role=data['role'], reason=data['reason'], outcome=data['outcome'],
                task_state=ledger.task_state(task['id']) if task else None,
                review=data['finding']['verdict'] if data['role'] == 'review' and data['finding'] else None,
                sources=data['sources'], duration_ns=data['duration_ns'],
                reserved_units=data['reserved_units'], remaining_units=data['remaining_units'],
                used_units=data['used_units'], cap_units=data['cap_units'],
                cost_reserved=data['cost_reserved'], accounting=data['accounting']))
            if 'mode' in data:
                events[-1].update(mode=data['mode'], monthly_used=data.get('monthly_used'),
                                  monthly_cap=data.get('monthly_cap'), month=data.get('month'))
        elif r.kind == 'agent_slot':
            events.append(dict(attempt=data['ordinal'], retries=data['ordinal'] - 1,
                               remaining=2 - data['ordinal']))
        else:
            events.append(dict(status=data['status'], reason=data['reason'],
                               diagnostics=data.get('diagnostics', ())))
    return freeze(events)


def replay(engine, protocol, disposition_id):
    """Rebuild an accepted fact from pinned records and verified bytes without dispatch."""
    ledger = engine.ledger
    final = ledger.records[disposition_id]
    if final.kind != 'agent_disposition' or final.data['status'] != 'ACCEPTED':
        raise ValueError('ACCEPTED_DISPOSITION_REQUIRED')
    gate = resolve(ledger, final.data['gate'], 'agent_gate')
    slot = resolve(ledger, final.data['slot'], 'agent_slot')
    target = final.data['target']
    if (final.data['policy'] != protocol.POLICY or gate.data['slot'] != link(slot)
            or gate.data['policy'] != protocol.POLICY or gate.data['status'] != 'ACCEPTED'
            or gate.data['collector'] != final.data['stages']['collect']
            or gate.data['reviewer'] != final.data['stages']['review']
            or gate.data['item'] != slot.data['item'] or final.data['item'] != slot.data['item']
            or slot.data['target'] != target or slot.data['item'] != content_hash(target)):
        raise ValueError('EVIDENCE_MISMATCH')
    decisions = {}
    for role in ('collect', 'review', 'manage'):
        stage = resolve(ledger, final.data['stages'][role],
                        'agent_review' if role == 'review' else 'agent_decision')
        dataset = resolve(ledger, stage.data['dataset'], 'source_dataset')
        check = verify_source_dataset(ledger, engine.capture_store, dataset.id)
        refs = slot.data['references']
        if role == 'collect':
            refs = refs[:1]
        if check['outcome'] != 'verified' or tuple(sorted(refs, key=lambda x: x['capture_id'])) != dataset.data['members']:
            raise ValueError('EVIDENCE_MISMATCH')
        core = stage.data['core']
        records = {}
        for name, kind in [('task', 'task'), ('snapshot', 'snapshot'), ('attempt', 'execution_attempt'),
                           ('result', 'result'), ('validation', 'validation'), ('review', 'review'),
                           ('evidence', 'evidence'), ('approval', 'approval')]:
            records[name] = resolve(ledger, core[name], kind)
        snapshot, result = records['snapshot'], records['result']
        evidence = records['evidence']
        for key in ('task', 'snapshot', 'result', 'validation', 'review'):
            if (evidence.data[key + '_id'] != records[key].id
                    or evidence.data['hashes'][records[key].id] != records[key].content_hash):
                raise ValueError('EVIDENCE_MISMATCH')
        if (not records['validation'].data['passed']
                or records['review'].data['decision'] != 'acceptable'
                or records['approval'].data['evidence_id'] != evidence.id
                or records['approval'].data['evidence_hash'] != evidence.content_hash
                or records['task'].data['input_snapshot_id'] != snapshot.id
                or result.data['task_id'] != records['task'].id
                or result.data['attempt_id'] != records['attempt'].id
                or records['attempt'].data['task_id'] != records['task'].id):
            raise ValueError('EVIDENCE_MISMATCH')
        if (stage.data['slot'] != link(slot) or stage.data['role'] != role
                or stage.data['agent'] != protocol.ROLES[role].identity
                or stage.data['item'] != slot.data['item'] or stage.data['policy'] != protocol.POLICY
                or snapshot.data['inputs']['target'] != target
                or snapshot.data['inputs']['primary'] != slot.data['primary']
                or snapshot.data['inputs']['slot'] != link(slot)
                or content_hash(snapshot.data['inputs']['context']) != stage.data['context_hash']
                or tuple(sorted(snapshot.data['capture_references'], key=lambda x: x['capture_id']))
                   != dataset.data['members']
                or snapshot.data['inputs']['dataset'] != link(dataset)
                or result.data['output']['decision'] != stage.data['finding']
                or result.data['input_snapshot_id'] != snapshot.id
                or result.data['worker'] != stage.data['agent']):
            raise ValueError('EVIDENCE_MISMATCH')
        context = snapshot.data['inputs']['context']
        if role == 'review' and (context['candidate'] != decisions['collect']
                                 or context['candidate_hash'] != content_hash(decisions['collect'])):
            raise ValueError('EVIDENCE_MISMATCH')
        if role == 'manage' and (context['gate'] != gate.data['status']
                                 or context['reason'] != gate.data['reason']):
            raise ValueError('EVIDENCE_MISMATCH')
        decisions[role] = stage.data['finding']
    docs = documents(engine, protocol, slot.data['references'])
    rebuilt = protocol.gate(target, docs, slot.data, decisions['collect'], decisions['review'])
    if (rebuilt['status'] != 'ACCEPTED' or decisions['manage']['action'] != 'COMPLETE'
            or rebuilt['fact_hash'] != gate.data['fact_hash']
            or content_hash(rebuilt['observation']) != content_hash(gate.data['observation'])):
        raise ValueError('EVIDENCE_MISMATCH')
    return ledger.add('agent_replay', {'disposition': link(final), 'gate': link(gate),
        'observation': rebuilt['observation'], 'fact_hash': content_hash(rebuilt['observation']),
        'mode': 'deterministic', 'model_calls': 0})
