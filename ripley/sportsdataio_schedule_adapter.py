"""Fictional ScheduleBasic proof; pure offline association, not source truth."""
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import re
from types import MappingProxyType as Frozen

ENDPOINT = 'schedules-basic'
VERSION = '1'
_SEASONS = {'REG': 1, 'PRE': 2, 'POST': 3}  # existing fictional convention
_WITHHELD = {'STATUS_ABSENT', 'STATUS_NULL', 'STATUS_EMPTY', 'STATUS_WHITESPACE_ONLY'}
_NONBLOCKING = {'UPDATED_ABSENT', 'UPDATED_NULL', 'UPDATED_PRESENT', 'UNEXPECTED_NOTES_PRESENT'}
_OBSERVATION_FIELDS = frozenset(('observation_id', 'provider_record_id', 'player_id',
    'player_id_namespace', 'source_team', 'field_type', 'literal_value', 'raw_presence',
    'observed_for_date', 'provider_updated_at', 'missing_state', 'evidence_locator',
    'snapshot_ref', 'derivation_reference'))


class ScheduleError(ValueError):
    """Fixed diagnostic only."""


@dataclass(frozen=True, slots=True, repr=False)
class ScheduleDescriptor:
    capture_ref: str
    endpoint: str
    expected_bytes: int
    expected_sha256: str
    request_started_at_utc: str
    response_received_at_utc: str
    requested_season: str


@dataclass(frozen=True, slots=True, repr=False)
class ScheduleSnapshot:
    descriptor: ScheduleDescriptor
    records: tuple
    bye_records: tuple = ()

    @property
    def game_count(self):
        return len(self.records)

    @property
    def bye_count(self):
        return len(self.bye_records)


@dataclass(frozen=True, slots=True, repr=False)
class AssociationResult:
    association_state: str
    assembly_eligible: bool
    game_context: Mapping | None
    diagnostics: tuple
    provenance: Mapping | None


def _fail(code):
    raise ScheduleError(code) from None


def _text(value):
    return type(value) is str and bool(value) and not value.isspace()


def _instant(value, *, kickoff=False):
    # Explicit grammar; no silent precision truncation or Eastern fallback.
    suffix = r'(?:Z|[+-][0-9]{2}:[0-9]{2})' + ('?' if kickoff else '')
    if type(value) is not str or not re.fullmatch(
            r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?' + suffix, value):
        raise ValueError()
    # datetime.fromisoformat accepts oversized offset minutes; refuse them.
    offset = re.search(r'([+-])([0-9]{2}):([0-9]{2})$', value)
    if offset and (int(offset[2]) > 23 or int(offset[3]) > 59):
        raise ValueError()
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if kickoff:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        elif dt.utcoffset().total_seconds() != 0 or value.endswith('-00:00'):
            raise ValueError()
    return dt.astimezone(timezone.utc)


def _pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            _fail('DUPLICATE_JSON_MEMBER')
        out[key] = value
    return out


def _nonfinite(_):
    raise ValueError()


def _float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError()
    return result


def read_schedule_capture(body_bytes, descriptor):
    """Authenticate exact selected bytes; freeze only the recognized evidence."""
    d = descriptor
    if (type(d) is not ScheduleDescriptor or d.endpoint != ENDPOINT or not _text(d.capture_ref)
            or type(body_bytes) is not bytes or type(d.expected_bytes) is not int
            or len(body_bytes) != d.expected_bytes or type(d.expected_sha256) is not str
            or hashlib.sha256(body_bytes).hexdigest() != d.expected_sha256):
        _fail('SCHEDULE_AUTHENTICATION_FAILED')
    try:
        if _instant(d.response_received_at_utc) < _instant(d.request_started_at_utc):
            raise ValueError()
        if type(d.requested_season) is not str:
            raise ValueError()
        match = re.fullmatch(r'([0-9]{4})(REG|PRE|POST)', d.requested_season)
        if not match:
            raise ValueError()
    except (ValueError, OverflowError):
        _fail('SCHEDULE_DESCRIPTOR_INVALID')
    try:
        rows = json.loads(body_bytes.decode('utf-8'), object_pairs_hook=_pairs,
                          parse_constant=_nonfinite, parse_float=_float)
    except ScheduleError:
        raise
    except (ValueError, RecursionError, OverflowError):
        _fail('SCHEDULE_STRUCTURE_INVALID')
    if type(rows) is not list:
        _fail('SCHEDULE_STRUCTURE_INVALID')
    records, ids = [], set()
    byes, bye_ids = [], set()
    ints = ('GameID', 'Season', 'SeasonType', 'Week', 'HomeTeamID', 'AwayTeamID')
    strings = ('HomeTeam', 'AwayTeam')
    optional = {'Status': str, 'RescheduledGameID': int, 'RescheduledFromGameID': int, 'LastUpdated': str}
    for ordinal, row in enumerate(rows, 1):
        # An explicit null GameID is not a game. Missing GameID still fails
        # the original game rule. All four null fields must actually exist.
        if type(row) is dict and 'GameID' in row and row['GameID'] is None:
            null_fields = ('AwayTeamID', 'Canceled', 'Status', 'DateTimeUTC')
            bye_ints = ('Season', 'SeasonType', 'Week', 'HomeTeamID')
            if (any(k not in row or row[k] is not None for k in null_fields)
                    or any(type(row.get(k)) is not int for k in bye_ints)
                    or any(not _text(row.get(k)) for k in strings)
                    or type(row.get('Deleted')) is not bool):
                _fail('SCHEDULE_STRUCTURE_INVALID')
            if (row['Season'], row['SeasonType']) != (int(match[1]), _SEASONS[match[2]]):
                _fail('GAME_SCOPE_MISMATCH')
            identity = (row['HomeTeamID'], row['Week'])
            if identity in bye_ids:
                _fail('DUPLICATE_BYE_ROW')
            bye_ids.add(identity)
            # AwayTeam is retained only as source text, never as identity.
            bye = {k: row[k] for k in ('GameID', *null_fields, *bye_ints, *strings, 'Deleted')}
            bye['row_ordinal'] = ordinal
            byes.append(Frozen(bye))
            continue
        if (type(row) is not dict or any(type(row.get(k)) is not int for k in ints)
                or any(not _text(row.get(k)) for k in strings)
                or any(type(row.get(k)) is not bool for k in ('Canceled', 'Deleted'))
                or row['HomeTeamID'] == row['AwayTeamID'] or row['HomeTeam'] == row['AwayTeam']):
            _fail('SCHEDULE_STRUCTURE_INVALID')
        if row['GameID'] in ids:
            _fail('DUPLICATE_GAME_ID')
        ids.add(row['GameID'])
        if (row['Season'], row['SeasonType']) != (int(match[1]), _SEASONS[match[2]]):
            _fail('GAME_SCOPE_MISMATCH')
        if any(row.get(k) is not None and type(row[k]) is not typ for k, typ in optional.items()):
            _fail('SCHEDULE_STRUCTURE_INVALID')
        # A malformed kickoff does not destroy established game identity.
        raw = row.get('DateTimeUTC')
        kickoff_state, instant = 'KICKOFF_MISSING', None
        if raw is not None:
            try:
                instant = _instant(raw, kickoff=True).isoformat()
                kickoff_state = 'VALID'
            except (ValueError, OverflowError):
                kickoff_state = 'KICKOFF_INVALID'
        record = {k: row[k] for k in (*ints, *strings, 'Canceled', 'Deleted')}
        record.update({k: row[k] for k in optional if k in row})
        # Only actual source strings are preserved; wrong-type objects are not retained.
        record.update(kickoff_literal=raw if type(raw) is str else None,
                      kickoff_state=kickoff_state, kickoff=instant, row_ordinal=ordinal)
        records.append(Frozen(record))
    return ScheduleSnapshot(d, tuple(records), tuple(byes))


def _result(state, code=None, *, context=None, provenance=None, diagnostics=()):
    return AssociationResult(state, context is not None,
                             Frozen(context) if context is not None else None,
                             (code,) if code else tuple(diagnostics), provenance)


def _weekly_rows(batch):
    """Structural consumption of trusted reader output, not supplier authentication."""
    if (batch.scope_state != 'VERIFIED' or batch.complete is not False
            or batch.source_id != 'SPORTSDATAIO/Injury.Status' or batch.endpoint != 'injuries-week'
            or batch.reader_version != '1' or batch.schema_version != '1'
            or not _text(batch.capture_ref) or type(batch.private_records) is not tuple
            or type(batch.observations) is not tuple or type(batch.diagnostics) is not tuple
            or type(batch.scope) is not Frozen):
        _fail('BATCH_INVALID')
    scope = batch.scope
    if (type(scope['season']) is not int or type(scope['week']) is not int
            or type(scope['competition']) is not str or scope['competition'] not in _SEASONS
            or type(scope['season_type']) is not int or scope['season_type'] != _SEASONS[scope['competition']]):
        _fail('GAME_SCOPE_MISMATCH')
    lookup, withheld, ordinals = {}, set(), set()
    for record in batch.private_records:
        identity, fields, ordinal = record['identity_scope'], record['optional_fields'], record['row_ordinal']
        iid, pid = identity['InjuryID'], identity['PlayerID']
        if (type(iid) is not int or type(pid) is not int or iid in lookup
                or type(ordinal) is not int or ordinal < 1 or ordinal in ordinals
                or any(type(identity[k]) is not int or identity[k] != scope[s] for k, s in
                       (('Season','season'), ('Week','week'), ('SeasonType','season_type')))):
            _fail('BATCH_LINK_INVALID')
        ordinals.add(ordinal)
        team, tid, status = (fields[k] for k in ('Team', 'TeamID', 'Status'))
        if not tid.type_valid or (tid.raw_value is not None and type(tid.raw_value) is not int):
            _fail('TEAM_ID_INVALID')
        if tid.raw_presence != 'NONEMPTY' or tid.raw_value is None:
            _fail('TEAM_ID_MISSING')
        if team.raw_presence != 'NONEMPTY' or not team.type_valid or not _text(team.raw_value):
            _fail('TEAM_KEY_MISSING')
        if any(not f.type_valid for f in fields.values()):
            _fail('BATCH_BLOCKING_DIAGNOSTIC')
        if status.raw_presence != 'NONEMPTY':
            if 'STATUS_' + status.raw_presence not in _WITHHELD:
                _fail('BATCH_LINK_INVALID')
            withheld.add((ordinal, 'STATUS_' + status.raw_presence))
        lookup[iid] = (pid, ordinal, team.raw_value, tid.raw_value, status)
    if ordinals != set(range(1, len(lookup) + 1)):
        _fail('BATCH_LINK_INVALID')
    seen_diagnostics = set()
    for diagnostic in batch.diagnostics:
        if type(diagnostic) is str and diagnostic in _NONBLOCKING:
            continue
        if (isinstance(diagnostic, Mapping) and set(diagnostic) == {'code','row_ordinal'}
                and type(diagnostic['row_ordinal']) is int and type(diagnostic['code']) is str
                and (diagnostic['row_ordinal'], diagnostic['code']) in withheld):
            seen_diagnostics.add((diagnostic['row_ordinal'], diagnostic['code']))
        else:
            _fail('BATCH_BLOCKING_DIAGNOSTIC')
    if seen_diagnostics != withheld:
        _fail('BATCH_LINK_INVALID')
    seen = set()
    for obs in batch.observations:
        iid = obs['provider_record_id']
        if (type(obs) is not Frozen or set(obs) != _OBSERVATION_FIELDS
                or type(iid) is not int or iid not in lookup or iid in seen):
            _fail('BATCH_LINK_INVALID')
        pid, ordinal, team, _, status = lookup[iid]
        locator = f'row:{ordinal}/field:Status'
        if (type(obs['player_id']) is not int or obs['player_id'] != pid or obs['source_team'] != team
                or obs['evidence_locator'] != locator or obs['snapshot_ref'] != batch.capture_ref
                or obs['observation_id'] != f'{batch.capture_ref}/{locator}'
                or obs['player_id_namespace'] != 'SPORTSDATAIO/PlayerID' or obs['field_type'] != 'designation'
                or status.raw_presence != 'NONEMPTY' or not _text(status.raw_value)
                or obs['literal_value'] != status.raw_value or obs['raw_presence'] != 'NONEMPTY'
                or any(obs[k] is not None for k in ('observed_for_date', 'provider_updated_at', 'missing_state'))
                or obs['derivation_reference'] != f'reader:{batch.reader_version}/{locator}'):
            _fail('BATCH_LINK_INVALID')
        seen.add(iid)
    if seen != {iid for iid, r in lookup.items() if r[-1].raw_presence == 'NONEMPTY'}:
        _fail('BATCH_LINK_INVALID')
    return scope, lookup


def resolve_batch_game(batch, schedule_snapshot, *, cutoff, evaluation_at):
    """Never filter or replace the weekly batch; return context only if eligible."""
    if type(schedule_snapshot) is not ScheduleSnapshot:
        return _result('INVALID', 'SCHEDULE_STRUCTURE_INVALID')
    try:
        scope, lookup = _weekly_rows(batch)
    except ScheduleError as exc:
        return _result('INVALID', str(exc))
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return _result('INVALID', 'BATCH_LINK_INVALID')
    if not lookup:
        return _result('NONE', 'GAME_NOT_FOUND')
    d = schedule_snapshot.descriptor
    if d.requested_season != f"{scope['season']:04d}{scope['competition']}":
        return _result('INVALID', 'GAME_SCOPE_MISMATCH')
    scoped = [g for g in schedule_snapshot.records if g['Week'] == scope['week']]
    scoped_byes = {b['HomeTeamID']: b for b in schedule_snapshot.bye_records
                   if b['Week'] == scope['week']}
    # Contradictory participant identity in the selected scope is not a name join.
    keys_by_id, ids_by_key = {}, {}
    for game in scoped:
        for side in ('Home', 'Away'):
            tid, key = game[side + 'TeamID'], game[side + 'Team']
            if (keys_by_id.setdefault(tid, key) != key or ids_by_key.setdefault(key, tid) != tid):
                return _result('INVALID', 'TEAM_ID_KEY_MISMATCH')
    selected, links, associated = set(), [], set()
    outcomes = set()
    for iid, (_, ordinal, team, tid, _) in sorted(lookup.items()):
        candidates = [g for g in scoped if tid in (g['HomeTeamID'], g['AwayTeamID'])]
        bye = scoped_byes.get(tid)
        if bye is not None:
            if (team != bye['HomeTeam'] or any(
                    team != (g['HomeTeam'] if tid == g['HomeTeamID'] else g['AwayTeam'])
                    for g in candidates)):
                outcomes.add('INVALID')
            elif candidates:
                # No owner-approved precedence for contradictory game/bye evidence.
                outcomes.add('GAME_BYE_CONFLICT')
            else:
                outcomes.add('BYE')
            continue
        if not candidates:
            outcomes.add('NONE')
            continue
        if any(team != (g['HomeTeam'] if tid == g['HomeTeamID'] else g['AwayTeam']) for g in candidates):
            outcomes.add('INVALID')
            continue
        if len(candidates) > 1:
            outcomes.add('AMBIGUOUS')
            continue
        g = candidates[0]
        selected.add(g['GameID'])
        associated.add(team)
        links.append((iid, ordinal, tid))
    if 'INVALID' in outcomes:
        return _result('INVALID', 'TEAM_ID_KEY_MISMATCH')
    if 'GAME_BYE_CONFLICT' in outcomes:
        return _result('INVALID', 'TEAM_GAME_BYE_CONFLICT')
    if len(selected) > 1:
        return _result('INVALID', 'BATCH_SPANS_MULTIPLE_GAMES')
    if 'AMBIGUOUS' in outcomes:
        return _result('AMBIGUOUS', 'GAME_ASSOCIATION_AMBIGUOUS')
    if 'BYE' in outcomes:
        return _result('NONE', diagnostics=('TEAM_ON_BYE', 'GAME_NOT_FOUND')
                       if 'NONE' in outcomes else ('TEAM_ON_BYE',))
    if 'NONE' in outcomes:
        return _result('NONE', 'GAME_NOT_FOUND')
    g = next(g for g in scoped if g['GameID'] in selected)
    return _game_result(batch, scope, d, g, associated, links, bool(batch.observations),
                        cutoff, evaluation_at)


def _game_result(batch, scope, d, g, associated, links, has_observations, cutoff, evaluation_at):
    provenance = Frozen(dict(schedule_snapshot_ref=d.capture_ref, schedule_sha256=d.expected_sha256,
        weekly_snapshot_ref=batch.capture_ref, game_id=g['GameID'], team_ids=(g['HomeTeamID'], g['AwayTeamID']),
        schedule_record_locator=g['row_ordinal'], weekly_record_linkage=tuple(links),
        association_method='EXACT_PROVIDER_TEAM_ID', adapter_version=VERSION,
        association_rule_version=VERSION, kickoff_source_field='DateTimeUTC'))
    reasons = []
    if not has_observations:
        reasons.append('NO_DESIGNATION_OBSERVATIONS')
    if g['Canceled']:
        reasons.append('GAME_CANCELED')
    if g['Deleted']:
        reasons.append('GAME_DELETED')
    if g['kickoff_state'] != 'VALID':
        reasons.append(g['kickoff_state'])
    try:
        limit, evaluated = _instant(cutoff), _instant(evaluation_at)
        if _instant(d.response_received_at_utc) > limit:
            reasons.append('SCHEDULE_AFTER_CUTOFF')
        if _instant(d.response_received_at_utc) > evaluated:
            reasons.append('SCHEDULE_AFTER_EVALUATION')
        if g['kickoff'] is not None and evaluated >= _instant(g['kickoff']):
            reasons.append('SCHEDULED_KICKOFF_ELAPSED')
    except (ValueError, OverflowError):
        reasons.append('ASSEMBLY_TIME_INVALID')
    if reasons:
        return _result('UNIQUE', provenance=provenance, diagnostics=reasons)
    context = dict(game_id=f"SPORTSDATAIO/GameID:{g['GameID']}", clubs=(g['HomeTeam'], g['AwayTeam']),
        scheduled_kickoff=g['kickoff'], season=scope['season'], week=scope['week'],
        competition=scope['competition'], associated_source_teams=tuple(sorted(associated)))
    return _result('UNIQUE', context=context, provenance=provenance)


def compare_schedule_game(earlier_snapshot, later_snapshot, *, game_id):
    """Compare explicit observations, never select a replacement or supersede."""
    if (type(earlier_snapshot) is not ScheduleSnapshot or type(later_snapshot) is not ScheduleSnapshot
            or type(game_id) is not int):
        _fail('SCHEDULE_STRUCTURE_INVALID')
    e, l = earlier_snapshot, later_snapshot
    try:
        if (_instant(e.descriptor.response_received_at_utc) > _instant(l.descriptor.response_received_at_utc)
                or (e.descriptor.capture_ref == l.descriptor.capture_ref and e.descriptor != l.descriptor)):
            raise ValueError()
    except (ValueError, OverflowError, AttributeError):
        _fail('SCHEDULE_COMPARISON_INVALID')
    first, second = (next((g for g in s.records if g['GameID'] == game_id), None) for s in (e,l))
    if first is None or second is None:
        code = 'GAME_NOT_FOUND'
    elif first['kickoff_state'] != 'VALID' or second['kickoff_state'] != 'VALID':
        code = 'KICKOFF_UNVERIFIABLE'
    elif first['kickoff'] != second['kickoff']:
        code = 'KICKOFF_CHANGED'
    else:
        code = 'KICKOFF_UNCHANGED'
    return Frozen(dict(code=code, earlier_ref=e.descriptor.capture_ref, later_ref=l.descriptor.capture_ref,
                       earlier=first, later=second))


PARTITION_RULE_VERSION = '1'


@dataclass(frozen=True, slots=True, repr=False)
class PartitionResult:
    games: Mapping
    on_bye: tuple
    no_game: tuple
    ambiguous: tuple
    provenance: Mapping
    withheld_status_counts: Mapping
    cutoff: str
    evaluation_at: str
    _batch: object
    _schedule_received_at: str


@dataclass(frozen=True, slots=True, repr=False)
class UnassociatedRow:
    injury_id: int
    row_ordinal: int
    team_id: int
    reason: str


def _reconcile_partition(lookup, links):
    expected = {(iid, row[1], row[3]) for iid, row in lookup.items()}
    if len(links) != len(expected) or set(links) != expected:
        _fail('PARTITION_RECONCILIATION_FAILED')


def partition_batch_games(batch, schedule_snapshot, *, cutoff, evaluation_at):
    """Partition links into the original weekly batch; raise a fixed refusal on invalidity."""
    if type(schedule_snapshot) is not ScheduleSnapshot:
        _fail('SCHEDULE_STRUCTURE_INVALID')
    try:
        scope, lookup = _weekly_rows(batch)
    except ScheduleError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        _fail('BATCH_LINK_INVALID')

    d = schedule_snapshot.descriptor
    if d.requested_season != f"{scope['season']:04d}{scope['competition']}":
        _fail('GAME_SCOPE_MISMATCH')
    keys_by_id, ids_by_key, candidates = {}, {}, {}
    game_records, bye_records = {}, {}
    for game in schedule_snapshot.records:
        if game['Week'] != scope['week']:
            continue
        gid = game['GameID']
        game_records[gid] = game
        for side in ('Home', 'Away'):
            tid, key = game[side + 'TeamID'], game[side + 'Team']
            if keys_by_id.setdefault(tid, key) != key or ids_by_key.setdefault(key, tid) != tid:
                _fail('TEAM_ID_KEY_MISMATCH')
            candidates.setdefault(tid, []).append(gid)
    for bye in schedule_snapshot.bye_records:
        if bye['Week'] != scope['week']:
            continue
        tid, key = bye['HomeTeamID'], bye['HomeTeam']
        if tid in bye_records:
            _fail('DUPLICATE_BYE_ROW')
        if keys_by_id.setdefault(tid, key) != key or ids_by_key.setdefault(key, tid) != tid:
            _fail('TEAM_ID_KEY_MISMATCH')
        if tid in candidates:
            _fail('TEAM_GAME_BYE_CONFLICT')
        bye_records[tid] = bye

    grouped, associated, withheld = {}, {}, {}
    on_bye, no_game, ambiguous = [], [], []
    for iid, (_, ordinal, team, tid, status) in sorted(lookup.items()):
        if tid in keys_by_id and keys_by_id[tid] != team:
            _fail('TEAM_ID_KEY_MISMATCH')
        link = (iid, ordinal, tid)
        games = candidates.get(tid, ())
        if tid in bye_records:
            on_bye.append(UnassociatedRow(*link, 'TEAM_ON_BYE'))
        elif not games:
            no_game.append(UnassociatedRow(*link, 'GAME_NOT_FOUND'))
        elif len(games) > 1:
            ambiguous.append(UnassociatedRow(*link, 'GAME_ASSOCIATION_AMBIGUOUS'))
        else:
            gid = games[0]
            grouped.setdefault(gid, []).append(link)
            associated.setdefault(gid, set()).add(team)
            withheld[gid] = withheld.get(gid, 0) + (status.raw_presence != 'NONEMPTY')

    all_links = [link for group in grouped.values() for link in group]
    all_links.extend((row.injury_id, row.row_ordinal, row.team_id)
                     for row in (*on_bye, *no_game, *ambiguous))
    _reconcile_partition(lookup, all_links)
    results = {
        gid: _game_result(batch, scope, d, game_records[gid], associated[gid], grouped[gid],
                          len(grouped[gid]) > withheld[gid], cutoff, evaluation_at)
        for gid in sorted(grouped)
    }
    provenance = Frozen(dict(weekly_snapshot_ref=batch.capture_ref,
        schedule_snapshot_ref=d.capture_ref, schedule_sha256=d.expected_sha256,
        association_rule_version=PARTITION_RULE_VERSION, association_method='EXACT_PROVIDER_TEAM_ID'))
    return PartitionResult(Frozen(results), tuple(on_bye), tuple(no_game), tuple(ambiguous),
                           provenance, Frozen(withheld), cutoff, evaluation_at, batch, d.response_received_at_utc)
