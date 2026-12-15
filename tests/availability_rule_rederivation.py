"""Independent test-side attribution over an original case and unlabeled output."""

from collections import defaultdict
from datetime import datetime


FLAG_ORIGIN = {
    'INVALID_CUTOFF': 'R-01', 'HASH_MISMATCH': 'R-02', 'EXTRACTION_FAILURE': 'R-02',
    'UNSUPPORTED_STRUCTURE': 'R-02', 'ELIGIBILITY_UNESTABLISHED': 'R-03',
    'POST_CUTOFF_EXCLUDED': 'R-03', 'OUT_OF_SCOPE': 'R-04',
    'AMBIGUOUS_IDENTITY': 'R-05', 'UNSUPPORTED_IDENTITY_MATCH': 'R-05',
    'UNSUPPORTED_VALUE': 'R-06', 'UNRESOLVED_CHRONOLOGY': 'R-10', 'UNRESOLVED_CONFLICT': 'R-10',
    'ABSENT_FROM_LATER_REPORT': 'R-11', 'POTENTIAL_STALENESS': 'R-12', 'NO_QUALIFYING_EVIDENCE': 'R-13',
}


def instant(text):
    return datetime.fromisoformat(text.replace('Z', '+00:00'))


def partition(row):
    return (row['player_id_namespace'], row['player_id'], row['team'], row['field_type'],
            row['observed_for_date'], row.get('description_component'))


def admitted(snapshot, limit):
    first, proven = snapshot.get('first_available_at'), snapshot.get('supported_available_at')
    if first and instant(first) > limit:
        return False
    if proven and instant(proven) <= limit:
        return True
    return snapshot.get('availability_by_capture') is True and instant(snapshot['captured_at']) <= limit


def derive_rule_ids(case, result):
    snapshots = {item['snapshot_id']: item for item in case['snapshots']}
    observations = {row['observation_id']: row for row in case['observations']}
    groups = defaultdict(list)
    unresolved = set(result['unresolved_observations'])
    values = result['values']
    for value in values:
        ref = value['observation_id']
        if ref not in unresolved:
            groups[partition(observations[ref])].append(value)
    policy = case.get('evidence_policy', {})
    limit = instant(case['cutoff'])
    governing = []
    for key, group in groups.items():
        source_latest = {}
        for value in group:
            source = observations[value['observation_id']]['source_id']
            received = instant(snapshots[value['snapshot_id']]['captured_at'])
            source_latest[source] = max(received, source_latest.get(source, received))
        current = {value['observation_id']: value for value in group
                   if instant(snapshots[value['snapshot_id']]['captured_at']) ==
                   source_latest[observations[value['observation_id']]['source_id']]}
        update = policy.get('confirmed_update')
        replaced = bool(update and update['earlier'] != update['later']
                        and update['earlier'] in current and update['later'] in current)
        if replaced:
            del current[update['earlier']]
        supplier = {ref for ref, v in current.items()
                    if v.get('authority') == 'SUPPLIER_ASSIGNED'}
        matched = {ref for ref in supplier if any(v['normalized_value'] is not None
                   and v['snapshot_id'] == current[ref]['snapshot_id'] for v in current.values())}
        remaining = set(current) - matched
        chosen = current[min(remaining)]
        states = {(current[ref]['literal_value'], current[ref]['missing_state']) for ref in remaining}
        if remaining <= supplier:
            governing.append('R-14')
            continue
        if len(states) > 1:
            governing.append('R-10')
            continue
        chosen_row = observations[chosen['observation_id']]
        chosen_time = instant(snapshots[chosen['snapshot_id']]['captured_at'])
        disappeared = False
        if policy.get('comparable_complete_reports'):
            for snap in snapshots.values():
                if (snap['source_id'] != chosen_row['source_id'] or snap.get('complete') is not True
                        or instant(snap['captured_at']) <= chosen_time or not admitted(snap, limit)):
                    continue
                comparable = [partition(observations[v['observation_id']]) for v in values
                              if v['snapshot_id'] == snap['snapshot_id']
                              and partition(observations[v['observation_id']])[3:] == key[3:]]
                if (comparable and key not in comparable and not any(v['snapshot_id'] == snap['snapshot_id']
                        and v['observation_id'] in unresolved
                        and partition(observations[v['observation_id']])[3:] == key[3:] for v in values)):
                    disappeared = True
                    break
        if disappeared:
            governing.append('R-11')
        elif matched:
            governing.append('R-14')
        elif replaced:
            governing.append('R-09')
        elif chosen['missing_state'] is not None:
            governing.append('R-07')
        elif chosen['field'] in ('designation', 'practice') and chosen['normalized_value'] is None:
            governing.append('R-06')
        else:
            governing.append('R-08')
    return {'governing': governing, 'flags': [FLAG_ORIGIN[item['code']] for item in result['flags']],
            'excluded_evidence': [FLAG_ORIGIN[item['reason']] for item in result['excluded_evidence']]}


def strip_rule_ids(value):
    if isinstance(value, dict):
        return {key: strip_rule_ids(item) for key, item in value.items() if key != 'rule_id'}
    if isinstance(value, list):
        return [strip_rule_ids(item) for item in value]
    return value
