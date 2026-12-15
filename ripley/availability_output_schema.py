"""Closed structural contracts for the three fictional availability adapters."""


def obj(**fields):
    return 'object', fields


def arr(item):
    return 'array', item


def enum(*literals):
    return 'enum', *literals


def union(*schemas):
    return 'one_of', *schemas


TEXT = ('str',)
INT = ('int',)
BOOL = ('bool',)
NULL = ('null',)
MAYBE_TEXT = union(TEXT, NULL)
PLAYER = union(INT, TEXT)
IDENTITY_FIELDS = dict(player_id=union(PLAYER, NULL), player_id_namespace=MAYBE_TEXT, team=MAYBE_TEXT)
FIELD = enum('player', 'position', 'description', 'practice', 'designation')
MISSING = enum(None, 'BLANK', 'UNLISTED', 'UNKNOWN', 'NOT APPLICABLE', 'EXTRACTION FAILURE')
RULE = enum(*(f'R-{index:02}' for index in range(1, 15)))
DESIGNATION = enum('Out', 'Doubtful', 'Questionable')
FLAG = enum('INVALID_CUTOFF', 'HASH_MISMATCH', 'EXTRACTION_FAILURE', 'UNSUPPORTED_STRUCTURE',
            'OUT_OF_SCOPE', 'POST_CUTOFF_EXCLUDED', 'ELIGIBILITY_UNESTABLISHED', 'NO_QUALIFYING_EVIDENCE',
            'UNSUPPORTED_VALUE', 'AMBIGUOUS_IDENTITY', 'UNSUPPORTED_IDENTITY_MATCH', 'UNRESOLVED_CHRONOLOGY',
            'UNRESOLVED_CONFLICT', 'ABSENT_FROM_LATER_REPORT', 'POTENTIAL_STALENESS')
EXCLUSION = enum('HASH_MISMATCH', 'EXTRACTION_FAILURE', 'UNSUPPORTED_STRUCTURE', 'OUT_OF_SCOPE',
                 'ELIGIBILITY_UNESTABLISHED', 'POST_CUTOFF_EXCLUDED')

VALUE = dict(**IDENTITY_FIELDS, observation_id=TEXT, snapshot_id=TEXT, evidence_locator=TEXT,
             literal_value=union(TEXT, INT, BOOL, ('float',), NULL), observed_for_date=MAYBE_TEXT,
             field=FIELD, missing_state=MISSING,
             normalized_value=enum(None, 'Out', 'Doubtful', 'Questionable', 'DNP', 'LP', 'FP'))
STAGE = dict(supported_players=arr(PLAYER), unresolved_observations=arr(TEXT), eligible_evidence=arr(TEXT),
             observation_history=arr(TEXT), review_reasons=arr(FLAG),
             values=arr(union(obj(**VALUE), obj(**VALUE, authority=enum('SUPPLIER_ASSIGNED')))),
             governing=arr(obj(**IDENTITY_FIELDS, field=FIELD, observed_for_date=MAYBE_TEXT,
                               observation_id=MAYBE_TEXT, missing_state=MISSING, captured_at=MAYBE_TEXT,
                               rule_id=RULE)),
             excluded_evidence=arr(obj(evidence_reference=TEXT, reason=EXCLUSION,
                                       cutoff=TEXT, captured_at=TEXT, rule_id=RULE)),
             superseded=arr(obj(earlier=TEXT, later=TEXT)),
             conflicts=arr(obj(observations=arr(TEXT), resolved=BOOL)),
             flags=arr(obj(**IDENTITY_FIELDS, reason=MAYBE_TEXT, code=FLAG, rule_id=RULE)),
             human_review_required=BOOL)
STAGE_A = union(obj(**STAGE, safe_disposition=enum('SUPPORTED', 'BLOCKED_IDENTITY_MISMATCH',
    'EXTRACTION_FAILURE', 'UNSUPPORTED_STRUCTURE', 'REJECTED_OUT_OF_SCOPE', 'SUCCESSFUL_EMPTY',
    'NO_QUALIFYING_EVIDENCE', 'UNRESOLVED_IDENTITY')),
    obj(**STAGE, safe_disposition=enum('REJECTED_BEFORE_PLAYER_EVALUATION'),
        player_evaluation_performed=BOOL, eligibility_evaluation_performed=BOOL))

PROVENANCE = dict(observation_id=TEXT, capture_ref=TEXT, captured_at=TEXT, source_id=TEXT, evidence_locator=TEXT)
DESIGNATION_RECORD = obj(**PROVENANCE, designation=DESIGNATION)
SUPPLIER_RECORD = obj(**PROVENANCE, literal=enum('Probable'), authority=enum('SUPPLIER_ASSIGNED'),
                      assignment_time=NULL)
CURRENT = obj(state=enum('ESTABLISHED', 'UNRESOLVED_CONFLICT', 'NOT_ESTABLISHED_UNACCEPTED',
                         'NOT_ESTABLISHED_WITHHELD', 'NOT_ESTABLISHED_ABSENT', 'NO_DESIGNATION_ON_RECORD'),
              designation=union(DESIGNATION_RECORD, NULL),
              display=enum(None, 'Current designation not established'), reason=enum(None, 'UNKNOWN'))
REPORT = obj(game_id=TEXT, cutoff=TEXT, latest_capture_ref=TEXT, latest_received_at_utc=TEXT,
             players=arr(obj(identity=('tuple', TEXT, INT, TEXT), current=union(CURRENT, NULL),
                             issue=enum(None, 'MIXED_ROW_STATE_UNRESOLVED'),
                             last_observed=union(DESIGNATION_RECORD, NULL),
                             designation_history=arr(DESIGNATION_RECORD), designation_gap_capture_refs=arr(TEXT),
                             supplier_observations=arr(SUPPLIER_RECORD), conflicts=arr(arr(TEXT)))))
CITATIONS = arr(obj(capture_id=TEXT, acquisition_capture_ref=MAYBE_TEXT))

RULES_OUTPUT = obj(availability_result=STAGE_A)
CAPTURED_OUTPUT = obj(availability_result=obj(stage_a=STAGE_A, capture_citations=CITATIONS))
HISTORY_OUTPUT = obj(availability_history_result=obj(stage_a=STAGE_A, capture_citations=CITATIONS,
                                                     option_c_report=REPORT))
