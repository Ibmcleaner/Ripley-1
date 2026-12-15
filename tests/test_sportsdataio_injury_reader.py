"""Fictional-only reader contract tests; no real files or provider access."""
import ast
from contextlib import redirect_stdout, redirect_stderr
import io
from dataclasses import FrozenInstanceError, replace
import hashlib
import json
from pathlib import Path
from types import MappingProxyType
import unittest

from ripley import sportsdataio_injury_reader as reader
from ripley.player_availability_domain import normalize_case

ROOT = Path(__file__).resolve().parents[1]
RULES_SHA = 'f993dce9a3f9abbf36260e1b689fb620340f4bb1a93242fee98b5092c56507a0'
FICTIONAL_SCOPE = {'ApiSeason': '2042REG', 'ApiWeek': '9'}
FICTIONAL_ROW = {'InjuryID': 7001, 'PlayerID': 8001, 'SeasonType': 1,
                 'Season': 2042, 'Week': 9, 'Team': 'FICTION-A', 'Status': 'Out'}
GAME = {'game_id': 'FICTION-GAME', 'clubs': ['FICTION-A', 'FICTION-B'],
        'scheduled_kickoff': '2042-09-05T12:00:00Z', 'season': 2042, 'week': 9,
        'competition': 'REG', 'associated_source_teams': ['FICTION-A', 'FICTION-B']}
CUTOFF = '2042-09-05T11:00:00Z'
POLICY = {'availability_by_capture': True}
OBS_KEYS = {'observation_id', 'provider_record_id', 'player_id', 'player_id_namespace',
            'source_team', 'field_type', 'literal_value', 'raw_presence',
            'observed_for_date', 'provider_updated_at', 'missing_state', 'evidence_locator',
            'snapshot_ref', 'derivation_reference'}


def encode(value):
    return json.dumps(value, ensure_ascii=False).encode('utf-8')


def descriptor(body, *, weekly):
    return reader.CaptureDescriptor(
        capture_ref='FICTION-WEEKLY' if weekly else 'FICTION-TIMEFRAME',
        endpoint='injuries-week' if weekly else 'timeframes-current',
        expected_bytes=len(body), expected_sha256=hashlib.sha256(body).hexdigest(),
        request_started_at_utc='2042-09-01T10:00:00Z' if weekly else '2042-09-01T09:00:00Z',
        response_received_at_utc='2042-09-01T10:01:00Z' if weekly else '2042-09-01T09:01:00Z',
        bound_timeframe_ref='FICTION-TIMEFRAME' if weekly else None)


def inputs(*, rows=None, timeframe=None, weekly_bytes=None, timeframe_bytes=None):
    w = encode([FICTIONAL_ROW] if rows is None else rows) if weekly_bytes is None else weekly_bytes
    t = encode(FICTIONAL_SCOPE if timeframe is None else timeframe) if timeframe_bytes is None else timeframe_bytes
    return w, descriptor(w, weekly=True), t, descriptor(t, weekly=False)


def batch(**kwargs):
    return reader.read_weekly_capture(*inputs(**kwargs))


def assemble(b, *, game=GAME, cutoff=CUTOFF, policy=POLICY):
    case, _meta = reader.assemble_fictional_case(b, game_context=game, cutoff=cutoff, evidence_policy=policy)
    return case


def row_without(key):
    return {k: v for k, v in FICTIONAL_ROW.items() if k != key}


class ReaderAssertions(unittest.TestCase):
    def rejection(self, code, *args):
        with self.assertRaises(reader.ReaderError) as caught:
            reader.read_weekly_capture(*args)
        self.assertEqual(str(caught.exception), code)
        self.assertEqual(caught.exception.args, (code,))

    def assembly_rejection(self, code, b, **kw):
        with self.assertRaises(reader.ReaderError) as caught:
            assemble(b, **kw)
        self.assertEqual(str(caught.exception), code)


class AuthenticationTests(ReaderAssertions):
    def test_01_valid_weekly_bytes_and_descriptor(self):
        b = batch()
        self.assertEqual(b.capture_ref, 'FICTION-WEEKLY')
        self.assertEqual(b.timeframe_dependency_ref, 'FICTION-TIMEFRAME')
        self.assertEqual(b.received_at_utc, '2042-09-01T10:01:00Z')
        self.assertEqual(b.request_started_at_utc, '2042-09-01T10:00:00Z')

    def test_02_weekly_byte_count(self):
        w, d, t, td = inputs()
        self.rejection('CAPTURE_BYTE_COUNT_MISMATCH', w, replace(d, expected_bytes=len(w)+1), t, td)
        self.rejection('CAPTURE_BYTE_COUNT_MISMATCH', w, replace(d, expected_bytes=True), t, td)

    def test_03_weekly_hash(self):
        w, d, t, td = inputs()
        self.rejection('CAPTURE_HASH_MISMATCH', w, replace(d, expected_sha256='0'*64), t, td)
        # Same byte count, different content cannot pass authentication.
        self.rejection('CAPTURE_HASH_MISMATCH', w.replace(b'Out', b'XYZ'), d, t, td)

    def test_04_weekly_endpoint(self):
        w, d, t, td = inputs()
        self.rejection('CAPTURE_ENDPOINT_MISMATCH', w, replace(d, endpoint='FICTION-WRONG'), t, td)

    def test_05_weekly_time(self):
        w, d, t, td = inputs()
        for kw in ({'request_started_at_utc':'2042-09-01T10:00:00'},
                   {'response_received_at_utc':'bad'},
                   {'response_received_at_utc':'2042-08-01T10:00:00Z'}):
            with self.subTest(kw=kw):
                self.rejection('CAPTURE_TIME_INVALID', w, replace(d, **kw), t, td)

    def test_06_missing_binding(self):
        w, d, t, td = inputs()
        for value in (None, ''):
            self.rejection('TIMEFRAME_BINDING_MISSING', w, replace(d, bound_timeframe_ref=value), t, td)

    def test_07_wrong_binding_no_fallback(self):
        w, d, t, td = inputs()
        self.rejection('TIMEFRAME_BINDING_MISMATCH', w, d, t, replace(td, capture_ref='FICTION-NEAREST'))
        self.rejection('TIMEFRAME_BINDING_MISMATCH', w, replace(d, capture_ref=td.capture_ref), t, td)

    def test_08_timeframe_byte_count(self):
        w, d, t, td = inputs()
        self.rejection('TIMEFRAME_BYTE_COUNT_MISMATCH', w, d, t, replace(td, expected_bytes=len(t)-1))

    def test_09_timeframe_hash(self):
        w, d, t, td = inputs()
        self.rejection('TIMEFRAME_HASH_MISMATCH', w, d, t, replace(td, expected_sha256='0'*64))

    def test_10_timeframe_endpoint(self):
        w, d, t, td = inputs()
        self.rejection('TIMEFRAME_ENDPOINT_MISMATCH', w, d, t, replace(td, endpoint='FICTION-WRONG'))

    def test_11_timeframe_time(self):
        w, d, t, td = inputs()
        for kw in ({'request_started_at_utc':'2042-09-01T09:00:00'},
                   {'response_received_at_utc':'bad'},
                   {'response_received_at_utc':'2042-08-01T10:00:00Z'}):
            with self.subTest(kw=kw):
                self.rejection('TIMEFRAME_TIME_INVALID', w, d, t, replace(td, **kw))

    def test_both_authenticated_before_parse(self):
        w, d, t, td = inputs(weekly_bytes=b'not JSON')
        self.rejection('TIMEFRAME_HASH_MISMATCH', w, d, t, replace(td, expected_sha256='0'*64))

    def test_offsets_are_retained_not_rewritten(self):
        w, d, t, td = inputs()
        offset = '2042-09-01T05:01:00-05:00'
        b = reader.read_weekly_capture(w, replace(d, response_received_at_utc=offset), t, td)
        self.assertEqual(b.received_at_utc, offset)


class TimeframeTests(ReaderAssertions):
    def test_12_single_object(self):
        self.assertEqual(dict(batch().scope), dict(season=2042, season_type=1, week=9, competition='REG'))

    def test_13_array(self):
        b = batch(timeframe=[{'FictionalNoise': True}, FICTIONAL_SCOPE])
        self.assertEqual(b.scope, batch().scope)

    def test_14_malformed_json(self):
        self.rejection('TIMEFRAME_BODY_INVALID', *inputs(timeframe_bytes=b'{'))

    def test_15_unsupported_shape(self):
        for v in (1, 'FICTION', [1], [FICTIONAL_SCOPE, None]):
            with self.subTest(v=v):
                self.rejection('TIMEFRAME_BODY_INVALID', *inputs(timeframe=v))

    def test_16_missing_api_season(self):
        self.rejection('TIMEFRAME_SCOPE_INVALID', *inputs(timeframe={'ApiWeek':'9'}))

    def test_17_missing_api_week(self):
        self.rejection('TIMEFRAME_SCOPE_INVALID', *inputs(timeframe={'ApiSeason':'2042REG'}))

    def test_ambiguous_and_split_scope(self):
        for v in ([], [{}, {}], [FICTIONAL_SCOPE, FICTIONAL_SCOPE],
                  [FICTIONAL_SCOPE, {'ApiWeek':'8'}],
                  [{'ApiSeason':'2042REG'}, {'ApiWeek':'9'}],
                  [FICTIONAL_SCOPE, {'ApiSeason':'2042REG','ApiWeek':'8'}]):
            with self.subTest(v=v):
                self.rejection('TIMEFRAME_SCOPE_INVALID', *inputs(timeframe=v))

    def test_scope_lexical_contract_and_season_type(self):
        for season, number in (('REG',1), ('PRE',2), ('POST',3)):
            b = batch(timeframe={'ApiSeason':'2042'+season,'ApiWeek':'09'},
                      rows=[dict(FICTIONAL_ROW, SeasonType=number)])
            self.assertEqual((b.scope['season_type'],b.scope['week'],b.scope['competition']), (number,9,season))
        for v in ({'ApiSeason':'2042','ApiWeek':'9'}, {'ApiSeason':'2042reg','ApiWeek':'9'},
                  {'ApiSeason':'2042REG','ApiWeek':9}, {'ApiSeason':'2042REG','ApiWeek':' 9'},
                  {'ApiSeason':'2042REG','ApiWeek':'123'}):
            self.rejection('TIMEFRAME_SCOPE_INVALID', *inputs(timeframe=v))

    def test_duplicate_timeframe_member(self):
        self.rejection('DUPLICATE_JSON_MEMBER', *inputs(timeframe_bytes=b'{"ApiSeason":"2042REG","ApiWeek":"9","ApiWeek":"8"}'))


class WeeklyBodyTests(ReaderAssertions):
    def test_18_valid_array(self):
        self.assertEqual(len(batch().observations), 1)

    def test_19_invalid_utf8(self):
        self.rejection('BODY_NOT_UTF8', *inputs(weekly_bytes=b'\xff'))

    def test_20_malformed_json(self):
        for body in (b'[', b'[NaN]', b'[Infinity]', b'[1e999]'):
            self.rejection('JSON_MALFORMED', *inputs(weekly_bytes=body))

    def test_21_duplicate_member_any_depth(self):
        for body in (b'[{"InjuryID":1,"InjuryID":2}]', b'[{"x":{"y":1,"y":2}}]'):
            self.rejection('DUPLICATE_JSON_MEMBER', *inputs(weekly_bytes=body))

    def test_22_non_array(self):
        for v in (FICTIONAL_ROW, 1, 'FICTION'):
            self.rejection('BODY_NOT_ARRAY', *inputs(rows=v))

    def test_23_non_object_row(self):
        self.rejection('ROW_NOT_OBJECT', *inputs(rows=[FICTIONAL_ROW, 1]))

    def test_24_to_28_required_fields(self):
        for key in ('InjuryID', 'PlayerID', 'SeasonType', 'Season', 'Week'):
            with self.subTest(key=key):
                self.rejection('MISSING_REQUIRED_IDENTITY', *inputs(rows=[row_without(key)]))

    def test_29_to_31_strict_int_types(self):
        for key in ('InjuryID', 'PlayerID', 'SeasonType', 'Season', 'Week'):
            for bad in (True, False, 1.0, '1', None):
                with self.subTest(key=key, bad=bad):
                    self.rejection('FIELD_WRONG_TYPE', *inputs(rows=[dict(FICTIONAL_ROW, **{key:bad})]))

    def test_32_duplicate_injury_id(self):
        self.rejection('DUPLICATE_INJURY_ID', *inputs(rows=[FICTIONAL_ROW,dict(FICTIONAL_ROW,PlayerID=8002)]))

    def test_33_any_scope_mismatch_refuses_whole_batch(self):
        for field, value in (('Season',2043),('SeasonType',2),('Week',8)):
            self.rejection('SCOPE_MISMATCH', *inputs(rows=[FICTIONAL_ROW,
                dict(FICTIONAL_ROW,InjuryID=7002, **{field:value})]))

    def test_duplicate_player_id_is_not_duplicate_injury_id(self):
        b = batch(rows=[FICTIONAL_ROW, dict(FICTIONAL_ROW,InjuryID=7002,Status='FICTIONAL SECOND')])
        self.assertEqual([o['provider_record_id'] for o in b.observations],[7001,7002])
        self.assertEqual([o['player_id'] for o in b.observations],[8001,8001])
        self.assertNotEqual(b.observations[0]['observation_id'],b.observations[1]['observation_id'])

    def test_empty_array_incomplete_not_absence(self):
        b = batch(rows=[])
        self.assertFalse(b.complete)
        self.assertEqual(b.observations, ())
        self.assertEqual(b.private_records, ())
        result = normalize_case(assemble(b))
        self.assertEqual(result['safe_disposition'], 'NO_QUALIFYING_EVIDENCE')


class StatusTests(ReaderAssertions):
    def test_34_exact_supported_literal(self):
        self.assertEqual(batch().observations[0]['literal_value'], 'Out')

    def test_35_unsupported_literal_preserved(self):
        s = 'FICTIONAL STATUS SENTINEL'
        self.assertEqual(batch(rows=[dict(FICTIONAL_ROW,Status=s)]).observations[0]['literal_value'],s)

    def test_36_absent_status(self):
        b = batch(rows=[row_without('Status')])
        self.assertEqual(b.observations, ())
        self.assertIn({'code':'STATUS_ABSENT','row_ordinal':1}, b.diagnostics)
        self.assertEqual(b.private_records[0]['optional_fields']['Status'].raw_presence, 'ABSENT')

    def test_37_to_39_missing_status_variants(self):
        for value, code in ((None,'NULL'), ('','EMPTY'), (' \t','WHITESPACE_ONLY')):
            with self.subTest(code=code):
                b = batch(rows=[dict(FICTIONAL_ROW,Status=value)])
                self.assertEqual(b.observations, ())
                self.assertIn({'code':'STATUS_'+code,'row_ordinal':1}, b.diagnostics)
                f = b.private_records[0]['optional_fields']['Status']
                self.assertEqual((f.raw_value,f.raw_presence), (value,code))
                self.assertEqual(assemble(b)['observations'], [])

    def test_missing_status_withholds_only_that_candidate(self):
        b = batch(rows=[FICTIONAL_ROW, dict(row_without('Status'),InjuryID=7002)])
        self.assertEqual(len(b.observations), 1)
        self.assertIn({'code':'STATUS_ABSENT','row_ordinal':2}, b.diagnostics)

    def test_40_wrong_status_type_blocks_whole_batch(self):
        for value in (1, True, [], {'FICTIONAL NESTED':'FICTIONAL SECRET'}):
            b = batch(rows=[FICTIONAL_ROW, dict(FICTIONAL_ROW,InjuryID=7002, Status=value)])
            self.assertEqual(b.observations, ())
            self.assertIn('STATUS_WRONG_TYPE', b.diagnostics)
            self.assembly_rejection('ASSEMBLY_BLOCKING_DIAGNOSTIC',b)

    def test_41_case_unchanged(self):
        self.assertEqual(batch(rows=[dict(FICTIONAL_ROW,Status='oUt')]).observations[0]['literal_value'],'oUt')

    def test_42_whitespace_unchanged(self):
        self.assertEqual(batch(rows=[dict(FICTIONAL_ROW,Status=' Out \t')]).observations[0]['literal_value'],' Out \t')

    def test_43_no_substitution_or_missing_state(self):
        for s in ('Out','Doubtful','Questionable','FICTIONAL OTHER',' out '):
            o = batch(rows=[dict(FICTIONAL_ROW,Status=s)]).observations[0]
            self.assertEqual(o['literal_value'], s)
            self.assertIsNone(o['missing_state'])
            self.assertNotIn('canonical_value', o)


class OptionalFieldsTests(ReaderAssertions):
    def test_44_absent_team(self):
        b = batch(rows=[row_without('Team')])
        self.assertIsNone(b.observations[0]['source_team'])
        self.assertEqual(b.private_records[0]['optional_fields']['Team'].raw_presence,'ABSENT')
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED', b)

    def test_45_null_team(self):
        b = batch(rows=[dict(FICTIONAL_ROW,Team=None)])
        self.assertIsNone(b.observations[0]['source_team'])
        self.assertEqual(b.private_records[0]['optional_fields']['Team'].raw_presence,'NULL')
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED',b)

    def test_46_valid_team(self):
        self.assertEqual(batch().observations[0]['source_team'],'FICTION-A')
        b = batch(rows=[dict(FICTIONAL_ROW,Team=' FICTION-A ')])
        self.assertEqual(b.observations[0]['source_team'],' FICTION-A ')
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED',b)

    def test_47_wrong_team(self):
        b = batch(rows=[dict(FICTIONAL_ROW,Team=2)])
        self.assertIn('FIELD_WRONG_TYPE',b.diagnostics)
        self.assertEqual(b.private_records[0]['optional_fields']['Team'].raw_presence,'WRONG_TYPE')
        self.assembly_rejection('ASSEMBLY_BLOCKING_DIAGNOSTIC',b)

    def test_48_updated_absent(self):
        self.assertIn('UPDATED_ABSENT',batch().diagnostics)

    def test_49_updated_null(self):
        self.assertIn('UPDATED_NULL',batch(rows=[dict(FICTIONAL_ROW,Updated=None)]).diagnostics)

    def test_50_updated_not_parsed(self):
        # Not a timestamp at all; must be retained verbatim, not parsed or used.
        s = '  FICTIONAL NOT A TIME  '
        b = batch(rows=[dict(FICTIONAL_ROW,Updated=s)])
        self.assertIn('UPDATED_PRESENT',b.diagnostics)
        self.assertEqual(b.private_records[0]['optional_fields']['Updated'].raw_value,s)
        self.assertIsNone(b.observations[0]['provider_updated_at'])
        self.assertNotIn(s,str(assemble(b)))

    def test_51_updated_wrong_type(self):
        b = batch(rows=[dict(FICTIONAL_ROW,Updated=42)])
        self.assertIn('UPDATED_WRONG_TYPE',b.diagnostics)
        self.assembly_rejection('ASSEMBLY_BLOCKING_DIAGNOSTIC',b)

    def test_52_notes_not_interpreted(self):
        note = 'FICTIONAL NOTES SENTINEL'
        b = batch(rows=[dict(FICTIONAL_ROW,InjuryNotes=note)])
        self.assertIn('UNEXPECTED_NOTES_PRESENT',b.diagnostics)
        self.assertEqual(b.private_records[0]['optional_fields']['InjuryNotes'].raw_value,note)
        self.assertEqual(b.observations, batch().observations)
        self.assertNotIn(note,str(assemble(b)))
        self.assertNotIn(note, repr(b))

    def test_53_and_54_bodypart_position_not_projected(self):
        b = batch(rows=[dict(FICTIONAL_ROW,BodyPart='FICTIONAL BODY',Position='FICTIONAL POSITION')])
        self.assertEqual(b.observations,batch().observations)
        self.assertTrue(all('description_component' not in o for o in b.observations))

    def test_all_optional_fields_presence_and_type(self):
        fields = {'Team':str,'Opponent':str,'TeamID':int,'OpponentID':int,'Status':str,
                  'Updated':str,'DeclaredInactive':bool,'BodyPart':str,'Position':str,'InjuryNotes':str}
        for key, expected in fields.items():
            good = {str:'  FICTIONAL VALUE  ',int:0,bool:False}[expected]
            wrong = 42 if expected is str else 'FICTIONAL WRONG'
            for raw, presence, valid in ((None,'NULL',True),('','EMPTY',expected is str),
                        (' \t','WHITESPACE_ONLY',expected is str),(good,'NONEMPTY',True),
                        (wrong,'WRONG_TYPE',False)):
                with self.subTest(key=key,presence=presence):
                    b = batch(rows=[dict(FICTIONAL_ROW,**{key:raw})])
                    f = b.private_records[0]['optional_fields'][key]
                    self.assertEqual((f.raw_presence,f.raw_value,f.type_valid),(presence,raw,valid))
                    if not valid:
                        self.assembly_rejection('ASSEMBLY_BLOCKING_DIAGNOSTIC',b)
            f = batch(rows=[row_without(key)]).private_records[0]['optional_fields'][key]
            self.assertEqual((f.raw_presence,f.raw_value,f.type_valid),('ABSENT',None,True))


class BatchTests(ReaderAssertions):
    def test_55_immutable_batch_recursively(self):
        b = batch(rows=[dict(FICTIONAL_ROW,Updated='FICTIONAL RAW',
                             InjuryNotes={'nested':['FICTIONAL WRONG TYPE']})])
        with self.assertRaises(FrozenInstanceError):
            b.complete = True
        with self.assertRaises(TypeError):
            b.scope['week'] = 8
        with self.assertRaises(TypeError):
            b.private_records[0]['optional_fields']['Status'] = None
        with self.assertRaises(FrozenInstanceError):
            b.private_records[0]['optional_fields']['Status'].raw_value = 'wrong'
        wrong = b.private_records[0]['optional_fields']['InjuryNotes'].raw_value
        with self.assertRaises(TypeError):
            wrong['nested'][0] = 'wrong'
        with self.assertRaises(TypeError):
            batch().observations[0]['literal_value'] = 'wrong'
        self.assertIs(type(batch().observations[0]),MappingProxyType)

    def test_56_complete_false(self):
        self.assertIs(batch().complete, False)

    def test_57_source_identity(self):
        b = batch()
        self.assertEqual(b.source_id,'SPORTSDATAIO/Injury.Status')
        self.assertEqual(b.endpoint,'injuries-week')
        self.assertEqual(b.scope_state,'VERIFIED')

    def test_58_namespace_and_exact_integer_identity(self):
        o = batch().observations[0]
        self.assertEqual(o['player_id_namespace'],'SPORTSDATAIO/PlayerID')
        self.assertIs(type(o['player_id']), int)
        self.assertIs(type(o['provider_record_id']), int)
        self.assertEqual((o['player_id'],o['provider_record_id']),(8001,7001))

    def test_59_updated_null(self):
        self.assertIsNone(batch(rows=[dict(FICTIONAL_ROW,Updated='FICTIONAL TIME')]).observations[0]['provider_updated_at'])

    def test_60_observed_for_date_null(self):
        self.assertIsNone(batch().observations[0]['observed_for_date'])

    def test_61_and_62_exact_shape_designation_only(self):
        b = batch(rows=[dict(FICTIONAL_ROW,Position='FICTIONAL POSITION',BodyPart='FICTIONAL BODY')])
        for o in b.observations:
            self.assertEqual(set(o),OBS_KEYS)
            self.assertEqual(o['field_type'],'designation')
            self.assertNotIn('description_component',o)
            self.assertNotIn('practice',o)
            self.assertEqual(o['snapshot_ref'],b.capture_ref)
            self.assertEqual(o['evidence_locator'],'row:1/field:Status')
            self.assertEqual(o['derivation_reference'],'reader:1/row:1/field:Status')
            self.assertNotIn(o['literal_value'],o['derivation_reference'])

    def test_63_determinism(self):
        a = inputs()
        self.assertEqual(reader.read_weekly_capture(*a),reader.read_weekly_capture(*a))

    def test_no_stdout_stderr_on_success_or_fixed_failure(self):
        sentinel = 'FICTIONAL PRIVATE SENTINEL'
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            b = batch(rows=[dict(FICTIONAL_ROW,Status=sentinel,Updated=sentinel,InjuryNotes=sentinel)])
            self.assertEqual(b.observations[0]['literal_value'],sentinel)
            self.rejection('JSON_MALFORMED',*inputs(weekly_bytes=('["'+sentinel).encode()))
        self.assertEqual(out.getvalue(),'')
        self.assertEqual(err.getvalue(),'')

    def test_fixed_diagnostics_do_not_identify_private_items(self):
        sentinel = 'FICTIONAL SECRET SENTINEL'
        b = batch(rows=[dict(FICTIONAL_ROW,Updated=sentinel,InjuryNotes=sentinel)])
        self.assertNotIn(sentinel,repr(b.diagnostics))
        self.assertNotIn('7001',repr(b.diagnostics))
        self.assertNotIn('2042',repr(b.diagnostics))
        self.rejection('JSON_MALFORMED',*inputs(weekly_bytes=('["'+sentinel).encode()))


class AssemblyTests(ReaderAssertions):
    def test_64_separate_single_batch(self):
        b = batch()
        self.assertNotIn('game',b.scope)
        case = assemble(b)
        self.assertEqual(len(case['snapshots']),1)
        self.assertEqual(case['snapshots'][0]['snapshot_id'],b.capture_ref)
        self.assertEqual(case['snapshots'][0]['captured_at'],b.received_at_utc)
        self.assertIs(case['snapshots'][0]['complete'],False)
        self.assertIs(case['snapshots'][0]['availability_by_capture'],True)

    def test_65_explicit_game_context(self):
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED',batch(),game={})
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED',batch(),game={k:v for k,v in GAME.items() if k!='associated_source_teams'})
        with self.assertRaises(TypeError):
            reader.assemble_fictional_case(batch(),cutoff=CUTOFF,evidence_policy=POLICY)

    def test_66_explicit_cutoff(self):
        self.assembly_rejection('ASSEMBLY_CUTOFF_INVALID',batch(),cutoff=None)
        self.assembly_rejection('ASSEMBLY_CUTOFF_INVALID',batch(),cutoff='2042-09-05T11:00:00')
        with self.assertRaises(TypeError):
            reader.assemble_fictional_case(batch(),game_context=GAME,evidence_policy=POLICY)

    def test_67_explicit_evidence_policy(self):
        for policy in ({}, None, {'availability_by_capture':1},
                       {'availability_by_capture':True,'comparable_complete_reports':True},
                       {'availability_by_capture':True,'unlisted_literals':{'designation':['Out']}}):
            self.assembly_rejection('ASSEMBLY_EVIDENCE_POLICY_INVALID',batch(),policy=policy)
        with self.assertRaises(TypeError):
            reader.assemble_fictional_case(batch(),game_context=GAME,cutoff=CUTOFF)

    def test_68_game_team_association_and_scope(self):
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED',batch(),game=dict(GAME,week=8))
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED',batch(),game=dict(GAME,competition='POST'))
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED',batch(),game=dict(GAME,associated_source_teams=['FICTION-B']))
        self.assembly_rejection('ASSEMBLY_GAME_UNSUPPORTED',batch(rows=[FICTIONAL_ROW,
            dict(FICTIONAL_ROW,InjuryID=7002,Team='FICTION-UNRELATED')]))

    def test_69_blocking_diagnostics_and_unverified_scope(self):
        self.assembly_rejection('ASSEMBLY_BLOCKING_DIAGNOSTIC',batch(rows=[dict(FICTIONAL_ROW,Status=3)]))
        self.assembly_rejection('ASSEMBLY_SCOPE_UNVERIFIED',replace(batch(),scope_state='UNKNOWN'))
        self.assembly_rejection('ASSEMBLY_SCOPE_UNVERIFIED',replace(batch(),complete=True))
        o = dict(batch().observations[0],description_component=('fictional',))
        self.assembly_rejection('ASSEMBLY_BLOCKING_DIAGNOSTIC',replace(batch(),observations=(o,)))
        o = dict(batch().observations[0],field_type='practice')
        self.assembly_rejection('ASSEMBLY_BLOCKING_DIAGNOSTIC',replace(batch(),observations=(o,)))

    def test_70_multiple_batches_refused(self):
        for b in ([batch(),batch()],(batch(),batch())):
            self.assembly_rejection('ASSEMBLY_SCOPE_UNVERIFIED',b)

    def test_71_neutral_shape_exact(self):
        c = assemble(batch())
        self.assertEqual(set(c),{'game','cutoff','snapshots','observations','evidence_policy'})
        self.assertEqual(set(c['game']),set(GAME)-{'associated_source_teams'})
        self.assertEqual(c['evidence_policy'], {'supplier_assigned_literals': {reader.SOURCE_ID: ('Probable',)}})
        self.assertNotIn('description_component',c['observations'][0])
        self.assertEqual(c['observations'][0]['field_type'],'designation')
        self.assertNotIn('source_team',c['observations'][0])
        self.assertIsNone(c['observations'][0]['displayed_name'])

    def test_76_unchanged_domain_supported_literal(self):
        b = batch()
        result = normalize_case(assemble(b))
        self.assertEqual(result['safe_disposition'],'SUPPORTED')
        self.assertEqual(result['supported_players'],[8001])
        self.assertEqual(result['values'][0]['literal_value'],'Out')
        self.assertEqual(result['values'][0]['normalized_value'],'Out')
        self.assertEqual(result['governing'][0]['observation_id'],b.observations[0]['observation_id'])
        self.assertFalse(result['human_review_required'])

    def test_77_unchanged_domain_unsupported_literal(self):
        s = 'FICTIONAL UNSUPPORTED'
        result = normalize_case(assemble(batch(rows=[dict(FICTIONAL_ROW,Status=s)])))
        self.assertEqual(result['values'][0]['literal_value'],s)
        self.assertIsNone(result['values'][0]['normalized_value'])
        self.assertIn('UNSUPPORTED_VALUE',result['review_reasons'])
        self.assertTrue(result['human_review_required'])

    def test_78_incomplete_no_disappearance(self):
        b = batch(rows=[FICTIONAL_ROW,dict(row_without('Status'),InjuryID=7002,PlayerID=8002)])
        c = assemble(b)
        self.assertFalse(c['snapshots'][0]['complete'])
        self.assertNotIn('comparable_complete_reports', c['evidence_policy'])
        result = normalize_case(c)
        self.assertEqual(result['supported_players'],[8001])
        self.assertNotIn('ABSENT_FROM_LATER_REPORT',[f['code'] for f in result['flags']])
        self.assertTrue(all(v['missing_state']!='UNLISTED' for v in result['values']))

    def test_eligibility_is_explicit_and_stage_a_owns_cutoff(self):
        b = batch()
        result = normalize_case(assemble(b,policy={'availability_by_capture':False}))
        self.assertEqual(result['safe_disposition'],'NO_QUALIFYING_EVIDENCE')
        self.assertIn('ELIGIBILITY_UNESTABLISHED',[f['code'] for f in result['flags']])
        post = normalize_case(assemble(b,cutoff='2042-09-01T09:00:00Z'))
        self.assertEqual(post['safe_disposition'],'NO_QUALIFYING_EVIDENCE')
        invalid = normalize_case(assemble(b,cutoff='2042-09-06T00:00:00Z'))
        self.assertEqual(invalid['safe_disposition'],'REJECTED_BEFORE_PLAYER_EVALUATION')


class CorrectionRound1Tests(ReaderAssertions):
    @staticmethod
    def assembled(b):
        return reader.assemble_fictional_case(b, game_context=GAME, cutoff=CUTOFF,
                                             evidence_policy=POLICY)

    @staticmethod
    def timed(receipt, *, start='2042-09-01T09:00:00Z'):
        w, d, t, td = inputs()
        return w, d, t, replace(td, request_started_at_utc=start,
                               response_received_at_utc=receipt)

    def test_missing_status_ordinals_exact(self):
        rows = [row_without('Status'), dict(FICTIONAL_ROW, InjuryID=7002, Status=None),
                dict(FICTIONAL_ROW, InjuryID=7003),
                dict(FICTIONAL_ROW, InjuryID=7004, Status=''),
                dict(FICTIONAL_ROW, InjuryID=7005, Status=' \t')]
        b = batch(rows=rows)
        actual = [dict(d) for d in b.diagnostics if isinstance(d, MappingProxyType)]
        self.assertEqual(actual, [dict(code='STATUS_ABSENT', row_ordinal=1),
            dict(code='STATUS_NULL', row_ordinal=2), dict(code='STATUS_EMPTY', row_ordinal=4),
            dict(code='STATUS_WHITESPACE_ONLY', row_ordinal=5)])
        for d in actual:
            self.assertEqual(set(d), {'code', 'row_ordinal'})
            self.assertIs(type(d['row_ordinal']), int)
        self.assertNotIn('7001', repr(actual))
        self.assertNotIn('8001', repr(actual))
        self.assertNotIn('Out', repr(actual))
        self.assertEqual(b.diagnostics, batch(rows=rows).diagnostics)
        with self.assertRaises(TypeError):
            b.diagnostics[0]['row_ordinal'] = 9
        case, meta = self.assembled(b)
        self.assertEqual(meta, {'withheld_status_row_count':4})
        self.assertNotIn('row_ordinal', b.observations[0])
        self.assertNotIn('row_ordinal', str(case))

    def test_count_one_zero_and_unrelated_diagnostics(self):
        for rows, count in (([FICTIONAL_ROW], 0), ([row_without('Status')], 1),
                            ([dict(FICTIONAL_ROW, Updated='FICTIONAL', InjuryNotes='FICTIONAL')], 0),
                            ([dict(row_without('Status'), Updated='FICTIONAL', InjuryNotes='FICTIONAL')], 1)):
            with self.subTest(count=count):
                case, meta = self.assembled(batch(rows=rows))
                self.assertEqual(meta, {'withheld_status_row_count':count})
                self.assertEqual(set(case), {'game','cutoff','snapshots','observations','evidence_policy'})
                self.assertNotIn('withheld_status_row_count', str(case))
                normalize_case(case)

    def test_count_distinct_even_duplicate_diagnostic(self):
        b = batch(rows=[row_without('Status')])
        diagnostic = b.diagnostics[0]
        self.assertEqual(self.assembled(replace(b, diagnostics=b.diagnostics+(diagnostic,)))[1],
                         {'withheld_status_row_count':1})

    def test_wrong_type_not_counted_and_blocks(self):
        b = batch(rows=[dict(FICTIONAL_ROW, Status=3)])
        self.assertIn('STATUS_WRONG_TYPE', b.diagnostics)
        self.assembly_rejection('ASSEMBLY_BLOCKING_DIAGNOSTIC', b)

    def test_earlier_receipt_whole_age(self):
        b = reader.read_weekly_capture(*self.timed('2042-09-01T09:59:15Z'))
        self.assertEqual(b.timeframe_dependency_age_seconds, 45)

    def test_equal_receipt_zero_age(self):
        b = reader.read_weekly_capture(*self.timed('2042-09-01T10:00:00Z'))
        self.assertEqual(b.timeframe_dependency_age_seconds, 0)

    def test_later_receipt_second_and_microsecond_no_batch(self):
        for stamp in ('2042-09-01T10:00:01Z', '2042-09-01T10:00:00.000001Z'):
            with self.subTest(stamp=stamp):
                self.rejection('TIMEFRAME_AFTER_WEEKLY_REQUEST', *self.timed(stamp))

    def test_offset_order_and_age(self):
        earlier = reader.read_weekly_capture(*self.timed('2042-09-01T11:59:45+02:00'))
        self.assertEqual(earlier.timeframe_dependency_age_seconds, 15)
        self.rejection('TIMEFRAME_AFTER_WEEKLY_REQUEST', *self.timed('2042-09-01T05:00:01-05:00'))
        equal = reader.read_weekly_capture(*self.timed('2042-09-01T05:00:00-05:00'))
        self.assertEqual(equal.timeframe_dependency_age_seconds, 0)

    def test_fractional_age(self):
        b = reader.read_weekly_capture(*self.timed('2042-09-01T09:59:14.2Z'))
        self.assertEqual(b.timeframe_dependency_age_seconds, 45)
        self.rejection('TIMEFRAME_AFTER_WEEKLY_REQUEST', *self.timed('2042-09-01T10:00:00.5Z'))

    def test_unsupported_submicrosecond_precision_not_rounded(self):
        self.rejection('TIMEFRAME_TIME_INVALID', *self.timed('2042-09-01T10:00:00.0000001Z'))

    def test_chronology_rejects_before_parse_no_fallback(self):
        w, d, t, td = self.timed('2042-09-01T10:00:01Z')
        from unittest.mock import patch
        with patch.object(reader, '_parse', side_effect=AssertionError('parse must not run')) as parse:
            self.rejection('TIMEFRAME_AFTER_WEEKLY_REQUEST', w, d, t, td)
            parse.assert_not_called()

    def test_age_immutable_and_not_passed_to_stage_a(self):
        first = reader.read_weekly_capture(*self.timed('2042-09-01T09:59:59Z'))
        old = reader.read_weekly_capture(*self.timed('2040-09-01T10:00:00Z', start='2040-09-01T09:00:00Z'))
        self.assertGreater(old.timeframe_dependency_age_seconds, 60_000_000)
        with self.assertRaises(FrozenInstanceError):
            old.timeframe_dependency_age_seconds = 0
        case1, meta1 = self.assembled(first)
        case2, meta2 = self.assembled(old)
        self.assertEqual(case1, case2)
        self.assertEqual(meta1, meta2)
        self.assertNotIn('timeframe_dependency_age_seconds', str(case2))
        self.assertEqual(normalize_case(case1), normalize_case(case2))


class BoundaryTests(unittest.TestCase):
    def test_72_accepted_rules_hash(self):
        self.assertEqual(hashlib.sha256((ROOT/'ripley/player_availability_domain.py').read_bytes()).hexdigest(),RULES_SHA)

    def test_79_to_82_provider_separation(self):
        domain = (ROOT/'ripley/player_availability_domain.py').read_text(encoding='utf-8')
        mapper = (ROOT/'ripley/nflverse_injury_adapter.py').read_text(encoding='utf-8')
        source = (ROOT/'ripley/sportsdataio_injury_reader.py').read_text(encoding='utf-8')
        self.assertNotIn('sportsdataio',domain.lower())
        self.assertNotIn('sportsdataio',mapper.lower())
        self.assertNotIn('nflverse',source.lower())
        for name in ('ApiSeason','ApiWeek','InjuryID','PlayerID','SeasonType','InjuryNotes','BodyPart','DeclaredInactive'):
            self.assertNotIn(name,domain)

    def test_83_and_84_reader_pure_imports_and_no_file_calls(self):
        src = (ROOT/'ripley/sportsdataio_injury_reader.py').read_text(encoding='utf-8')
        tree = ast.parse(src)
        imports = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imports.update(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom):
                imports.add(n.module)
        self.assertEqual(imports,{'collections.abc','dataclasses','datetime','hashlib','json','math','re','types'})
        self.assertFalse(any(isinstance(n,ast.Name) and n.id in {'open','exec','eval','__import__','normalize_case'} for n in ast.walk(tree)))
        self.assertFalse(any(isinstance(n,ast.Attribute) and n.attr in {'read_bytes','read_text','write_bytes','write_text','environ','getenv','urlopen','connect','system','Popen','normalize_case'} for n in ast.walk(tree)))
        self.assertNotIn('acceptance_comparator',src)
        self.assertNotIn('expected_answers',src)

    def test_85_fictional_inputs_only(self):
        # The production interface accepts supplied bytes; this test module creates
        # every capture in memory and never loads a provider response or key.
        self.assertEqual(FICTIONAL_ROW['Team'],'FICTION-A')
        self.assertEqual(descriptor(b'[]',weekly=True).capture_ref,'FICTION-WEEKLY')
        self.assertEqual(descriptor(b'[]',weekly=False).capture_ref,'FICTION-TIMEFRAME')
        self.assertTrue(GAME['game_id'].startswith('FICTION-'))


if __name__ == '__main__':
    unittest.main()
