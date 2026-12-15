"""Assemble one fictional game using explicit links to the original league snapshot."""
from collections.abc import Mapping

from .sportsdataio_injury_reader import (
    PLAYER_NAMESPACE, _OBSERVATION_FIELDS, _instant, _opaque, _reject, assemble_fictional_case,
)
from .sportsdataio_schedule_adapter import PartitionResult


def assemble_partitioned_case(batch, partition_result, game_id, *, evidence_policy):
    """Return the neutral case and original-capture selection metadata."""
    if (type(partition_result) is not PartitionResult or partition_result._batch is not batch
            or partition_result.provenance['weekly_snapshot_ref'] != batch.capture_ref):
        _reject('ASSEMBLY_PARTITION_MISMATCH')
    if type(game_id) is not int or game_id not in partition_result.games:
        _reject('ASSEMBLY_GAME_UNSUPPORTED')
    cutoff = partition_result.cutoff
    game = partition_result.games[game_id]
    if not game.assembly_eligible:
        _reject('ASSEMBLY_GAME_INELIGIBLE')

    linkage = game.provenance['weekly_record_linkage']
    ordinals = tuple(sorted(ordinal for _, ordinal, _ in linkage))
    if len(linkage) == len(batch.private_records):
        case, _ = assemble_fictional_case(batch, game_context=game.game_context,
                                         cutoff=cutoff, evidence_policy=evidence_policy)
    else:
        selected_ids = {iid for iid, _, _ in linkage}
        selected = (observation for observation in batch.observations
                    if observation['provider_record_id'] in selected_ids)
        case = _assemble_selection(batch, game.game_context, cutoff, evidence_policy, selected)
    if _instant(partition_result._schedule_received_at, 'ASSEMBLY_CUTOFF_INVALID') > _instant(
            cutoff, 'ASSEMBLY_CUTOFF_INVALID'):
        _reject('ASSEMBLY_GAME_INELIGIBLE')
    return case, dict(
        source_capture_ref=batch.capture_ref,
        schedule_capture_ref=partition_result.provenance['schedule_snapshot_ref'],
        rule_version=partition_result.provenance['association_rule_version'],
        selected_row_ordinals=ordinals,
        unselected_batch_row_count=len(batch.private_records) - len(linkage),
        withheld_status_row_count=partition_result.withheld_status_counts[game_id],
    )


def _assemble_selection(batch, game_context, cutoff, evidence_policy, selected_observations):
    # The partition already validated the original batch and observation linkage.
    # Keep the accepted assembler's remaining input checks and neutral projection.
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
    for o in selected_observations:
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
    return case
