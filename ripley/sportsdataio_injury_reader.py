"""Offline, fictional injuries-week proof. No file, network or runtime access.

The reader authenticates two explicitly selected byte strings against trusted
fictional descriptors. The assembler separately accepts caller-established game
association and availability evidence. Neither establishes real-source truth.
Private source records and observations are local in-memory values, not logs.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import math
import re
from types import MappingProxyType


SOURCE_ID = 'SPORTSDATAIO/Injury.Status'
ENDPOINT = 'injuries-week'
TIMEFRAME_ENDPOINT = 'timeframes-current'
PLAYER_NAMESPACE = 'SPORTSDATAIO/PlayerID'
READER_VERSION = '1'
SCHEMA_VERSION = '1'
# Bounded fictional request-scope rule, not a verified real-provider contract.
_SEASON = re.compile(r'([0-9]{4})(REG|PRE|POST)', re.ASCII)
_WEEK = re.compile(r'[0-9]{1,2}', re.ASCII)
_SEASON_TYPES = MappingProxyType({'REG': 1, 'PRE': 2, 'POST': 3})
_REQUIRED = ('InjuryID', 'PlayerID', 'SeasonType', 'Season', 'Week')
_OPTIONAL = MappingProxyType({
    'Team': str, 'Opponent': str, 'TeamID': int, 'OpponentID': int,
    'Status': str, 'Updated': str, 'DeclaredInactive': bool,
    'BodyPart': str, 'Position': str, 'InjuryNotes': str,
})
_OBSERVATION_FIELDS = frozenset((
    'observation_id', 'provider_record_id', 'player_id', 'player_id_namespace',
    'source_team', 'field_type', 'literal_value', 'raw_presence',
    'observed_for_date', 'provider_updated_at', 'missing_state', 'evidence_locator',
    'snapshot_ref', 'derivation_reference',
))
_WITHHELD_STATUS = frozenset(('STATUS_ABSENT', 'STATUS_NULL', 'STATUS_EMPTY',
                              'STATUS_WHITESPACE_ONLY'))
_NONBLOCKING = frozenset((
    'UPDATED_ABSENT', 'UPDATED_NULL', 'UPDATED_PRESENT', 'UNEXPECTED_NOTES_PRESENT',
))


class ReaderError(ValueError):
    """Fixed-code rejection; no observation batch returned."""


class _DuplicateMember(ValueError):
    pass


@dataclass(frozen=True, slots=True, repr=False)
class CaptureDescriptor:
    capture_ref: str
    endpoint: str
    expected_bytes: int
    expected_sha256: str
    request_started_at_utc: str
    response_received_at_utc: str
    bound_timeframe_ref: str | None = None


@dataclass(frozen=True, slots=True, repr=False)
class FieldValue:
    """Private optional-field state. Presence and type validity are separate."""
    raw_presence: str
    raw_value: object
    type_valid: bool


@dataclass(frozen=True, slots=True, repr=False)
class WeeklyObservationBatch:
    capture_ref: str
    source_id: str
    endpoint: str
    request_started_at_utc: str
    received_at_utc: str
    scope: Mapping
    scope_state: str
    complete: bool
    observations: tuple
    diagnostics: tuple
    timeframe_dependency_ref: str
    timeframe_dependency_age_seconds: int
    reader_version: str
    schema_version: str
    private_records: tuple


def _reject(code):
    raise ReaderError(code) from None


def _instant(value, code):
    if type(value) is not str:
        _reject(code)
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.utcoffset() is None:
            _reject(code)
    except (ValueError, OverflowError):
        _reject(code)
    return parsed


def _authenticate(body, descriptor, endpoint, prefix):
    if type(descriptor) is not CaptureDescriptor or descriptor.endpoint != endpoint:
        _reject(prefix + '_ENDPOINT_MISMATCH')
    if (type(body) is not bytes or type(descriptor.expected_bytes) is not int
            or descriptor.expected_bytes < 0 or len(body) != descriptor.expected_bytes):
        _reject(prefix + '_BYTE_COUNT_MISMATCH')
    if (type(descriptor.expected_sha256) is not str or
            hashlib.sha256(body).hexdigest() != descriptor.expected_sha256):
        _reject(prefix + '_HASH_MISMATCH')
    # datetime represents microseconds; refuse finer descriptor precision
    # rather than silently rounding an ordering violation to equality.
    for value in (descriptor.request_started_at_utc, descriptor.response_received_at_utc):
        if type(value) is str and re.search(r'[.,][0-9]{7,}', value):
            _reject(prefix + '_TIME_INVALID')
    start = _instant(descriptor.request_started_at_utc, prefix + '_TIME_INVALID')
    end = _instant(descriptor.response_received_at_utc, prefix + '_TIME_INVALID')
    if end < start:
        _reject(prefix + '_TIME_INVALID')
    return start, end


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateMember()
        result[key] = value
    return result


def _constant(_):
    raise ValueError()


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError()
    return number


def _parse(body, *, timeframe=False):
    try:
        text = body.decode('utf-8', errors='strict')
    except UnicodeError:
        _reject('TIMEFRAME_BODY_INVALID' if timeframe else 'BODY_NOT_UTF8')
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant,
                          parse_float=_finite_float)
    except _DuplicateMember:
        _reject('DUPLICATE_JSON_MEMBER')
    except (ValueError, RecursionError, OverflowError):
        _reject('TIMEFRAME_BODY_INVALID' if timeframe else 'JSON_MALFORMED')


def _scope(body):
    # Exactly one scope-bearing object; unrelated objects cannot supply fields.
    # Reject ambiguity, including two identical complete candidates or partial
    # scope candidates. This is deliberately not a real Timeframes selection rule.
    if type(body) is dict:
        selected = body
    elif type(body) is list and all(type(row) is dict for row in body):
        candidates = [row for row in body if 'ApiSeason' in row or 'ApiWeek' in row]
        if len(candidates) != 1:
            _reject('TIMEFRAME_SCOPE_INVALID')
        selected = candidates[0]
    else:
        _reject('TIMEFRAME_BODY_INVALID')
    season, week = selected.get('ApiSeason'), selected.get('ApiWeek')
    if type(season) is not str or type(week) is not str:
        _reject('TIMEFRAME_SCOPE_INVALID')
    match = _SEASON.fullmatch(season)
    if match is None or _WEEK.fullmatch(week) is None:
        _reject('TIMEFRAME_SCOPE_INVALID')
    return MappingProxyType({'season': int(match[1]), 'week': int(week),
                             'season_type': _SEASON_TYPES[match[2]],
                             'competition': match[2]})


def _immutable(value):
    if type(value) is dict:
        return MappingProxyType({k: _immutable(v) for k, v in value.items()})
    if type(value) is list:
        return tuple(_immutable(v) for v in value)
    return value


def _field(row, key, expected):
    if key not in row:
        return FieldValue('ABSENT', None, True)
    value = row[key]
    if value is None:
        return FieldValue('NULL', None, True)
    valid = type(value) is expected
    # Empty/whitespace strings remain distinguishable even when a field is
    # declared numeric or Boolean; type_valid separately records the defect.
    if type(value) is str and not value:
        presence = 'EMPTY'
    elif type(value) is str and value.isspace():
        presence = 'WHITESPACE_ONLY'
    else:
        presence = 'NONEMPTY' if valid else 'WRONG_TYPE'
    try:
        private_value = _immutable(value)
    except RecursionError:
        _reject('FIELD_WRONG_TYPE')
    return FieldValue(presence, private_value, valid)


def _opaque(value):
    return type(value) is str and bool(value) and not value.isspace()


def _observation(row, fields, descriptor, ordinal):
    locator = f'row:{ordinal}/field:Status'
    team = fields['Team']
    return MappingProxyType(dict(
        observation_id=f'{descriptor.capture_ref}/{locator}',
        provider_record_id=row['InjuryID'], player_id=row['PlayerID'],
        player_id_namespace=PLAYER_NAMESPACE,
        source_team=team.raw_value if team.type_valid and team.raw_presence == 'NONEMPTY' else None,
        field_type='designation', literal_value=fields['Status'].raw_value,
        raw_presence='NONEMPTY', observed_for_date=None, provider_updated_at=None,
        missing_state=None, evidence_locator=locator, snapshot_ref=descriptor.capture_ref,
        derivation_reference=f'reader:{READER_VERSION}/{locator}',
    ))


def read_weekly_capture(weekly_body_bytes, weekly_capture_descriptor,
                        timeframe_body_bytes, timeframe_capture_descriptor):
    """Authenticate, parse and project one selected fictional weekly capture.

    Required-field/identity/scope failures raise only a fixed ReaderError code.
    Wrong optional types preserve private fields and fixed diagnostics but return
    zero observations; such a batch cannot be assembled. Missing Status states
    withhold only that row's observation, without making a missing-state claim.
    """
    w, t = weekly_capture_descriptor, timeframe_capture_descriptor
    weekly_start, _ = _authenticate(weekly_body_bytes, w, ENDPOINT, 'CAPTURE')
    if w.bound_timeframe_ref is None or w.bound_timeframe_ref == '':
        _reject('TIMEFRAME_BINDING_MISSING')
    if (type(t) is not CaptureDescriptor or not _opaque(w.capture_ref)
            or not _opaque(t.capture_ref) or not _opaque(w.bound_timeframe_ref)
            or w.bound_timeframe_ref != t.capture_ref or w.capture_ref == t.capture_ref):
        _reject('TIMEFRAME_BINDING_MISMATCH')
    _, timeframe_received = _authenticate(timeframe_body_bytes, t, TIMEFRAME_ENDPOINT, 'TIMEFRAME')
    age = weekly_start - timeframe_received
    if age.days < 0:
        _reject('TIMEFRAME_AFTER_WEEKLY_REQUEST')
    dependency_age = age.days * 86400 + age.seconds
    scope = _scope(_parse(timeframe_body_bytes, timeframe=True))
    rows = _parse(weekly_body_bytes)
    if type(rows) is not list:
        _reject('BODY_NOT_ARRAY')
    seen = set()
    # Validate the entire structural population and request scope before any
    # projection. A malformed/mismatching row is never silently dropped.
    for row in rows:
        if type(row) is not dict:
            _reject('ROW_NOT_OBJECT')
        if any(key not in row for key in _REQUIRED):
            _reject('MISSING_REQUIRED_IDENTITY')
        if any(type(row[key]) is not int for key in _REQUIRED):
            _reject('FIELD_WRONG_TYPE')
        if row['InjuryID'] in seen:
            _reject('DUPLICATE_INJURY_ID')
        seen.add(row['InjuryID'])
        if (row['Season'], row['SeasonType'], row['Week']) != (
                scope['season'], scope['season_type'], scope['week']):
            _reject('SCOPE_MISMATCH')
    diagnostics, observations, records = [], [], []
    for ordinal, row in enumerate(rows, 1):
        fields = MappingProxyType({key: _field(row, key, expected)
                                   for key, expected in _OPTIONAL.items()})
        records.append(MappingProxyType({'row_ordinal': ordinal,
            'identity_scope': MappingProxyType({key: row[key] for key in _REQUIRED}),
            'optional_fields': fields}))
        for key, field in fields.items():
            if not field.type_valid and key not in ('Status', 'Updated'):
                diagnostics.append('FIELD_WRONG_TYPE')
        status = fields['Status']
        if not status.type_valid:
            diagnostics.append('STATUS_WRONG_TYPE')
        elif status.raw_presence != 'NONEMPTY':
            diagnostics.append(MappingProxyType({'code': 'STATUS_' + status.raw_presence,
                                                 'row_ordinal': ordinal}))
        else:
            observations.append(_observation(row, fields, w, ordinal))
        updated = fields['Updated']
        if not updated.type_valid:
            diagnostics.append('UPDATED_WRONG_TYPE')
        elif updated.raw_presence in ('ABSENT', 'NULL'):
            diagnostics.append('UPDATED_' + updated.raw_presence)
        else:
            diagnostics.append('UPDATED_PRESENT')
        if fields['InjuryNotes'].raw_presence != 'ABSENT':
            diagnostics.append('UNEXPECTED_NOTES_PRESENT')
    if any(type(code) is str and code not in _NONBLOCKING for code in diagnostics):
        observations = []
    return WeeklyObservationBatch(w.capture_ref, SOURCE_ID, ENDPOINT,
        w.request_started_at_utc, w.response_received_at_utc, scope, 'VERIFIED', False,
        tuple(observations), tuple(diagnostics), t.capture_ref, dependency_age, READER_VERSION,
        SCHEMA_VERSION, tuple(records))


def assemble_fictional_case(batch, *, game_context, cutoff, evidence_policy):
    """Return (neutral case, separate assembly metadata) for fictional association.

    game_context declares the game, scope, two clubs, and associated_source_teams
    (exact supported source-team strings, no aliasing). evidence_policy is exactly
    {'availability_by_capture': bool}, an explicit caller assertion. Receipt time
    is the capture time, not publication time. Domain cutoff evaluation stays in
    the unchanged rules. No filtering of unsupported observations; reject instead.
    """
    if (type(batch) is not WeeklyObservationBatch or batch.scope_state != 'VERIFIED'
            or batch.complete is not False or batch.source_id != SOURCE_ID
            or batch.endpoint != ENDPOINT or batch.reader_version != READER_VERSION
            or batch.schema_version != SCHEMA_VERSION):
        _reject('ASSEMBLY_SCOPE_UNVERIFIED')
    withheld = set()
    for diagnostic in batch.diagnostics:
        if type(diagnostic) is str and diagnostic in _NONBLOCKING:
            continue
        if (isinstance(diagnostic, Mapping) and set(diagnostic) == {'code', 'row_ordinal'}
                and type(diagnostic['code']) is str and diagnostic['code'] in _WITHHELD_STATUS
                and type(diagnostic['row_ordinal']) is int
                and 1 <= diagnostic['row_ordinal'] <= len(batch.private_records)):
            withheld.add(diagnostic['row_ordinal'])
        else:
            _reject('ASSEMBLY_BLOCKING_DIAGNOSTIC')
    required = {'game_id', 'clubs', 'scheduled_kickoff', 'season', 'week',
                'competition', 'associated_source_teams'}
    if not isinstance(game_context, Mapping) or set(game_context) != required:
        _reject('ASSEMBLY_GAME_UNSUPPORTED')
    clubs = game_context['clubs']
    associated = game_context['associated_source_teams']
    if (not _opaque(game_context['game_id']) or type(clubs) not in (list, tuple)
            or len(clubs) != 2 or any(not _opaque(v) for v in clubs)
            or len(set(clubs)) != 2 or type(associated) not in (list, tuple)
            or not associated or any(not _opaque(v) for v in associated)
            or len(set(associated)) != len(associated) or not set(associated) <= set(clubs)):
        _reject('ASSEMBLY_GAME_UNSUPPORTED')
    if (type(game_context['season']) is not int or type(game_context['week']) is not int
            or type(game_context['competition']) is not str
            or any(game_context[k] != batch.scope[k] for k in ('season', 'week', 'competition'))):
        _reject('ASSEMBLY_GAME_UNSUPPORTED')
    _instant(game_context['scheduled_kickoff'], 'ASSEMBLY_GAME_UNSUPPORTED')
    _instant(cutoff, 'ASSEMBLY_CUTOFF_INVALID')
    if (not isinstance(evidence_policy, Mapping)
            or set(evidence_policy) != {'availability_by_capture'}
            or type(evidence_policy['availability_by_capture']) is not bool):
        _reject('ASSEMBLY_EVIDENCE_POLICY_INVALID')
    observations = []
    for o in batch.observations:
        if (not isinstance(o, Mapping) or set(o) != _OBSERVATION_FIELDS
                or o['field_type'] != 'designation' or o['snapshot_ref'] != batch.capture_ref
                or o['player_id_namespace'] != PLAYER_NAMESPACE
                or type(o['provider_record_id']) is not int or type(o['player_id']) is not int
                or o['raw_presence'] != 'NONEMPTY' or not _opaque(o['literal_value'])
                or any(o[k] is not None for k in ('observed_for_date', 'provider_updated_at', 'missing_state'))):
            _reject('ASSEMBLY_BLOCKING_DIAGNOSTIC')
        if o['source_team'] not in associated:
            _reject('ASSEMBLY_GAME_UNSUPPORTED')
        # Only neutral representation changes; no source rule or translation.
        observations.append(dict(observation_id=o['observation_id'],
            source_id=batch.source_id, provider_record_id=o['provider_record_id'],
            player_id=o['player_id'], player_id_namespace=o['player_id_namespace'],
            team=o['source_team'], displayed_name=None, field_type=o['field_type'],
            literal_value=o['literal_value'], observed_for_date=None,
            provider_updated_at=None, missing_state=None, evidence_locator=o['evidence_locator'],
            snapshot_id=batch.capture_ref, derivation_reference=o['derivation_reference'],
            scope={k: batch.scope[k] for k in ('season', 'week', 'competition')}))
    game = {k: game_context[k] for k in ('game_id', 'scheduled_kickoff', 'season', 'week', 'competition')}
    game['clubs'] = list(clubs)
    case = dict(game=game, cutoff=cutoff, snapshots=[dict(snapshot_id=batch.capture_ref,
        source_id=batch.source_id, captured_at=batch.received_at_utc, complete=False,
        availability_by_capture=evidence_policy['availability_by_capture'])],
        observations=observations, evidence_policy={'supplier_assigned_literals': {batch.source_id: ('Probable',)}})
    return case, {'withheld_status_row_count': len(withheld)}
