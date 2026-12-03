"""Test-only translation of frozen fictional inputs, without answer access."""
import copy
import hashlib
import json


def load_cases(fixture):
    """Yield (harness label, neutral input), independently for each subcase."""
    assumptions = fixture['test_supplied_assumptions']
    policy = {key: assumptions[key] for key in (
        'comparable_complete_reports', 'same_report_state',
        'next_expected_report_at', 'expectation_basis') if key in assumptions}
    if assumptions.get('relative_publication_order') == 'UNKNOWN' or assumptions.get('relative_order') == 'UNKNOWN':
        policy['relative_chronology_unknown'] = True
    if 'confirmed_same_field_update' in assumptions:
        update = assumptions['confirmed_same_field_update']
        policy['confirmed_update'] = {k: update[k] for k in ('earlier', 'later')}
    source_rule = assumptions.get('source_rule')
    if source_rule == 'literal None listed explicitly denotes no listed designation; empty string visibly blank':
        policy['unlisted_literals'] = {'designation': ['None listed']}
    elif source_rule not in (None, 'Empty string in the designation cell is visibly blank; null alone does not establish BLANK or UNLISTED.'):
        raise ValueError('unrecognized source semantic evidence')
    base = dict(game=copy.deepcopy(fixture['game']), cutoff=fixture['cutoff'],
                snapshots=copy.deepcopy(fixture['snapshots']),
                observations=copy.deepcopy(fixture['input_observations']),
                evidence_policy=policy)
    if 'identity_test_payload_utf8' in fixture:
        digest = hashlib.sha256(fixture['identity_test_payload_utf8'].encode('utf-8')).hexdigest()
        for s in base['snapshots']:
            if s.get('declared_payload_sha256') != digest:
                s['failure'] = 'HASH_MISMATCH'
    if 'raw_controlled_payload' in fixture:
        payload = fixture['raw_controlled_payload']
        if not isinstance(payload, dict) or 'observations' not in payload:
            for s in base['snapshots']:
                s['failure'] = 'UNSUPPORTED_STRUCTURE'
        else:
            raise ValueError('unrecognized controlled payload representation')
    if 'independent_subcases' not in fixture:
        yield None, base
        return
    for sub in fixture['independent_subcases']:
        case = copy.deepcopy(base)
        case['snapshots'] = [s for s in case['snapshots'] if s['snapshot_id'] == sub['snapshot']]
        if len(case['snapshots']) != 1:
            raise ValueError('subcase snapshot missing')
        case['observations'] = [o for o in case['observations'] if o['observation_id'] in sub.get('observations', ())]
        if 'complete' in sub:
            case['snapshots'][0]['complete'] = sub['complete']
        if 'payload_representation' in sub:
            prefix = 'invalid JSON bytes: '
            payload = sub['payload_representation']
            if not payload.startswith(prefix):
                raise ValueError('unsupported payload representation')
            try:
                json.loads(payload[len(prefix):])
            except ValueError:
                case['snapshots'][0]['failure'] = 'EXTRACTION_FAILURE'
            else:
                raise ValueError('subcase payload is not invalid JSON')
        yield sub['id'], case
