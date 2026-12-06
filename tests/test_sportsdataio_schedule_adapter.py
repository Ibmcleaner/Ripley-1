"""Invented ScheduleBasic evidence only; exercise accepted reader and assembler."""
import ast
from dataclasses import replace, FrozenInstanceError
import hashlib
import json
from pathlib import Path
from types import MappingProxyType
import unittest

from ripley import sportsdataio_schedule_adapter as schedule
from ripley import sportsdataio_injury_reader as reader
from ripley.player_availability_domain import normalize_case
from test_sportsdataio_injury_reader import batch, inputs, FICTIONAL_ROW, CUTOFF, POLICY

ROOT = Path(__file__).resolve().parents[1]
GAME = dict(GameID=9100, Season=2042, SeasonType=1, Week=9, HomeTeamID=101,
            AwayTeamID=102, HomeTeam='FICTION-A', AwayTeam='FICTION-B',
            DateTimeUTC='2042-09-05T12:00:00Z', Canceled=False, Deleted=False)
OTHER = dict(GAME, GameID=9200, HomeTeamID=103, AwayTeamID=104,
             HomeTeam='FICTION-C', AwayTeam='FICTION-D')
EVALUATION = '2042-09-05T11:00:00Z'


def row(i=1, team='FICTION-A', tid=101, **kw):
    return dict(FICTIONAL_ROW, InjuryID=7000+i, PlayerID=8000+i, Team=team, TeamID=tid, **kw)


def encoded(rows):
    return json.dumps(rows).encode('utf-8')


def descriptor(body, **kw):
    d = schedule.ScheduleDescriptor('FICTION-SCHEDULE', schedule.ENDPOINT, len(body),
        hashlib.sha256(body).hexdigest(), '2042-09-01T08:00:00Z', '2042-09-01T08:01:00Z', '2042REG')
    return replace(d, **kw)


def snap(rows=None, **kw):
    body = encoded([GAME] if rows is None else rows)
    return schedule.read_schedule_capture(body, descriptor(body, **kw))


def resolve(rows=None, games=None, *, b=None, s=None, cutoff=CUTOFF, evaluation_at=EVALUATION):
    if b is None:
        b = batch(rows=[row()] if rows is None else rows)
    if s is None:
        s = snap(games)
    return schedule.resolve_batch_game(b, s, cutoff=cutoff, evaluation_at=evaluation_at)


class AuthenticationTests(unittest.TestCase):
    def test_valid_and_immutable(self):
        s = snap()
        self.assertEqual(s.records[0]['GameID'], 9100)
        with self.assertRaises(TypeError):
            s.records[0]['GameID'] = 2
        with self.assertRaises(FrozenInstanceError):
            s.descriptor.capture_ref = 'changed'

    def test_authentication_failures(self):
        body = encoded([GAME]); d = descriptor(body)
        for bad, desc in [(body+b' ',d),(body,replace(d, expected_sha256='0'*64)),
                (body,replace(d, endpoint='wrong')),(body,replace(d, capture_ref=' ')),
                (body,replace(d, expected_bytes=True))]:
            with self.subTest(desc=desc), self.assertRaisesRegex(schedule.ScheduleError, '^SCHEDULE_AUTHENTICATION_FAILED$'):
                schedule.read_schedule_capture(bad, desc)

    def test_descriptor_validation(self):
        for kw in [dict(requested_season='2042OTHER'),dict(request_started_at_utc='2042-09-01T09:00:00Z'),
                   dict(response_received_at_utc='2042-09-01T08:01:00'),
                   dict(response_received_at_utc='2042-09-01T08:01:00.0000001Z'),
                   dict(response_received_at_utc='2042-09-01T08:01:00+00:99')]:
            with self.subTest(kw=kw), self.assertRaisesRegex(schedule.ScheduleError,'^SCHEDULE_DESCRIPTOR_INVALID$'):
                snap(**kw)
        self.assertEqual(snap(response_received_at_utc='2042-09-01T03:01:00-05:00').records[0]['GameID'],9100)

    def test_strict_json(self):
        for body, code in [(b'{"x":1,"x":2}', 'DUPLICATE_JSON_MEMBER'),(b'[{"x":{"a":1,"a":2}}]','DUPLICATE_JSON_MEMBER'),
                           (b'\xff','SCHEDULE_STRUCTURE_INVALID'),(b'[','SCHEDULE_STRUCTURE_INVALID'),
                           (b'{}','SCHEDULE_STRUCTURE_INVALID'),(b'[NaN]','SCHEDULE_STRUCTURE_INVALID'),
                           (b'[1e999]','SCHEDULE_STRUCTURE_INVALID')]:
            with self.subTest(body=body), self.assertRaisesRegex(schedule.ScheduleError,'^'+code+'$'):
                schedule.read_schedule_capture(body,descriptor(body))

    def test_strict_types_and_duplicate_game(self):
        for k in ('GameID','Season','SeasonType','Week','HomeTeamID','AwayTeamID'):
            for val in (True,1.0,'1',None):
                with self.subTest(k=k,val=val), self.assertRaisesRegex(schedule.ScheduleError,'^SCHEDULE_STRUCTURE_INVALID$'):
                    snap([dict(GAME,**{k:val})])
        for changes in (dict(HomeTeam=' '),dict(AwayTeam='FICTION-A'),dict(AwayTeamID=101),dict(Canceled=1),dict(Deleted=None)):
            with self.subTest(changes=changes), self.assertRaisesRegex(schedule.ScheduleError,'^SCHEDULE_STRUCTURE_INVALID$'):
                snap([dict(GAME,**changes)])
        with self.assertRaisesRegex(schedule.ScheduleError,'^DUPLICATE_GAME_ID$'):
            snap([GAME,GAME])

    def test_optional_fields_preserved_without_semantics(self):
        g=dict(GAME,Status='FICTIONAL STATUS',LastUpdated='FICTIONAL UPDATE',
               RescheduledGameID=9101,RescheduledFromGameID=9099)
        s=snap([g])
        for key in ('Status','LastUpdated','RescheduledGameID','RescheduledFromGameID'):
            self.assertEqual(s.records[0][key],g[key])
        self.assertTrue(resolve(s=s).assembly_eligible)
        with self.assertRaisesRegex(schedule.ScheduleError,'^SCHEDULE_STRUCTURE_INVALID$'):
            snap([dict(GAME,RescheduledGameID=True)])

    def test_schedule_scope(self):
        for changes in (dict(Season=2043),dict(SeasonType=3),dict(SeasonType=8)):
            with self.subTest(changes=changes), self.assertRaisesRegex(schedule.ScheduleError,'^GAME_SCOPE_MISMATCH$'):
                snap([dict(GAME,**changes)])
        self.assertEqual(resolve(games=[dict(GAME,Week=10)]).association_state,'NONE')
        self.assertEqual(resolve(s=snap([dict(GAME,SeasonType=3)],requested_season='2042POST')).diagnostics,('GAME_SCOPE_MISMATCH',))


class AssociationTests(unittest.TestCase):
    def assert_state(self,result,state,code=None):
        self.assertEqual(result.association_state,state)
        self.assertFalse(result.assembly_eligible)
        self.assertIsNone(result.game_context)
        if code:
            self.assertIn(code,result.diagnostics)

    def test_unique_either_or_both(self):
        for rows in ([row()],[row(team='FICTION-B',tid=102)],
                     [row(),row(2,team='FICTION-B',tid=102)]):
            with self.subTest(rows=rows):
                result=resolve(rows)
                self.assertEqual(result.association_state,'UNIQUE')
                self.assertTrue(result.assembly_eligible)
                self.assertEqual(set(result.game_context['associated_source_teams']),{r['Team'] for r in rows})

    def test_none_unknown_bye_and_no_name_fallback(self):
        for rows,games in (([row(tid=999)],[GAME]),([row()],[]),([row()],[OTHER]),([row()],[dict(GAME,Week=8)])):
            self.assert_state(resolve(rows,games),'NONE','GAME_NOT_FOUND')

    def test_missing_team_id(self):
        for r in (row(tid=None),{k:v for k,v in row().items() if k!='TeamID'}):
            self.assert_state(resolve([r]),'INVALID','TEAM_ID_MISSING')

    def test_wrong_team_id_type(self):
        for tid in (True,101.0,'101'):
            self.assert_state(resolve([row(tid=tid)]),'INVALID','TEAM_ID_INVALID')

    def test_missing_key(self):
        for key in (None,'',' '):
            self.assert_state(resolve([row(team=key)]),'INVALID','TEAM_KEY_MISSING')
        self.assert_state(resolve([{k:v for k,v in row().items() if k!='Team'}]),'INVALID','TEAM_KEY_MISSING')

    def test_key_id_conflict(self):
        for team in ('FICTION-B','fiction-a','FICTION-A '):
            self.assert_state(resolve([row(team=team)]),'INVALID','TEAM_ID_KEY_MISMATCH')

    def test_multiple_candidates(self):
        second=dict(OTHER,HomeTeamID=101,HomeTeam='FICTION-A')
        for games in ([GAME,second],[second,GAME]):
            self.assert_state(resolve(games=games),'AMBIGUOUS','GAME_ASSOCIATION_AMBIGUOUS')

    def test_conflicting_schedule_team_identity(self):
        for second in (dict(OTHER,HomeTeamID=101),dict(OTHER,HomeTeam='FICTION-A')):
            self.assert_state(resolve(games=[GAME,second]),'INVALID','TEAM_ID_KEY_MISMATCH')

    def test_spanning_games(self):
        self.assert_state(resolve([row(),row(2,team='FICTION-C',tid=103)],[GAME,OTHER]),
                          'INVALID','BATCH_SPANS_MULTIPLE_GAMES')

    def test_withheld_other_game_refused(self):
        r=row(2,team='FICTION-C',tid=103); r['Status']=None
        self.assert_state(resolve([row(),r],[GAME,OTHER]),'INVALID','BATCH_SPANS_MULTIPLE_GAMES')

    def test_withheld_same_game_preserved(self):
        rows=[row(),row(2,team='FICTION-B',tid=102)]
        rows[1]['Status']=None
        b=batch(rows=rows); result=resolve(b=b)
        self.assertTrue(result.assembly_eligible)
        case,meta=reader.assemble_fictional_case(b,game_context=result.game_context,cutoff=CUTOFF,evidence_policy=POLICY)
        self.assertEqual(meta,{'withheld_status_row_count':1})
        self.assertEqual(len(case['observations']),1)
        self.assertEqual(len(result.provenance['weekly_record_linkage']),2)

    def test_empty_and_all_withheld(self):
        self.assert_state(resolve([]),'NONE','GAME_NOT_FOUND')
        r=row(); r['Status']=' '
        self.assert_state(resolve([r]),'UNIQUE','NO_DESIGNATION_OBSERVATIONS')

    def test_private_record_linkage_mismatch(self):
        b=batch(rows=[row()]); o=b.observations[0]
        for k,value in [('provider_record_id',999),('player_id',999),('source_team','FICTION-B'),
                        ('evidence_locator','row:2/field:Status'),('snapshot_ref','other'),('literal_value','invented'),('raw_presence','NULL'),
                        ('observed_for_date','invented'),('derivation_reference','invented'),('description_component','invented')]:
            with self.subTest(k=k):
                changed=replace(b,observations=(MappingProxyType(dict(o,**{k:value})),))
                self.assert_state(resolve(b=changed),'INVALID','BATCH_LINK_INVALID')
        self.assert_state(resolve(b=replace(b,observations=())),'INVALID','BATCH_LINK_INVALID')

    def test_no_filter_mutation_and_determinism(self):
        b=batch(rows=[row(),row(2,team='FICTION-B',tid=102)]); s=snap()
        records, observations, diagnostics=b.private_records,b.observations,b.diagnostics
        first=resolve(b=b,s=s); second=resolve(b=b,s=s)
        self.assertEqual(first,second)
        w,d,t,td=inputs(rows=[row(2,team='FICTION-B',tid=102),row()])
        reversed_batch=reader.read_weekly_capture(w,replace(d,capture_ref='FICTION-REORDERED'),t,td)
        self.assertEqual(first.game_context,resolve(b=reversed_batch,s=s).game_context)
        self.assertIs(b.private_records,records); self.assertIs(b.observations,observations); self.assertIs(b.diagnostics,diagnostics)
        with self.assertRaises(TypeError):
            first.game_context['clubs']=()
        with self.assertRaises(TypeError):
            first.provenance['game_id']=0

    def test_blocking_diagnostics_and_scope(self):
        b=batch(rows=[row()])
        for bad in (replace(b,complete=True),replace(b,scope_state='UNKNOWN'),replace(b,diagnostics=('FIELD_WRONG_TYPE',))):
            self.assert_state(resolve(b=bad),'INVALID')
        r=row(); r['Status']=1
        self.assert_state(resolve([r]),'INVALID','BATCH_BLOCKING_DIAGNOSTIC')


class EligibilityTests(unittest.TestCase):
    assert_state = AssociationTests.assert_state
    def test_valid_utc_and_offsetless(self):
        for literal in ('2042-09-05T12:00:00Z','2042-09-05T12:00:00+00:00','2042-09-05T12:00:00'):
            s=snap([dict(GAME,DateTimeUTC=literal)])
            self.assertEqual(s.records[0]['kickoff_literal'],literal)
            self.assertEqual(resolve(s=s).game_context['scheduled_kickoff'],'2042-09-05T12:00:00+00:00')

    def test_missing_null_kickoff(self):
        for g in (dict(GAME,DateTimeUTC=None),{k:v for k,v in GAME.items() if k!='DateTimeUTC'}):
            self.assert_state(resolve(games=[g]),'UNIQUE','KICKOFF_MISSING')

    def test_invalid_kickoff(self):
        for val in ('2042-09-05T12:00:00-04:00','not-time','2042-02-30T12:00:00Z',True,'2042-09-05T12:00:00.0000001Z','2042-09-05T12:00:00+00:99','2042-09-05T12:00:00-00:00'):
            self.assert_state(resolve(games=[dict(GAME,DateTimeUTC=val)]),'UNIQUE','KICKOFF_INVALID')

    def test_cancel_and_delete(self):
        for key,code in [('Canceled','GAME_CANCELED'),('Deleted','GAME_DELETED')]:
            r=resolve(games=[dict(GAME,**{key:True})]); self.assert_state(r,'UNIQUE',code)
            self.assertEqual(r.provenance['game_id'],9100)

    def test_cutoff_and_evaluation(self):
        late=snap(response_received_at_utc='2042-09-05T11:01:00Z')
        self.assert_state(resolve(s=late),'UNIQUE','SCHEDULE_AFTER_CUTOFF')
        self.assertTrue(resolve(evaluation_at='2042-09-05T11:59:59.999999Z').assembly_eligible)
        self.assertTrue(resolve(cutoff='2042-09-01T03:01:00-05:00').assembly_eligible)
        for t in ('2042-09-05T12:00:00Z','2042-09-05T08:00:00-04:00','2042-09-05T12:00:01Z'):
            self.assert_state(resolve(evaluation_at=t),'UNIQUE','SCHEDULED_KICKOFF_ELAPSED')
        self.assert_state(resolve(evaluation_at='2042-09-01T08:00:00Z'),'UNIQUE','SCHEDULE_AFTER_EVALUATION')
        self.assert_state(resolve(cutoff='not-time'),'UNIQUE','ASSEMBLY_TIME_INVALID')


class ComparisonTests(unittest.TestCase):
    def test_unchanged_and_changed(self):
        earlier=snap()
        for time,code in [('2042-09-05T12:00:00','KICKOFF_UNCHANGED'),('2042-09-05T13:00:00Z','KICKOFF_CHANGED')]:
            later=snap([dict(GAME,DateTimeUTC=time)],capture_ref='FICTION-LATER',response_received_at_utc='2042-09-02T08:01:00Z')
            result=schedule.compare_schedule_game(earlier,later,game_id=9100)
            self.assertEqual(result['code'],code)
            self.assertEqual(result['earlier']['kickoff_literal'],GAME['DateTimeUTC'])
            self.assertEqual(result['later']['kickoff_literal'],time)
            self.assertEqual(resolve(s=earlier).game_context['scheduled_kickoff'],'2042-09-05T12:00:00+00:00')

    def test_replacement_not_equated(self):
        earlier=snap([dict(GAME,RescheduledGameID=9200)])
        later=snap([dict(GAME,GameID=9200,RescheduledFromGameID=9100)],capture_ref='FICTION-LATER')
        result=schedule.compare_schedule_game(earlier,later,game_id=9100)
        self.assertEqual(result['code'],'GAME_NOT_FOUND')
        self.assertEqual(result['earlier']['RescheduledGameID'],9200)
        self.assertIsNone(result['later'])
        self.assertEqual(later.records[0]['RescheduledFromGameID'],9100)

    def test_comparison_order_and_unusable(self):
        earlier=snap(); later=snap([dict(GAME,DateTimeUTC=None)],capture_ref='FICTION-LATER',response_received_at_utc='2042-09-02T08:01:00Z')
        self.assertEqual(schedule.compare_schedule_game(earlier,later,game_id=9100)['code'],'KICKOFF_UNVERIFIABLE')
        with self.assertRaisesRegex(schedule.ScheduleError,'^SCHEDULE_COMPARISON_INVALID$'):
            schedule.compare_schedule_game(later,earlier,game_id=9100)


class IntegrationTests(unittest.TestCase):
    def test_existing_assembler_and_domain(self):
        b=batch(rows=[row()]); r=resolve(b=b)
        self.assertEqual(set(r.game_context),{'game_id','clubs','scheduled_kickoff','season','week','competition','associated_source_teams'})
        case,meta=reader.assemble_fictional_case(b,game_context=r.game_context,cutoff=CUTOFF,evidence_policy=POLICY)
        self.assertEqual(set(case),{'game','cutoff','snapshots','observations','evidence_policy'})
        self.assertEqual(meta,{'withheld_status_row_count':0})
        self.assertFalse(case['snapshots'][0]['complete'])
        self.assertNotIn('provenance',case)
        explicit=dict(game_id='SPORTSDATAIO/GameID:9100',clubs=('FICTION-A','FICTION-B'),scheduled_kickoff='2042-09-05T12:00:00+00:00',season=2042,week=9,competition='REG',associated_source_teams=('FICTION-A',))
        expected,_=reader.assemble_fictional_case(b,game_context=explicit,cutoff=CUTOFF,evidence_policy=POLICY)
        self.assertEqual(case,expected)
        result=normalize_case(case)
        self.assertEqual(result,normalize_case(expected))
        self.assertEqual(result['safe_disposition'],'SUPPORTED')
        self.assertEqual(result['governing'][0]['observation_id'],b.observations[0]['observation_id'])
        self.assertEqual(result['values'][0]['literal_value'],'Out')

    def test_fixed_diagnostics_no_private_literals(self):
        sentinel='FICTIONAL-PRIVATE-SENTINEL'
        self.assertEqual(resolve([row(team=sentinel)]).diagnostics,('TEAM_ID_KEY_MISMATCH',))
        self.assertEqual(resolve(games=[dict(GAME,DateTimeUTC=sentinel)]).diagnostics,('KICKOFF_INVALID',))
        with self.assertRaisesRegex(schedule.ScheduleError,'^SCHEDULE_STRUCTURE_INVALID$'):
            snap([dict(GAME,GameID=sentinel)])

    def test_source_neutrality_and_hashes(self):
        path=ROOT/'ripley/sportsdataio_schedule_adapter.py'
        tree=ast.parse(path.read_text(encoding='utf-8'))
        imports={n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)} | {a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names}
        self.assertEqual(imports,{'collections.abc','dataclasses','datetime','hashlib','json','math','re','types'})
        for name,expected in [('sportsdataio_injury_reader.py','610f5f702b554272d8d9e15be9d4e2dfadd63901c6075aed28fec248ba9ed555'),('player_availability_domain.py','f29b9426e695d9460324ffec91f1063d31f6b08e01844bff334564a7bffc3b0b')]:
            self.assertEqual(hashlib.sha256((ROOT/'ripley'/name).read_bytes()).hexdigest(),expected)
        self.assertNotIn('sportsdataio', (ROOT/'ripley/player_availability_domain.py').read_text().lower())
        self.assertNotIn('sportsdataio_schedule_adapter',(ROOT/'ripley/sportsdataio_injury_reader.py').read_text())


class ByeRowTests(unittest.TestCase):
    BYE = dict(GAME, GameID=None, HomeTeamID=105, HomeTeam='FICTION-E',
               AwayTeamID=None, AwayTeam='FICTION-BYE-PLACEHOLDER',
               Canceled=None, Status=None, DateTimeUTC=None)
    assert_state = AssociationTests.assert_state

    def test_games_and_byes_are_separate_and_counted(self):
        s = snap([GAME, self.BYE, OTHER, dict(self.BYE, Week=10)])
        self.assertEqual(s.game_count, 2)
        self.assertEqual(s.bye_count, 2)
        self.assertEqual([g['GameID'] for g in s.records], [9100, 9200])
        self.assertEqual([b['GameID'] for b in s.bye_records], [None, None])
        self.assertEqual([b['row_ordinal'] for b in s.bye_records], [2, 4])
        self.assertNotIn('kickoff', s.bye_records[0])
        self.assertNotIn('kickoff_state', s.bye_records[0])
        with self.assertRaises(TypeError):
            s.bye_records[0]['HomeTeamID'] = 999
        with self.assertRaises(FrozenInstanceError):
            s.bye_records = ()
        self.assertEqual((snap([]).game_count, snap([]).bye_count), (0, 0))
        self.assertEqual((snap().game_count, snap().bye_count), (1, 0))

    def test_each_required_null_is_present_and_null(self):
        for field in ('AwayTeamID', 'Canceled', 'Status', 'DateTimeUTC'):
            for bad in (0, False, 'FICTION-BAD', True, {}):
                with self.subTest(field=field, bad=bad), self.assertRaisesRegex(
                        schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                    snap([GAME, dict(self.BYE, **{field: bad})])
            missing = {k: v for k, v in self.BYE.items() if k != field}
            with self.subTest(field=field, missing=True), self.assertRaisesRegex(
                    schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                snap([GAME, missing])

    def test_each_required_bye_integer_is_exact(self):
        for field in ('Season', 'SeasonType', 'Week', 'HomeTeamID'):
            for bad in (None, True, False, 1.0, '1', []):
                with self.subTest(field=field, bad=bad), self.assertRaisesRegex(
                        schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                    snap([GAME, dict(self.BYE, **{field: bad})])
            missing = {k: v for k, v in self.BYE.items() if k != field}
            with self.subTest(field=field, missing=True), self.assertRaisesRegex(
                    schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                snap([GAME, missing])

    def test_bye_text_fields_required_nonblank(self):
        for field in ('HomeTeam', 'AwayTeam'):
            for bad in (None, '', '  \t', 1, False, []):
                with self.subTest(field=field, bad=bad), self.assertRaisesRegex(
                        schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                    snap([GAME, dict(self.BYE, **{field: bad})])
            missing = {k: v for k, v in self.BYE.items() if k != field}
            with self.subTest(field=field, missing=True), self.assertRaisesRegex(
                    schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                snap([GAME, missing])

    def test_deleted_boolean_and_explicit_gameid_required(self):
        for bad in (None, 0, 1, 'false', []):
            with self.subTest(bad=bad), self.assertRaisesRegex(
                    schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                snap([GAME, dict(self.BYE, Deleted=bad)])
        for field in ('Deleted', 'GameID'):
            with self.subTest(field=field), self.assertRaisesRegex(
                    schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                snap([GAME, {k: v for k, v in self.BYE.items() if k != field}])
        self.assertEqual(snap([dict(self.BYE, Deleted=True)]).bye_count, 1)

    def test_integer_game_rules_never_loosened(self):
        for field in ('AwayTeamID', 'Canceled'):
            with self.subTest(field=field), self.assertRaisesRegex(
                    schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
                snap([self.BYE, dict(GAME, **{field: None})])
        s = snap([self.BYE, dict(GAME, DateTimeUTC=None)])
        self.assertEqual((s.game_count, s.bye_count), (1, 1))
        self.assertEqual(s.records[0]['kickoff_state'], 'KICKOFF_MISSING')
        self.assert_state(resolve(s=s), 'UNIQUE', 'KICKOFF_MISSING')

    def test_duplicate_bye_identity_not_duplicate_gameid(self):
        for other in (self.BYE, dict(self.BYE, AwayTeam='FICTION-OTHER-PLACEHOLDER'),
                      dict(self.BYE, HomeTeam='FICTION-OTHER-KEY')):
            with self.subTest(other=other), self.assertRaisesRegex(
                    schedule.ScheduleError, '^DUPLICATE_BYE_ROW$'):
                snap([GAME, self.BYE, other])
        self.assertEqual(snap([self.BYE, dict(self.BYE, Week=10)]).bye_count, 2)
        self.assertEqual(snap([self.BYE, dict(self.BYE, HomeTeamID=106, HomeTeam='FICTION-F')]).bye_count, 2)

    def test_bye_scope_is_request_scope(self):
        for changes in (dict(Season=2043), dict(SeasonType=3), dict(SeasonType=8)):
            with self.subTest(changes=changes), self.assertRaisesRegex(
                    schedule.ScheduleError, '^GAME_SCOPE_MISMATCH$'):
                snap([GAME, dict(self.BYE, **changes)])
        s = snap([dict(self.BYE, SeasonType=3)], requested_season='2042POST')
        self.assert_state(resolve([row(team='FICTION-E', tid=105)], s=s), 'INVALID', 'GAME_SCOPE_MISMATCH')
        self.assert_state(resolve([row(team='FICTION-E', tid=105)], [dict(self.BYE, Week=10)]),
                          'NONE', 'GAME_NOT_FOUND')

    def test_bye_id_only_and_exact_home_key(self):
        s = snap([GAME, self.BYE])
        b = resolve([row(team='FICTION-E', tid=105)], s=s)
        self.assert_state(b, 'NONE', 'TEAM_ON_BYE')
        self.assertEqual(b.diagnostics, ('TEAM_ON_BYE',))
        self.assertIsNone(b.provenance)
        self.assert_state(resolve([row(team='FICTION-E', tid=999)], s=s), 'NONE', 'GAME_NOT_FOUND')
        self.assert_state(resolve([row(team='FICTION-BYE-PLACEHOLDER', tid=105)], s=s),
                          'INVALID', 'TEAM_ID_KEY_MISMATCH')
        # The AwayTeam placeholder may happen to equal HomeTeam. It is not identity.
        self.assert_state(resolve([row(team='FICTION-E', tid=105)],
                                  [dict(self.BYE, AwayTeam='FICTION-E')]), 'NONE', 'TEAM_ON_BYE')
        self.assert_state(resolve([row(team='FICTION-E', tid=105)],
                                  [dict(self.BYE, Deleted=True)]), 'NONE', 'TEAM_ON_BYE')

    def test_mixed_batch_not_filtered_and_both_no_game_codes(self):
        s = snap([GAME, self.BYE])
        rows = [row(), row(2, team='FICTION-E', tid=105)]
        rows[1]['Status'] = None
        b = batch(rows=rows)
        original = (b.private_records, b.observations, b.diagnostics)
        self.assert_state(resolve(b=b, s=s), 'NONE', 'TEAM_ON_BYE')
        for actual, previous in zip((b.private_records, b.observations, b.diagnostics), original):
            self.assertIs(actual, previous)
        r = resolve([row(team='FICTION-E', tid=105), row(2, team='FICTION-Z', tid=999)], s=s)
        self.assert_state(r, 'NONE', 'TEAM_ON_BYE')
        self.assertEqual(r.diagnostics, ('TEAM_ON_BYE', 'GAME_NOT_FOUND'))

    def test_contradictory_game_and_bye_fails_closed(self):
        conflicting = dict(self.BYE, HomeTeamID=101, HomeTeam='FICTION-A')
        for rows in ([GAME, conflicting], [conflicting, GAME]):
            self.assert_state(resolve(games=rows), 'INVALID', 'TEAM_GAME_BYE_CONFLICT')
        self.assert_state(resolve(games=[GAME, dict(conflicting, HomeTeam='FICTION-WRONG')]),
                          'INVALID', 'TEAM_ID_KEY_MISMATCH')

    def test_byes_not_compared_and_game_association_unchanged(self):
        s = snap([GAME, self.BYE])
        with_bye, game_only = resolve(s=s), resolve(s=snap([GAME]))
        self.assertEqual(with_bye.game_context, game_only.game_context)
        self.assertEqual(with_bye.diagnostics, game_only.diagnostics)
        self.assertEqual(with_bye.association_state, game_only.association_state)
        self.assertEqual(with_bye.assembly_eligible, game_only.assembly_eligible)
        self.assertNotEqual(with_bye.provenance['schedule_sha256'], game_only.provenance['schedule_sha256'])
        self.assertEqual({k:v for k,v in with_bye.provenance.items() if k != 'schedule_sha256'},
                         {k:v for k,v in game_only.provenance.items() if k != 'schedule_sha256'})
        earlier = snap([self.BYE]); later = snap([dict(self.BYE, AwayTeam='FICTION-CHANGED')],
                                                capture_ref='FICTION-LATER')
        compared = schedule.compare_schedule_game(earlier, later, game_id=105)
        self.assertEqual(compared['code'], 'GAME_NOT_FOUND')
        self.assertIsNone(compared['earlier']); self.assertIsNone(compared['later'])
        with self.assertRaisesRegex(schedule.ScheduleError, '^SCHEDULE_STRUCTURE_INVALID$'):
            schedule.compare_schedule_game(earlier, later, game_id=None)
        g_later = snap([GAME, self.BYE], capture_ref='FICTION-LATER')
        self.assertEqual(schedule.compare_schedule_game(s, g_later, game_id=9100)['code'],
                         'KICKOFF_UNCHANGED')

    def test_bye_determinism(self):
        rows = [self.BYE, GAME]
        first, second = snap(rows), snap(rows)
        self.assertEqual(first, second)
        b = batch(rows=[row(team='FICTION-E', tid=105)])
        self.assertEqual(resolve(b=b, s=first), resolve(b=b, s=second))
        self.assertEqual(resolve(b=b, s=snap([GAME, self.BYE])), resolve(b=b, s=first))


if __name__=='__main__':
    unittest.main()
