"""Fictional offline Option C projection over accepted game history."""
from collections import defaultdict

from .player_availability_domain import instant, normalize_case
from .sportsdataio_injury_reader import PLAYER_NAMESPACE


def _identity(value):
    return tuple(value[key] for key in ('player_id_namespace', 'player_id', 'team'))


def _evidence(value, snapshot):
    return {
        'observation_id': value['observation_id'],
        'capture_ref': value['snapshot_id'],
        'captured_at': snapshot['captured_at'],
        'source_id': snapshot['source_id'],
        'evidence_locator': value['evidence_locator'],
    }


def _last_designation(history):
    if not history:
        return None
    latest_time = instant(history[-1]['captured_at'])
    latest = [entry for entry in history if instant(entry['captured_at']) == latest_time]
    return latest[0] if len({entry['designation'] for entry in latest}) == 1 else None


def _current(state, designation=None, reason=None):
    return {
        'state': state,
        'designation': designation,
        'display': 'Current designation not established' if designation is None else None,
        'reason': reason,
    }


def report_game_history(assembled, *, subjects=()):
    """Project a successful (case, metadata) pair without I/O or modifying it.

    Optional full identities let a caller ask about in-game players with no
    evidence at all. Absence and withholding come from the latest capture's
    row membership, independently of Stage A's governing projection.
    """
    case, metadata = assembled
    latest = metadata['latest_admitted_capture_ref']
    latest_time = metadata['latest_admitted_received_at_utc']
    present = set(metadata['players_present_in_latest'])
    withheld = set(metadata['players_withheld_in_latest'])
    normalized = normalize_case(case)
    if (normalized['unresolved_observations']
            or len({identity[:2] for identity in present}) != len(present)):
        raise ValueError('OPTION_C_AMBIGUOUS_IDENTITY')
    history_ids = set(normalized['observation_history'])
    if not history_ids:
        raise ValueError('HISTORY_NO_ADMITTED_OBSERVATIONS')

    snapshots = {snapshot['snapshot_id']: snapshot for snapshot in case['snapshots']}
    values = [value for value in normalized['values']
              if value['field'] == 'designation' and value['observation_id'] in history_ids]
    if any(value['observed_for_date'] is not None for value in values):
        raise ValueError('OPTION_C_DATED_OBSERVATION_UNSUPPORTED')
    values.sort(key=lambda value: (instant(snapshots[value['snapshot_id']]['captured_at']),
                                   value['observation_id']))
    conflicts = defaultdict(list)
    identity_for = {value['observation_id']: _identity(value) for value in values}
    for conflict in normalized['conflicts']:
        if not conflict['resolved'] and conflict['observations'][0] in identity_for:
            conflicts[identity_for[conflict['observations'][0]]].append(tuple(conflict['observations']))

    history = defaultdict(list)
    supplier_observations = defaultdict(list)
    latest_accepted = defaultdict(list)
    latest_values = set()
    for value in values:
        player = _identity(value)
        evidence = _evidence(value, snapshots[value['snapshot_id']])
        is_latest = value['snapshot_id'] == latest
        if is_latest:
            latest_values.add(player)
        if value['normalized_value'] is not None:
            designation = dict(evidence, designation=value['normalized_value'])
            history[player].append(designation)
            if is_latest:
                latest_accepted[player].append(designation)
        elif value['literal_value'] == 'Probable':
            supplier_observations[player].append(dict(evidence, literal='Probable',
                                                       authority='SUPPLIER_ASSIGNED',
                                                       assignment_time=None))

    players = present.union(identity_for.values())
    for subject in subjects:
        if (not isinstance(subject, tuple) or len(subject) != 3
                or subject[0] != PLAYER_NAMESPACE or type(subject[1]) is not int
                or subject[2] not in case['game']['clubs']):
            raise ValueError('OPTION_C_SUBJECT_INVALID')
        players.add(subject)

    admitted_captures = tuple(item for item in metadata['captures']
                              if item['disposition'] != 'AFTER_CUTOFF')
    entries = {}
    for player in sorted(players):
        accepted = latest_accepted[player]
        observed = history[player]
        issue = None
        if accepted and player in withheld:
            current = None
            issue = 'MIXED_ROW_STATE_UNRESOLVED'
        elif conflicts[player]:
            current = _current('UNRESOLVED_CONFLICT')
        elif accepted:
            current = _current('ESTABLISHED', accepted[0])
        elif player in latest_values:
            current = _current('NOT_ESTABLISHED_UNACCEPTED')
        elif player in withheld:
            current = _current('NOT_ESTABLISHED_WITHHELD')
        elif player not in present and observed:
            current = _current('NOT_ESTABLISHED_ABSENT', reason='UNKNOWN')
        else:
            current = _current('NO_DESIGNATION_ON_RECORD')
        # A historical gap identifies a capture with no accepted observation
        # for this player. Only the latest capture provides per-player row state.
        observed_captures = {entry['capture_ref'] for entry in observed}
        gaps = ()
        if observed:
            first = instant(observed[0]['captured_at'])
            gaps = tuple(item['capture_ref'] for item in admitted_captures
                         if instant(item['received_at_utc']) > first
                         and item['capture_ref'] not in observed_captures)
        entries[player] = {
            'current': current,
            'issue': issue,
            'last_observed': _last_designation(observed),
            'designation_history': tuple(observed),
            'designation_gap_capture_refs': gaps,
            'supplier_observations': tuple(supplier_observations[player]),
            'conflicts': tuple(conflicts[player]),
        }
    return {'game_id': case['game']['game_id'], 'cutoff': case['cutoff'],
            'latest_capture_ref': latest, 'latest_received_at_utc': latest_time,
            'players': entries}
