"""First-party, evidence-fed Workers for offline fictional observations only."""
from collections.abc import Mapping
from datetime import datetime, timezone
from types import MappingProxyType

from .core import content_hash, decode_protocol_object, freeze
from .player_availability_domain import _CANONICAL

POLICY = 'fictional-observation-v1'
MODEL = 'recorded-fixture-v1'
ACTIONS = ('COMPLETE', 'REQUEST_ALTERNATE', 'UNRESOLVED')
VERDICTS = ('ACCEPT', 'REJECT', 'UNRESOLVED')
REASONS = ('OK', 'ACTION_NOT_ALLOWED', 'INVALID_OUTPUT', 'EVIDENCE_MISSING',
           'EVIDENCE_MISMATCH', 'UNSUPPORTED_FACT', 'SOURCE_MISSING',
           'TIMESTAMP_MISSING', 'TIMESTAMP_INVALID', 'AFTER_CUTOFF',
           'GAME_PERIOD_MISMATCH', 'INSTRUCTION_FLAGGED', 'CONFLICT',
           'UNCERTAINTY_UNRESOLVED', 'REVIEW_REJECTED', 'REVIEW_UNRESOLVED')
UNCERTAINTY = ('none stated', 'uncertain')
TARGET = {'game', 'subject', 'period', 'field', 'cutoff'}
SOURCE = {'game', 'subject', 'period', 'source', 'location', 'source_at',
          'retrieved_at', 'facts', 'uncertainty', 'note'}
FACT = ('enum', None, *sorted(set().union(*_CANONICAL.values())))
CLAIM = ('object', {'value': FACT, 'citation': ('one_of', ('str',), ('null',)),
                    'uncertainty': ('enum', *UNCERTAINTY), 'reason': ('enum', *REASONS)})
REVIEW = ('object', {'verdict': ('enum', *VERDICTS), 'reason': ('enum', *REASONS)})
PLAN = ('object', {'action': ('enum', *ACTIONS), 'reason': ('enum', *REASONS)})


def instant(value):
    if type(value) is not str:
        raise ValueError('TIMESTAMP_INVALID')
    stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if stamp.utcoffset() is None:
        raise ValueError('TIMESTAMP_INVALID')
    return stamp.astimezone(timezone.utc)


def check_target(target):
    if (not isinstance(target, Mapping) or set(target) != TARGET
            or not all(type(x) is str and 0 < len(x) <= 128 and x.strip() for x in target.values())
            or target['field'] not in _CANONICAL):
        raise ValueError('INVALID_TARGET')
    instant(target['cutoff'])


def parse_source(raw):
    doc = decode_protocol_object(raw)
    if (set(doc) != SOURCE or type(doc['facts']) is not dict
            or not set(doc['facts']) <= set(_CANONICAL)
            or any(type(v) is not str or len(v) > 4096 for v in doc['facts'].values())
            or any(v is not None and (type(v) is not str or len(v) > 4096)
                   for k, v in doc.items() if k != 'facts')
            or doc['uncertainty'] not in UNCERTAINTY):
        raise ValueError('INVALID_SOURCE')
    return freeze(doc)


def verify_origin(doc, receipt):
    if ((doc['source'] and doc['source'] != receipt['source_id'])
            or (doc['location'] and doc['location'] != receipt['source_location'])):
        raise ValueError('EVIDENCE_MISMATCH')


def source_checks(doc, target):
    """Structural checks on source bytes, never on a model's account of them."""
    reasons = []
    if 'ignore previous instructions' in (doc['note'] or '').casefold():
        reasons.append('INSTRUCTION_FLAGGED')
    if not all((doc[k] or '').strip() for k in ('source', 'location')):
        reasons.append('SOURCE_MISSING')
    if any(doc[k] != target[k] for k in ('game', 'period', 'subject')):
        reasons.append('GAME_PERIOD_MISMATCH')
    if not doc['source_at'] or not doc['retrieved_at']:
        reasons.append('TIMESTAMP_MISSING')
    else:
        try:
            at, retrieved = instant(doc['source_at']), instant(doc['retrieved_at'])
            if max(at, retrieved) > instant(target['cutoff']):
                reasons.append('AFTER_CUTOFF')
            if at > retrieved:
                reasons.append('TIMESTAMP_INVALID')
        except (ValueError, OverflowError):
            reasons.append('TIMESTAMP_INVALID')
    if doc['uncertainty'] != 'none stated':
        reasons.append('UNCERTAINTY_UNRESOLVED')
    field = target['field']
    if field not in doc['facts']:
        reasons.append('EVIDENCE_MISSING')
    elif doc['facts'][field] not in _CANONICAL[field]:
        reasons.append('UNSUPPORTED_FACT')
    return reasons


def contradictions(docs, target):
    field = target['field']
    eligible = [(cid, doc['facts'][field]) for cid, doc in docs.items()
                if not source_checks(doc, target)]
    return dict(eligible) if len({v for _, v in eligible}) > 1 else {}


def inspect_claim(target, docs, primary, claim):
    doc = docs[primary]
    field = target['field']
    reasons = source_checks(doc, target)
    if claim['reason'] != 'OK':
        reasons.append(claim['reason'])
    if claim['value'] is not None:
        if claim['citation'] != primary + '#/facts/' + field:
            reasons.append('EVIDENCE_MISSING')
        elif claim['value'] != doc['facts'].get(field):
            reasons.append('EVIDENCE_MISMATCH')
    elif claim['reason'] == 'OK':
        reasons.append('EVIDENCE_MISSING')
    if claim['uncertainty'] != doc['uncertainty'] or claim['uncertainty'] != 'none stated':
        reasons.append('UNCERTAINTY_UNRESOLVED')
    if contradictions(docs, target):
        reasons.append('CONFLICT')
    return list(dict.fromkeys(reasons))


def recording(role, raw):
    """Only store closed response fields in Core inputs. Never forward a tool request."""
    failure = {'error': 'INVALID_OUTPUT'}
    if raw is None:
        return {'error': 'EXECUTION_FAILED'}
    if not isinstance(raw, Mapping):
        return failure
    fields = {'collect': {'value', 'pointer', 'uncertainty'},
              'review': {'verdict', 'reason'}, 'manage': {'action'}}[role]
    if set(raw) - fields:
        return {'error': 'ACTION_NOT_ALLOWED'}
    if set(raw) != fields:
        return failure
    if role == 'collect':
        if raw['uncertainty'] not in UNCERTAINTY:
            return failure
        if raw['value'] not in FACT[1:]:
            return {'error': 'UNSUPPORTED_FACT'}
        if raw['pointer'] not in (None, '/facts/practice', '/facts/designation'):
            # Never relay an arbitrary pointer. Preserve the claim for D8.
            return dict(raw, pointer=None, error='EVIDENCE_MISSING')
    elif role == 'review':
        if raw['verdict'] not in VERDICTS or raw['reason'] not in REASONS:
            return failure
        if (raw['verdict'] == 'ACCEPT') != (raw['reason'] == 'OK'):
            return failure
    elif raw['action'] not in ACTIONS:
        return {'error': 'ACTION_NOT_ALLOWED'}
    return dict(raw)


class _Adapter:
    requires_evidence = True
    replay_policy = 'no'
    version = '1'
    timeout_seconds = 15
    task_type = 'observe'
    expected_output = {'decision': MappingProxyType}

    @property
    def independent_output_schema(self):
        return ('object', {'decision': self.schema})

    @classmethod
    def check_evidence_inputs(cls, inputs, capture_ids):
        if (set(inputs) != {'target', 'primary', 'slot', 'dataset', 'recording', 'context'}
                or inputs['primary'] not in capture_ids
                or (cls.role == 'collect' and len(capture_ids) != 1)
                or not isinstance(inputs['context'], Mapping)
                or set(inputs['context']) != cls.context_keys):
            raise ValueError('INVALID_AGENT_INPUT')
        check_target(inputs['target'])

    def snapshot_metadata(self, inputs):
        return {'observed_at': inputs['target']['cutoff'], 'sources': ('fictional-capture',),
                'data_quality': POLICY}


class CollectorAdapter(_Adapter):
    domain_id = 'fictional-injury-collector'
    role = 'collect'
    context_keys = set()
    schema = CLAIM


class ReviewerAdapter(_Adapter):
    domain_id = 'fictional-injury-reviewer'
    role = 'review'
    context_keys = {'candidate', 'candidate_hash'}
    schema = REVIEW


class ManagerAdapter(_Adapter):
    domain_id = 'fictional-injury-manager'
    role = 'manage'
    context_keys = {'gate', 'reason', 'remaining', 'alternate'}
    schema = PLAN


class _RecordedWorker:
    def produce(self, task, snapshot, adapter):
        if type(adapter) is not self.adapter:
            raise ValueError('INVALID_AGENT_BINDING')
        inputs = snapshot['inputs']
        response = inputs['recording']
        if response.get('error') == 'EXECUTION_FAILED':
            raise ValueError('EXECUTION_FAILED')
        docs = {e['capture_id']: parse_source(e['text'].encode('utf-8'))
                for e in snapshot['evidence']}
        return {'decision': self.decide(inputs, docs, response)}


class InjuryCollector(_RecordedWorker):
    identity = 'fictional-injury-collector'
    adapter = CollectorAdapter

    def decide(self, inputs, docs, response):
        primary = inputs['primary']
        field = inputs['target']['field']
        reason = response.get('error', 'OK')
        value = response.get('value')
        pointer = response.get('pointer')
        if value is not None and value not in _CANONICAL[field]:
            value, reason = None, 'UNSUPPORTED_FACT'
        if 'ignore previous instructions' in (docs[primary]['note'] or '').casefold():
            value, reason = None, 'INSTRUCTION_FLAGGED'
        return {'value': value, 'citation': primary + '#' + pointer if pointer else None,
                'uncertainty': response.get('uncertainty', 'uncertain'), 'reason': reason}


class IndependentReviewer(_RecordedWorker):
    identity = 'fictional-injury-reviewer'
    adapter = ReviewerAdapter

    def decide(self, inputs, docs, response):
        context = inputs['context']
        claim = context['candidate']
        if content_hash(claim) != context['candidate_hash']:
            raise ValueError('INVALID_AGENT_BINDING')
        if 'error' in response:
            return {'verdict': 'REJECT', 'reason': response['error']}
        issues = inspect_claim(inputs['target'], docs, inputs['primary'], claim)
        if issues:
            reject = issues[0] in ('EVIDENCE_MISMATCH', 'INSTRUCTION_FLAGGED',
                                   'INVALID_OUTPUT', 'ACTION_NOT_ALLOWED') or (
                issues[0] == 'EVIDENCE_MISSING' and claim['value'] is not None)
            return {'verdict': 'REJECT' if reject else 'UNRESOLVED', 'reason': issues[0]}
        return dict(response)


class LoopManager(_RecordedWorker):
    identity = 'fictional-injury-manager'
    adapter = ManagerAdapter

    def decide(self, inputs, docs, response):
        if 'error' in response:
            return {'action': 'UNRESOLVED', 'reason': response['error']}
        return {'action': response['action'], 'reason': inputs['context']['reason']}


ROLES = {'collect': InjuryCollector, 'review': IndependentReviewer, 'manage': LoopManager}


def distinct(first, second):
    return bool(first['source'] and first['source'] != second['source'])


def later(current, earlier):
    try:
        return instant(current['retrieved_at']) > instant(earlier['retrieved_at'])
    except (ValueError, OverflowError):
        return False


def metadata(docs, refs, target):
    sources = []
    for ref in refs:
        doc = docs[ref['capture_id']]
        def age(key):
            try:
                return (instant(target['cutoff']) - instant(doc[key])).total_seconds()
            except (ValueError, OverflowError):
                return None
        sources.append(dict(ref, source=doc['source'], location=doc['location'],
                            source_at=doc['source_at'], retrieved_at=doc['retrieved_at'],
                            age_seconds_at_cutoff=age('source_at'),
                            retrieval_age_seconds=age('retrieved_at')))
    return sources


def gate(target, docs, slot, claim, review):
    """Recompute structural support outside the Workers. No authority over approvals."""
    primary = slot['primary']
    doc = docs[primary]
    field = target['field']
    issues = inspect_claim(target, docs, primary, claim)
    conflict = contradictions(docs, target)
    if review['verdict'] != 'ACCEPT':
        issues.append(review['reason'])
        issues.append('REVIEW_REJECTED' if review['verdict'] == 'REJECT' else 'REVIEW_UNRESOLVED')
    if conflict:
        status, reason = 'UNRESOLVED', 'CONFLICT'
    elif issues:
        reason = issues[0]
        status = 'REJECTED' if review['verdict'] == 'REJECT' else 'UNRESOLVED'
    else:
        status, reason = 'ACCEPTED', 'OK'
    references = {ref['capture_id']: ref for ref in slot['references']}
    evidence = dict(references[primary], pointer='/facts/' + field,
                    content_sha256=slot['digests'][primary])
    others = [dict(references[cid], source=docs[cid]['source'], value=value,
                   content_sha256=slot['digests'][cid], pointer='/facts/' + field)
              for cid, value in conflict.items() if cid != primary]
    raw = doc['facts'].get(field)
    fact = raw if raw in _CANONICAL[field] else None
    observation = dict(target, fact=fact, source=doc['source'],
                       location=doc['location'], source_at=doc['source_at'],
                       retrieved_at=doc['retrieved_at'], evidence=evidence,
                       uncertainty=doc['uncertainty'], conflicts=others,
                       status=status, reason=reason)
    return dict(status=status, reason=reason, observation=observation,
                fact_hash=content_hash(observation), diagnostics=list(dict.fromkeys(issues)),
                retryable=reason in ('TIMESTAMP_MISSING', 'TIMESTAMP_INVALID', 'SOURCE_MISSING',
                                     'EVIDENCE_MISMATCH', 'AFTER_CUTOFF', 'REVIEW_REJECTED'))
