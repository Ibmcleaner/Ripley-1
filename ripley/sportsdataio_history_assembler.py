"""Fictional history over accepted weekly partitions and one schedule snapshot."""
from collections.abc import Mapping

from .player_availability_domain import instant, normalize_case
from .sportsdataio_injury_reader import PLAYER_NAMESPACE, WeeklyObservationBatch
from .sportsdataio_partition_assembler import assemble_partitioned_case
from .sportsdataio_schedule_adapter import PartitionResult, ScheduleSnapshot

__all__ = ['assemble_game_history']

_GAME_REFUSALS = frozenset((
    'GAME_CANCELED', 'GAME_DELETED', 'KICKOFF_MISSING', 'KICKOFF_INVALID',
    'SCHEDULE_AFTER_CUTOFF', 'SCHEDULE_AFTER_EVALUATION',
    'SCHEDULED_KICKOFF_ELAPSED', 'ASSEMBLY_TIME_INVALID',
))
_SCOPE = ('season', 'week', 'season_type', 'competition')


def _refuse(code):
    raise ValueError(code) from None


def _time(value):
    try:
        return instant(value)
    except (ValueError, OverflowError):
        _refuse('HISTORY_TIME_INVALID')


def _game_guard(game):
    for code in game.diagnostics:
        if code in _GAME_REFUSALS:
            _refuse(code)
        if code != 'NO_DESIGNATION_OBSERVATIONS':
            _refuse('HISTORY_ASSOCIATION_INVALID')
    if not game.assembly_eligible and game.diagnostics != ('NO_DESIGNATION_OBSERVATIONS',):
        _refuse('HISTORY_ASSOCIATION_INVALID')


def _linked_people(batch, ordinals):
    present, withheld = set(), set()
    for ordinal in ordinals:
        record = batch.private_records[ordinal - 1]
        identity, fields = record['identity_scope'], record['optional_fields']
        person = (batch.source_id, identity['PlayerID'], fields['Team'].raw_value)
        present.add(person)
        if fields['Status'].raw_presence != 'NONEMPTY':
            withheld.add(person)
    return present, withheld


def assemble_game_history(captures, game_id, *, evidence_policy):
    """Return a neutral case and private metadata.

    Each input pair is (authenticated schedule snapshot, accepted partition).
    Supply the same snapshot for every partition. The partition holds its
    original weekly reader batch. Nothing is fetched or written.
    """
    if (not isinstance(evidence_policy, Mapping)
            or set(evidence_policy) != {'availability_by_capture'}
            or type(evidence_policy['availability_by_capture']) is not bool):
        _refuse('ASSEMBLY_EVIDENCE_POLICY_INVALID')
    if type(game_id) is not int:
        _refuse('ASSEMBLY_GAME_UNSUPPORTED')

    ordered, references, receipts = [], set(), set()
    baseline = None
    for pair in captures:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            _refuse('HISTORY_INPUT_INVALID')
        schedule, part = pair
        if type(schedule) is not ScheduleSnapshot or type(part) is not PartitionResult:
            _refuse('HISTORY_INPUT_INVALID')
        batch = part._batch
        if type(batch) is not WeeklyObservationBatch or batch.complete is not False:
            _refuse('HISTORY_INPUT_INVALID')
        provenance = part.provenance
        descriptor = schedule.descriptor
        if (provenance['weekly_snapshot_ref'] != batch.capture_ref
                or provenance['schedule_snapshot_ref'] != descriptor.capture_ref
                or provenance['schedule_sha256'] != descriptor.expected_sha256
                or part._schedule_received_at != descriptor.response_received_at_utc):
            _refuse('ASSEMBLY_PARTITION_MISMATCH')
        shared = (schedule, part.cutoff, part.evaluation_at,
                  tuple(batch.scope[k] for k in _SCOPE), provenance['association_rule_version'],
                  batch.reader_version, batch.schema_version)
        if baseline is None:
            baseline = shared
        else:
            if descriptor.capture_ref != baseline[0].descriptor.capture_ref:
                _refuse('HISTORY_SCHEDULE_REFERENCE_MISMATCH')
            if descriptor.expected_sha256 != baseline[0].descriptor.expected_sha256:
                _refuse('HISTORY_SCHEDULE_HASH_MISMATCH')
            if schedule != baseline[0]:
                _refuse('HISTORY_SCHEDULE_SNAPSHOT_MISMATCH')
            for actual, expected, code in zip(shared[1:], baseline[1:], (
                'HISTORY_CUTOFF_MISMATCH', 'HISTORY_EVALUATION_MISMATCH', 'HISTORY_SCOPE_MISMATCH',
                'HISTORY_RULE_VERSION_MISMATCH', 'HISTORY_RULE_VERSION_MISMATCH',
                'HISTORY_RULE_VERSION_MISMATCH',
            ), strict=True):
                if actual != expected:
                    _refuse(code)
        receipt = _time(batch.received_at_utc)
        if batch.capture_ref in references:
            _refuse('HISTORY_DUPLICATE_CAPTURE_REFERENCE')
        if receipt in receipts:
            _refuse('HISTORY_DUPLICATE_RECEIPT')
        references.add(batch.capture_ref)
        receipts.add(receipt)
        ordered.append((receipt, batch.capture_ref, batch, part))

    if baseline is None:
        _refuse('HISTORY_NO_ADMITTED_OBSERVATIONS')
    schedule, cutoff, evaluation_at, scope, rule, reader_version, schema_version = baseline
    limit = _time(cutoff)
    _time(evaluation_at)
    selected_game = next((row for row in schedule.records if row['GameID'] == game_id), None)
    if selected_game is None or tuple(selected_game[key] for key in ('Season', 'Week', 'SeasonType')) != scope[:3]:
        _refuse('ASSEMBLY_GAME_UNSUPPORTED')
    team_ids = (selected_game['HomeTeamID'], selected_game['AwayTeamID'])
    expected_game = dict(game_id=f'SPORTSDATAIO/GameID:{game_id}',
        clubs=[selected_game['HomeTeam'], selected_game['AwayTeam']],
        scheduled_kickoff=selected_game['kickoff'], season=scope[0], week=scope[1], competition=scope[3])

    merged = None
    examined = []
    latest = None
    adapter_version = None
    for receipt, ref, batch, part in sorted(ordered, key=lambda item: item[:2]):
        after_cutoff = receipt > limit
        if not after_cutoff and any(row.team_id in team_ids for row in part.ambiguous):
            _refuse('HISTORY_ASSOCIATION_AMBIGUOUS')

        game = part.games.get(game_id)
        links, withheld_count, ordinals = (), 0, ()
        if game is not None:
            evidence = game.provenance
            if adapter_version is not None and adapter_version != evidence['adapter_version']:
                _refuse('HISTORY_RULE_VERSION_MISMATCH')
            adapter_version = evidence['adapter_version']
            if not after_cutoff:
                _game_guard(game)
                if (evidence['game_id'] != game_id or evidence['team_ids'] != team_ids
                        or evidence['schedule_record_locator'] != selected_game['row_ordinal']
                        or evidence['schedule_snapshot_ref'] != schedule.descriptor.capture_ref
                        or evidence['schedule_sha256'] != schedule.descriptor.expected_sha256
                        or evidence['weekly_snapshot_ref'] != ref):
                    _refuse('HISTORY_GAME_CONTEXT_CONFLICT')
                if game.assembly_eligible:
                    context = dict(game.game_context)
                    # Associated teams reflect the rows in each capture. The
                    # scheduled game context must be identical independently.
                    del context['associated_source_teams']
                    context['clubs'] = list(context['clubs'])
                    if context != expected_game:
                        _refuse('HISTORY_GAME_CONTEXT_CONFLICT')
            links = evidence['weekly_record_linkage']
            withheld_count = part.withheld_status_counts[game_id]
            ordinals = tuple(sorted(ordinal for _, ordinal, _ in links))

        if after_cutoff:
            disposition = 'AFTER_CUTOFF'
        elif game is None:
            disposition = 'NO_ROWS_FOR_GAME'
        elif not game.assembly_eligible:
            disposition = 'ADMITTED_NO_OBSERVATIONS'
        else:
            case, metadata = assemble_partitioned_case(batch, part, game_id,
                                                       evidence_policy=evidence_policy)
            if (case['game'] != expected_game or case['cutoff'] != cutoff
                    or metadata['selected_row_ordinals'] != ordinals):
                _refuse('HISTORY_GAME_CONTEXT_CONFLICT')
            if merged is None:
                merged = dict(case, snapshots=[], observations=[])
            merged['snapshots'].extend(case['snapshots'])
            merged['observations'].extend(case['observations'])
            disposition = 'ADMITTED'

        examined.append(dict(capture_ref=ref, received_at_utc=batch.received_at_utc,
            timeframe_dependency_ref=batch.timeframe_dependency_ref,
            timeframe_dependency_age_seconds=batch.timeframe_dependency_age_seconds,
            weekly_record_linkage=links, selected_row_ordinals=ordinals,
            withheld_status_row_count=withheld_count, disposition=disposition))
        if disposition != 'AFTER_CUTOFF':
            latest = batch, ordinals

    if merged is None:
        _refuse('HISTORY_NO_ADMITTED_OBSERVATIONS')

    # Ask unchanged Stage A for governing identities. Do not derive authority
    # by taking the last raw row, which would bypass conflicts and eligibility.
    normalized = normalize_case(merged)
    if normalized['safe_disposition'] == 'REJECTED_BEFORE_PLAYER_EVALUATION':
        _refuse('INVALID_CUTOFF')
    if not normalized['eligible_evidence']:
        _refuse('HISTORY_NO_ADMITTED_OBSERVATIONS')
    observations = {obs['observation_id']: obs for obs in merged['observations']}
    governing = {}
    for item in normalized['governing']:
        ref = item['observation_id']
        if ref is not None:
            source = observations[ref]['source_id']
            key = source, item['player_id'], item['team']
            governing[key] = (item['player_id_namespace'], item['player_id'], item['team'])
    present, withheld = _linked_people(*latest)
    return merged, dict(captures=tuple(examined),
        schedule_capture_ref=schedule.descriptor.capture_ref,
        schedule_sha256=schedule.descriptor.expected_sha256,
        adapter_version=adapter_version, association_rule_version=rule,
        reader_version=reader_version, schema_version=schema_version,
        cutoff=cutoff, evaluation_at=evaluation_at,
        after_cutoff_count=sum(c['disposition'] == 'AFTER_CUTOFF' for c in examined),
        latest_admitted_capture_ref=latest[0].capture_ref,
        latest_admitted_received_at_utc=latest[0].received_at_utc,
        players_present_in_latest=tuple(sorted((PLAYER_NAMESPACE, player, team)
                                              for _, player, team in present)),
        players_withheld_in_latest=tuple(sorted((PLAYER_NAMESPACE, player, team)
                                               for _, player, team in withheld)),
        governing_players_not_in_latest=tuple(sorted(governing[k] for k in governing.keys() - present)),
        governing_players_withheld_in_latest=tuple(sorted(governing[k] for k in governing.keys() & withheld)))
