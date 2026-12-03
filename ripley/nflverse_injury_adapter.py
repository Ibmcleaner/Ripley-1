"""Disposable, offline nflverse CSV-to-neutral observation mapping.

No temporal eligibility, reconciliation or domain missing-state decisions.
Returns private values to the local caller only; never writes or logs them.
"""
import csv
import io
from decimal import Decimal, InvalidOperation


NAMESPACE = 'NFLVERSE/GSIS'
_STRUCTURAL_REQUIRED = frozenset(('season', 'week', 'game_type', 'team', 'gsis_id'))
# Admitted source-version drift guards, not provider-neutral requirements.
_SOURCE_VERSION_REQUIRED = frozenset(('report_status', 'practice_status'))
_REQUIRED = _STRUCTURAL_REQUIRED | _SOURCE_VERSION_REQUIRED
_FIELDS = (
    ('full_name', 'player', None),
    ('position', 'position', None),
    ('report_primary_injury', 'description', ('report', 'primary')),
    ('report_secondary_injury', 'description', ('report', 'secondary')),
    ('practice_primary_injury', 'description', ('practice', 'primary')),
    ('practice_secondary_injury', 'description', ('practice', 'secondary')),
    ('report_status', 'designation', None),
    ('practice_status', 'practice', None),
)


class MappingError(ValueError):
    """Sanitized mapping failure; never includes a source row or value."""


def _whole_number(value):
    try:
        number = Decimal(value)
        if not number.is_finite() or number != number.to_integral_value():
            raise MappingError('INVALID_SCOPE_NUMBER')
        return int(number)
    except (InvalidOperation, ValueError, OverflowError):
        raise MappingError('INVALID_SCOPE_NUMBER') from None


def _raw_missing(value):
    if value == '':
        return 'EMPTY_CELL'
    if value == 'NA':
        return 'LITERAL_NA'
    return None


def map_csv(data, *, source_id, snapshot_id):
    """Translate UTF-8 CSV bytes into source capabilities and neutral observations.

    Row ordinals are 1-based logical data-record numbers, not physical line
    numbers. The caller separately binds the immutable snapshot and its timing.
    A raw supplier timestamp is retained only if actually supplied, with unknown
    semantics. No observation date or availability time is fabricated.
    """
    if not isinstance(data, bytes) or not source_id or not snapshot_id:
        raise MappingError('INVALID_MAPPING_INPUT')
    try:
        stream = io.StringIO(data.decode('utf-8-sig'), newline='')
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if not header or len(header) != len(set(header)) or '' in header:
            raise MappingError('INVALID_HEADER')
        if not _REQUIRED <= set(header):
            raise MappingError('MISSING_REQUIRED_COLUMN')
        rows = []
        observations = []
        for ordinal, values in enumerate(reader, start=1):
            if len(values) != len(header):
                raise MappingError('RECORD_WIDTH_MISMATCH')
            row = dict(zip(header, values))
            season, week = _whole_number(row['season']), _whole_number(row['week'])
            if not row['team'] or not row['game_type']:
                raise MappingError('MISSING_SCOPE_VALUE')
            pid = row['gsis_id'] if _raw_missing(row['gsis_id']) is None else None
            scope = {'season': season, 'week': week, 'competition': row['game_type']}
            raw_timestamp = row.get('date_modified')
            displayed_name = row.get('full_name')
            if displayed_name is None or _raw_missing(displayed_name) is not None:
                displayed_name = None
            rows.append({'row_ordinal': ordinal, 'scope': scope,
                         'team': row['team'], 'player_id': pid,
                         'player_id_namespace': NAMESPACE,
                         'identifier_literal': row['gsis_id'],
                         'identifier_raw_missing': _raw_missing(row['gsis_id']),
                         'raw_provider_timestamp': raw_timestamp})
            for column, field, component in _FIELDS:
                if column not in row:
                    continue
                locator = f'row:{ordinal}/column:{column}'
                observation = dict(observation_id=f'{snapshot_id}/{locator}',
                    source_id=source_id, provider_record_id=None,
                    player_id=pid, player_id_namespace=NAMESPACE,
                    displayed_name=displayed_name, team=row['team'],
                    field_type=field, literal_value=row[column],
                    observed_for_date=None, provider_updated_at=None,
                    missing_state=None, raw_missing_representation=_raw_missing(row[column]),
                    value_not_established=(_raw_missing(row[column]) == 'LITERAL_NA'),
                    evidence_locator=locator, snapshot_id=snapshot_id,
                    derivation_reference=None, scope=scope.copy())
                if component is not None:
                    # These neutral qualifiers preserve separate supplied fields;
                    # never concatenate them into purported original wording.
                    observation['description_component'] = component
                observations.append(observation)
        return {'columns': tuple(header), 'rows': rows, 'observations': observations,
                'provider_timestamp_present': 'date_modified' in header,
                'provider_timestamp_semantics': 'UNKNOWN'}
    except (UnicodeError, csv.Error):
        raise MappingError('EXTRACTION_FAILURE') from None
