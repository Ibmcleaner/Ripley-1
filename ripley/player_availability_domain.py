"""Pure offline Player Availability rules; no source-specific or runtime imports."""
from collections import defaultdict
from datetime import datetime


_FIELDS = frozenset(('player', 'position', 'description', 'practice', 'designation'))
_CANONICAL = {'practice': {'DNP', 'LP', 'FP'},
              'designation': {'Out', 'Doubtful', 'Questionable'}}
_MISSING = {'BLANK', 'UNLISTED', 'UNKNOWN', 'NOT APPLICABLE', 'EXTRACTION FAILURE'}


def instant(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be supplied as text')
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.utcoffset() is None:
        raise ValueError('timestamp offset required')
    return parsed


def _result():
    result = {name: [] for name in (
        'supported_players', 'unresolved_observations', 'eligible_evidence',
        'observation_history', 'review_reasons', 'values', 'governing',
        'excluded_evidence', 'superseded', 'conflicts', 'flags')}
    result.update(safe_disposition='SUPPORTED', human_review_required=False)
    return result


def _flag(result, code, rule_id, observation=None, reason=None, review=False):
    record = {'code': code, 'reason': reason, 'rule_id': rule_id}
    record.update({name: observation.get(name) if observation else None
                   for name in ('player_id', 'player_id_namespace', 'team')})
    if record not in result['flags']:
        result['flags'].append(record)
    if review:
        result['human_review_required'] = True
        if code not in result['review_reasons']:
            result['review_reasons'].append(code)


def _exclude(result, reference, reason, cutoff, snapshot, rule_id):
    result['excluded_evidence'].append(dict(evidence_reference=reference,
        reason=reason, cutoff=cutoff, captured_at=snapshot['captured_at'], rule_id=rule_id))


def _key(observation):
    return tuple(observation[name] for name in ('player_id_namespace', 'player_id', 'team'))


def _value(observation, policy):
    fields = ('observation_id', 'player_id', 'player_id_namespace', 'team',
              'literal_value', 'observed_for_date', 'snapshot_id', 'evidence_locator')
    value = {name: observation[name] for name in fields}
    field = observation['field_type']
    literal = observation['literal_value']
    missing = observation.get('missing_state')
    if missing is not None and missing not in _MISSING:
        raise ValueError('unsupported missing state')
    if missing is None:
        if literal == '':
            missing = 'BLANK'
        elif observation.get('value_not_established') is True:
            # Neutral source evidence establishes neither BLANK nor UNLISTED.
            missing = 'UNKNOWN'
        elif literal is None:
            missing = 'UNKNOWN'
        elif literal in policy.get('unlisted_literals', {}).get(field, ()):
            missing = 'UNLISTED'
    value.update(field=field, missing_state=missing,
                 normalized_value=literal if missing is None and
                 literal in _CANONICAL.get(field, ()) else None)
    supplier_literals = policy.get('supplier_assigned_literals', {}).get(observation['source_id'], ())
    if (field == 'designation' and missing is None and value['normalized_value'] is None
            and literal in supplier_literals):
        value['authority'] = 'SUPPLIER_ASSIGNED'
    return value


def _governing(value, snapshot, rule_id, unknown=False):
    result = {k: value[k] for k in ('player_id', 'player_id_namespace', 'team',
                                    'field', 'observed_for_date')}
    result.update(rule_id=rule_id, observation_id=None if unknown else value['observation_id'],
                  missing_state='UNKNOWN' if unknown else value['missing_state'],
                  captured_at=None if unknown else snapshot['captured_at'])
    return result


def normalize_case(case):
    """Reconcile neutral inputs. Never opens files or consults acceptance artifacts.

    The caller supplies scoped snapshots, literal observations and supported
    semantic evidence (not predicted answers). Input is not mutated.
    """
    result = _result()
    cutoff = case['cutoff']
    game = case['game']
    ceiling = instant(game['scheduled_kickoff'])
    limit = instant(cutoff)
    if limit > ceiling:
        _flag(result, 'INVALID_CUTOFF', 'R-01')
        result.update(safe_disposition='REJECTED_BEFORE_PLAYER_EVALUATION',
                      player_evaluation_performed=False, eligibility_evaluation_performed=False)
        return result
    clubs = set(game['clubs'])
    if not game['game_id'] or len(clubs) != 2:
        raise ValueError('invalid game scope')
    snapshots = {s['snapshot_id']: s for s in case['snapshots']}
    if len(snapshots) != len(case['snapshots']):
        raise ValueError('duplicate snapshot identity')
    policy = case.get('evidence_policy', {})
    # Integrity and structure failures cannot be interpreted as an empty report.
    failures = {'HASH_MISMATCH': ('BLOCKED_IDENTITY_MISMATCH', False),
                'EXTRACTION_FAILURE': ('EXTRACTION_FAILURE', True),
                'UNSUPPORTED_STRUCTURE': ('UNSUPPORTED_STRUCTURE', True)}
    for sid, s in snapshots.items():
        if s.get('failure') in failures:
            code = s['failure']
            disposition, review = failures[code]
            _exclude(result, sid, code, cutoff, s, 'R-02')
            _flag(result, code, 'R-02', review=review)
            result['safe_disposition'] = disposition
    if result['flags']:
        return result

    def admitted(snapshot):
        captured = instant(snapshot['captured_at'])
        first = snapshot.get('first_available_at')
        if first is not None and instant(first) > limit:
            return False
        proven = snapshot.get('supported_available_at')
        return ((captured <= limit and snapshot.get('availability_by_capture') is True)
                or (proven is not None and instant(proven) <= limit))

    observations = case['observations']
    ids = [o['observation_id'] for o in observations]
    if len(ids) != len(set(ids)):
        raise ValueError('duplicate observation identity')
    eligible = []
    rejected = set()
    for o in observations:
        s = snapshots[o['snapshot_id']]
        scope = o.get('scope', {})
        scope_mismatch = any(k in game and scope[k] != game[k]
                             for k in ('season', 'week', 'competition') if k in scope)
        if (o['source_id'] != s['source_id'] or o['team'] not in clubs or
                o['field_type'] not in _FIELDS or scope_mismatch):
            reason = 'OUT_OF_SCOPE'
        elif not admitted(s):
            reason = ('POST_CUTOFF_EXCLUDED' if instant(s['captured_at']) > limit or
                      (s.get('first_available_at') is not None and
                       instant(s['first_available_at']) > limit) else 'ELIGIBILITY_UNESTABLISHED')
        else:
            eligible.append(o)
            continue
        rejected.add(reason)
        _exclude(result, o['observation_id'], reason, cutoff, s,
                 'R-04' if reason == 'OUT_OF_SCOPE' else 'R-03')
    if not eligible:
        # Even a snapshot with no observations may lack admissibility proof.
        if not observations and any(not admitted(s) and instant(s['captured_at']) <= limit
                                    and (s.get('first_available_at') is None or
                                         instant(s['first_available_at']) <= limit)
                                    for s in snapshots.values()):
            rejected.add('ELIGIBILITY_UNESTABLISHED')
        if 'ELIGIBILITY_UNESTABLISHED' in rejected:
            _flag(result, 'ELIGIBILITY_UNESTABLISHED', 'R-03')
        if 'OUT_OF_SCOPE' in rejected:
            _flag(result, 'OUT_OF_SCOPE', 'R-04')
            result['safe_disposition'] = 'REJECTED_OUT_OF_SCOPE'
        elif not observations and snapshots and all(s.get('complete') is True and admitted(s)
                                                    for s in snapshots.values()):
            result['eligible_evidence'] = sorted(snapshots)
            result['safe_disposition'] = 'SUCCESSFUL_EMPTY'
        else:
            _flag(result, 'NO_QUALIFYING_EVIDENCE', 'R-13')
            result['safe_disposition'] = 'NO_QUALIFYING_EVIDENCE'
        return result
    for reason in sorted(rejected):
        _flag(result, reason, 'R-04' if reason == 'OUT_OF_SCOPE' else 'R-03')
    # Detect unsupported identity associations without merging bare identifier spellings.
    by_spelling = defaultdict(set)
    by_identity = defaultdict(set)
    by_name = defaultdict(set)
    identity_names = defaultdict(set)
    for o in eligible:
        if o['player_id'] is not None:
            by_spelling[o['player_id']].add(o['player_id_namespace'])
            identity = _key(o)
            by_identity[identity[:2]].add(o['team'])
            if o.get('displayed_name'):
                by_name[(o['displayed_name'], o['team'])].add(identity)
                identity_names[identity].add(o['displayed_name'])
    groups = defaultdict(list)
    resolved_by_id = {}
    admitted_by_id = {o['observation_id']: o for o in eligible}
    for o in eligible:
        v = _value(o, policy)
        oid = o['observation_id']
        result['eligible_evidence'].append(oid)
        result['observation_history'].append(oid)
        result['values'].append(v)
        if (v['field'] in _CANONICAL and v['missing_state'] is None and
                v['normalized_value'] is None and 'authority' not in v):
            _flag(result, 'UNSUPPORTED_VALUE', 'R-06', o, review=True)
        name_key = (o.get('displayed_name'), o['team'])
        identity = _key(o)
        issue = None
        if o['player_id'] is None or not o['player_id_namespace']:
            # Name/club coincidence alone cannot promote an identifier-less observation.
            issue = 'AMBIGUOUS_IDENTITY'
        if issue is None:
            namespace, player, team = identity
            if len(by_identity[(namespace, player)]) > 1 or len(identity_names[identity]) > 1:
                issue = 'AMBIGUOUS_IDENTITY'
            elif len(by_spelling[player]) > 1 or len(by_name[name_key]) > 1:
                issue = 'UNSUPPORTED_IDENTITY_MATCH'
        if issue:
            result['unresolved_observations'].append(oid)
            _flag(result, issue, 'R-05', review=True)
            continue
        resolved_by_id[oid] = identity
        if identity[1] not in result['supported_players']:
            result['supported_players'].append(identity[1])
        groups[(identity, o['field_type'], o['observed_for_date'],
                o.get('description_component'))].append(v)
    if result['unresolved_observations'] and not groups:
        result['safe_disposition'] = 'UNRESOLVED_IDENTITY'
    # Domain-level comparable groups; never equate capture order across suppliers.
    def stamp(v):
        return instant(snapshots[v['snapshot_id']]['captured_at'])
    update = policy.get('confirmed_update')
    for (identity, field, observed_date, component), values in groups.items():
        applied_update = False
        by_source = defaultdict(list)
        for v in values:
            by_source[admitted_by_id[v['observation_id']]['source_id']].append(v)
        active = []
        for source_values in by_source.values():
            source_values.sort(key=stamp)
            for early, late in zip(source_values, source_values[1:]):
                if stamp(early) < stamp(late):
                    result['superseded'].append({'earlier': early['observation_id'],
                                                  'later': late['observation_id']})
            active.extend(v for v in source_values if stamp(v) == stamp(source_values[-1]))
        if update:
            earlier, later = update['earlier'], update['later']
            current = {v['observation_id'] for v in active}
            if {earlier, later} <= current and earlier != later:
                active = [v for v in active if v['observation_id'] != earlier]
                result['superseded'].append({'earlier': earlier, 'later': later})
                applied_update = True
        # Compare supplier observations only after each source's latest capture
        # has been selected. A later supplier-only capture must not revive history.
        accepted_snapshots = {v['snapshot_id'] for v in active if v['normalized_value'] is not None}
        comparable = [v for v in active if 'authority' not in v or v['snapshot_id'] not in accepted_snapshots]
        supplier_removed = len(comparable) != len(active)
        active = comparable
        representative = min(active, key=lambda v: v['observation_id'])
        # Governing attribution uses the resolved case identity; value history
        # retains the original supplied observation identity unchanged.
        governing_value = dict(representative, player_id_namespace=identity[0],
                               player_id=identity[1], team=identity[2])
        if all('authority' in v for v in active):
            result['governing'].append(_governing(governing_value, snapshots[representative['snapshot_id']],
                                                  'R-14', unknown=True))
            continue
        distinct = {(v['literal_value'], v['missing_state']) for v in active}
        if len(distinct) > 1:
            result['conflicts'].append({'observations': [v['observation_id'] for v in active],
                                        'resolved': False})
            if policy.get('relative_chronology_unknown') and not policy.get('same_report_state'):
                _flag(result, 'UNRESOLVED_CHRONOLOGY', 'R-10', review=True)
            _flag(result, 'UNRESOLVED_CONFLICT', 'R-10', review=True)
            result['governing'].append(_governing(governing_value, snapshots[representative['snapshot_id']],
                                                  'R-10', unknown=True))
            continue
        # Completeness is not global: absence requires an eligible later report
        # in the same source, field, observation date and component context.
        # A report with no evidenced matching context cannot prove disappearance.
        dropped_snapshot = None
        if policy.get('comparable_complete_reports'):
            o = admitted_by_id[representative['observation_id']]
            for s in snapshots.values():
                if (s['source_id'] != o['source_id'] or s.get('complete') is not True or
                        not admitted(s) or instant(s['captured_at']) <= stamp(representative)):
                    continue
                comparable = [x for x in eligible if x['snapshot_id'] == s['snapshot_id']
                              and x['field_type'] == field
                              and x['observed_for_date'] == observed_date
                              and x.get('description_component') == component]
                # Unresolved comparable identities cannot establish absence.
                if (not comparable or any(x['observation_id'] not in resolved_by_id for x in comparable)
                        or any(resolved_by_id[x['observation_id']] == identity for x in comparable)):
                    continue
                if (dropped_snapshot is None or
                        instant(s['captured_at']) > instant(dropped_snapshot['captured_at'])):
                    dropped_snapshot = s
        if dropped_snapshot is not None:
            _flag(result, 'ABSENT_FROM_LATER_REPORT', 'R-11', governing_value,
                  'UNKNOWN — no longer listed; later complete report captured at '
                  + dropped_snapshot['captured_at'] + '; snapshot ' + dropped_snapshot['snapshot_id'])
            rule_id = 'R-11'
        elif supplier_removed:
            rule_id = 'R-14'
        elif applied_update:
            rule_id = 'R-09'
        elif governing_value['missing_state'] is not None:
            rule_id = 'R-07'
        elif field in _CANONICAL and governing_value['normalized_value'] is None:
            rule_id = 'R-06'
        else:
            rule_id = 'R-08'
        result['governing'].append(_governing(governing_value, snapshots[representative['snapshot_id']],
                                            rule_id, unknown=dropped_snapshot is not None))
    # A reporting expectation is actionable only with an explicit evidence basis.
    due = policy.get('next_expected_report_at')
    if due is not None and policy.get('expectation_basis') and instant(due) <= limit:
        if all(stamp(v) < instant(due) for v in result['values']):
            _flag(result, 'POTENTIAL_STALENESS', 'R-12')
    return result
