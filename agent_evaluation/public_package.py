"""One reviewed archive, one schedule-backed game, one atomic private package."""
from calendar import Calendar, SUNDAY
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from ripley.agent_loop import link, resolve
from ripley.capture import capture_file, DEFAULT_MAX_BYTES
from ripley.core import (MAX_CAPTURE_REFERENCES, canonical_json, content_hash,
                         decode_protocol_object)
from ripley.datasets import create_source_dataset, verify_source_dataset
from ripley.grounding import MAX_ARTIFACT_BYTES, _capture_evidence
from ripley.storage import SQLiteLedger
from .agent_budget import Refused

HEADER = ('season,season_type,game_type,team,week,gsis_id,position,full_name,first_name,last_name,'
          'report_primary_injury,report_secondary_injury,report_status,practice_primary_injury,'
          'practice_secondary_injury,practice_status').split(',')
IDENTITY = 'game_id season game_type week gameday weekday gametime away_team home_team'.split()
COPY_KEYS = set('kind title drive_id bytes sha256 retrieval_declared_central retrieval_utc '
                'retrieval_basis storage_created_utc'.split())
MANIFEST = 'copies_manifest.json'
LIMIT = 256 * 1024 * 1024


def digest(raw):
    return sha256(raw).hexdigest()


def local_time(literal, zone):
    """US rules limited to this season's calendar years. Reject folds and gaps."""
    try:
        stamp = datetime.strptime(literal, '%Y-%m-%dT%H:%M')
        if (stamp.year not in (2026, 2027) or stamp.isoformat(timespec='minutes') != literal
                or zone not in ('CT', 'ET')):
            raise ValueError
        def sunday(month, n):
            days = [week[SUNDAY] for week in Calendar().monthdayscalendar(stamp.year, month) if week[SUNDAY]]
            return datetime(stamp.year, month, days[n-1], 2)
        spring, fall = sunday(3, 2), sunday(11, 1)
        if spring <= stamp < spring + timedelta(hours=1) or fall - timedelta(hours=1) <= stamp < fall:
            raise ValueError
        west = (6 if zone == 'CT' else 5) - int(spring <= stamp < fall)
        return (stamp + timedelta(hours=west)).replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        raise Refused('KICKOFF_INVALID' if zone == 'ET' else 'RETRIEVAL_TIME_INVALID') from None


def utc(value):
    if not isinstance(value, str) or not value.endswith('Z'):
        raise Refused('MANIFEST_INVALID')
    return datetime.fromisoformat(value[:-1] + "+00:00")


def _copy_time(member):
    if (not isinstance(member, dict) or set(member) != COPY_KEYS or
            member['kind'] not in ('injuries', 'schedule') or
            member['retrieval_basis'] != 'COPY_TASK_TITLE' or
            type(member['bytes']) is not int or not 0 < member['bytes'] <= DEFAULT_MAX_BYTES or
            not all(isinstance(v, str) and v for k, v in member.items() if k != 'bytes')):
        raise Refused('MANIFEST_INVALID')
    utc(member['storage_created_utc'])
    stamp = member['retrieval_declared_central']
    when = local_time(stamp, 'CT')
    prefix = 'injuries_2026' if member['kind'] == 'injuries' else 'schedule_games'
    expected = prefix + '_copy_' + stamp.replace('T', '_').replace(':', '') + 'CT.csv'
    if member['title'] != expected or member['retrieval_utc'] != when.strftime('%Y-%m-%dT%H:%MZ'):
        raise Refused('RETRIEVAL_TIME_INVALID')
    return when


def _read_archive(path, pin):
    with ZipFile(path) as archive:
        files = {}
        total = 0
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            name = PurePosixPath(entry.filename).name
            total += entry.file_size
            if entry.file_size > DEFAULT_MAX_BYTES or total > LIMIT:
                raise Refused('SIZE_LIMIT_EXCEEDED')
            files.setdefault(name, []).append(entry)

        def read_once(name):
            entries = files.pop(name)
            if len(entries) != 1:
                raise Refused('DUPLICATE_MEMBER')
            return archive.read(entries[0])

        if MANIFEST not in files:
            raise Refused('MANIFEST_MISSING')
        data = read_once(MANIFEST)
        if digest(data) != pin:
            raise Refused('MANIFEST_MISMATCH')
        manifest = decode_protocol_object(data)
        if (set(manifest) != {'schema', 'generated_utc', 'members'} or
                manifest['schema'] != 'ripley-public-copy-manifest/v1' or
                not isinstance(manifest['members'], list)):
            raise Refused('MANIFEST_INVALID')
        utc(manifest['generated_utc'])
        ids, names, members = set(), set(), []
        for member in manifest['members']:
            when = _copy_time(member)
            name = member['title']
            if member['drive_id'] in ids or name in names:
                raise Refused('DUPLICATE_MEMBER')
            ids.add(member['drive_id'])
            names.add(name)
            if name not in files:
                raise Refused('MEMBER_MISSING')
            raw = read_once(name)
            if len(raw) != member['bytes'] or digest(raw) != member['sha256']:
                raise Refused('MEMBER_MISMATCH')
            members.append((when, member, raw))
        # Only inspect directory metadata for extras. Never open their contents.
        return sorted(members, key=lambda x: x[0]), sum(map(len, files.values()))


def _rows(raw, schedule=False):
    """Return logical record number and exact bytes, including quoted newlines."""
    lines = io.BytesIO(raw).readlines()
    reader = csv.reader((line.decode('utf-8') for line in lines), strict=True)
    header = next(reader, [])
    if ((schedule and any(header.count(k) != 1 for k in IDENTITY)) or
            (not schedule and header != HEADER)):
        raise Refused('HEADER_MISMATCH')
    start = reader.line_num
    for number, row in enumerate(reader, 2):
        if len(row) != len(header):
            raise Refused('ROW_SHAPE_INVALID')
        yield number, dict(zip(header, row)), b''.join(lines[start:reader.line_num])
        start = reader.line_num


def _game(raw, key):
    rows = [(n, {k: row[k] for k in IDENTITY}) for n, row, _ in _rows(raw, True)
            if row['season'] == '2026' and row['game_type'] == 'REG']
    hits = [(n, row) for n, row in rows if row['game_id'] == key]
    if len(hits) != 1:
        raise Refused('GAME_NOT_UNIQUE')
    number, game = hits[0]
    teams = {game['home_team'], game['away_team']}
    if (len(teams) != 2 or not all(game.values()) or
            sum(row['week'] == game['week'] and bool(teams & {row['home_team'], row['away_team']})
                for _, row in rows) != 1):
        raise Refused('GAME_NOT_UNIQUE')
    cutoff = local_time(game['gameday'] + 'T' + game['gametime'], 'ET')
    return number, game, cutoff


def _slice(raw, game):
    header = raw.partition(b'\n')[0].rstrip(b'\r') + b'\n'
    fields, numbers, seen = [header], [], set()
    for number, row, line in _rows(raw):
        if (row['season'] != game['season'] or row['game_type'] != game['game_type'] or
                row['week'] != game['week'] or row['team'] not in (game['home_team'], game['away_team'])):
            continue
        subject = row['gsis_id']
        if subject.strip() and subject in seen:
            raise Refused('DUPLICATE_SUBJECT')
        seen.add(subject)
        numbers.append(number)
        fields.append(line)
    return b''.join(fields), numbers


def _prepare(archive, pin, key):
    members, ignored = _read_archive(archive, pin)
    schedules = [x for x in members if x[1]['kind'] == 'schedule']
    if not schedules:
        raise Refused('SCHEDULE_MISSING')
    # A late revision cannot supply the reference or extend an earlier cutoff.
    selected = None
    for index, (when, member, raw) in enumerate(schedules):
        if selected and when > selected[-1]:
            continue
        try:
            number, game, cutoff = _game(raw, key)
        except Refused:
            if index == len(schedules) - 1:
                raise
            selected = None
            continue
        if when <= cutoff:
            selected = (member, number, game, cutoff)
    if selected is None:
        raise Refused('AFTER_CUTOFF')
    schedule, number, game, cutoff = selected
    projection = canonical_json(game)
    objects = {digest(projection): projection}
    copies, excluded = [], []
    for when, member, raw in members:
        if when > cutoff:
            excluded.append(dict(title=member['title'], reason='AFTER_CUTOFF'))
        elif member['kind'] == 'injuries':
            data, numbers = _slice(raw, game)
            objects[digest(data)] = data
            copies.append(dict(member, slice=digest(data), rows=numbers))
    if not copies:
        raise Refused('NO_ADMISSIBLE_COPY')
    # The manifest is a member too. Identical row bytes share a receipt,
    # while each copy retains its own retrieval clock and source row locators.
    if len(objects) + 1 > MAX_CAPTURE_REFERENCES:
        raise Refused('TOO_MANY_MEMBERS')
    meta = dict(schema='public-game/v1', pin=pin, schedule=schedule, schedule_row=number,
                schedule_digest=digest(projection), cutoff=cutoff.isoformat(), copies=copies,
                excluded=excluded, unlisted_ignored=ignored,
                members={k: len(v) for k, v in objects.items()})
    manifest = canonical_json(meta)
    objects[digest(manifest)] = manifest
    if any(len(data) > MAX_ARTIFACT_BYTES for data in objects.values()):
        raise Refused('SIZE_LIMIT_EXCEEDED')
    return meta, objects, digest(manifest)


def build(root, archive, pin, key):
    """The outer directory is private. Publish only a fully verified new directory."""
    try:
        meta, objects, index = _prepare(archive, pin, key)
        destination = root / content_hash([pin, key])
        if destination.exists():
            raise Refused('PACKAGE_EXISTS')
        with TemporaryDirectory(dir=root) as temp:
            package = Path(temp) / 'package'
            package.mkdir()
            ledger = SQLiteLedger(package / 'ledger.sqlite')
            refs = {}
            for identifier, raw in objects.items():
                source = Path(temp) / identifier
                source.write_bytes(raw)
                receipt = capture_file(ledger, package / 'captures', source, approved_root=temp,
                    source_id='public-game', source_location=identifier, supplied_by='owner',
                    content_type='application/json' if identifier in (index, meta['schedule_digest'])
                    else 'text/csv')
                if receipt.data['sha256'] != identifier:
                    raise Refused('MEMBER_MISMATCH')
                refs[identifier] = dict(capture_id=receipt.id, receipt_hash=receipt.content_hash)
            dataset = create_source_dataset(ledger, package / 'captures', list(refs.values()))
            ledger.add('public_package', dict(dataset=link(dataset), index=index, refs=refs))
            load(package, pin, key)
            package.rename(destination)
        return destination
    except Exception as exc:
        reason = str(exc) if isinstance(exc, Refused) else 'PACKAGE_INVALID'
        SQLiteLedger(root / 'refusals.sqlite').add('package_refusal', dict(reason=reason))
        raise Refused(reason) from None


def load(folder, pin, key):
    ledger = SQLiteLedger(folder / 'ledger.sqlite')
    store = folder / 'captures'
    record, = [r for r in ledger.records.values() if r.kind == 'public_package']
    refs = record.data['refs']
    dataset = resolve(ledger, record.data['dataset'], 'source_dataset')
    if (verify_source_dataset(ledger, store, dataset.id)['outcome'] != 'verified' or
            sorted(refs.values(), key=lambda x: x['capture_id']) != list(dataset.data['members'])):
        raise Refused('MEMBER_MISMATCH')
    blobs = {}
    for identifier, ref in refs.items():
        check, data = _capture_evidence(ledger, store, ref)
        if check['reason'] != 'verified' or digest(data) != identifier:
            raise Refused('MEMBER_MISMATCH')
        blobs[identifier] = data
    meta = decode_protocol_object(blobs.pop(record.data['index']))
    game = decode_protocol_object(blobs[meta['schedule_digest']])
    if (meta['pin'] != pin or game['game_id'] != key or
            meta['members'] != {k: len(v) for k, v in blobs.items()}):
        raise Refused('MANIFEST_MISMATCH')
    return ledger, record, meta, game, blobs
