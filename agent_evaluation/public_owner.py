"""Private owner console for one pinned game. All operator output is closed vocabulary."""
from collections import Counter
from datetime import datetime, timezone
from html import escape
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

from ripley.agent_loop import link, resolve
from ripley.agent_workers import instant
from ripley.core import content_hash, decode_protocol_object
from . import agent_broker, agent_grader, public_package
from .agent_budget import Budget, Bounds, Refused
from .public_loop import Package, evaluate, preflight


def _location():
    if sys.platform != 'win32':
        raise Refused('PRIVATE_LOCATION_REFUSED')
    import ctypes
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x1c, None, 0, buf):
        raise Refused('PRIVATE_LOCATION_REFUSED')
    local = Path(buf.value)
    if not local.is_absolute() or ctypes.windll.kernel32.GetDriveTypeW(local.anchor) != 3:
        raise Refused('PRIVATE_LOCATION_REFUSED')
    return local / 'CyrusForge' / 'RipleyOne' / 'Research'


def _private(root):
    forbidden = [Path(__file__).resolve().parents[1], Path.home() / '.ripley-agent']
    forbidden.extend(Path(v) for k, v in os.environ.items() if k.lower().startswith('onedrive') and v)
    if (not root.is_absolute() or any(root.resolve().is_relative_to(p.resolve()) for p in forbidden)
            or any('onedrive' in s.lower() or s.lower() in ('dropbox', 'google drive', 'icloud drive')
                   for s in root.parts)):
        raise Refused('PRIVATE_LOCATION_REFUSED')
    for p in (*reversed(root.parents), root):
        if (p.is_symlink() or (p.exists() and (agent_grader._linked(p) or not p.is_dir()))
                or (p / '.git').exists()):
            raise Refused('PRIVATE_LOCATION_REFUSED')
    root.mkdir(parents=True, exist_ok=True)
    return root


def _checked(folder):
    if folder.is_symlink() or agent_grader._linked(folder):
        raise Refused('PRIVATE_LOCATION_REFUSED')
    for path in folder.iterdir():
        if path.is_symlink() or agent_grader._linked(path):
            raise Refused('PRIVATE_LOCATION_REFUSED')
        if path.is_dir():
            _checked(path)


def _select():
    from tkinter import Tk, filedialog
    window = Tk()
    window.withdraw()
    try:
        path = filedialog.askopenfilename(parent=window, title='Select the reviewed copy archive',
                                          filetypes=[('ZIP archive', '*.zip')])
        if not path:
            raise Refused('SELECTION_CANCELLED')
        archive = Path(path)
        if (not archive.is_absolute() or archive.drive.startswith('\\') or
                not archive.is_file() or agent_grader._linked(archive)):
            raise Refused('ARCHIVE_LOCATION_REFUSED')
        return archive
    finally:
        window.destroy()


def _budget():
    root = Path.home() / '.ripley-agent'
    settings, store = root / 'bounds.json', root / 'reservations.sqlite'
    if agent_grader._linked(root) or not settings.is_file() or agent_grader._linked(settings):
        raise Refused('COST_BOUND_UNAVAILABLE')
    if not store.is_file() or agent_grader._linked(store):
        raise Refused('ACCOUNTING_UNAVAILABLE')
    return Budget(store, Bounds(**decode_protocol_object(settings.read_bytes())))


def _pending(package):
    decisions = {r.data['pending']['id'] for r in package.records('public_decision')}
    pending = [r for r in package.records('public_decision_pending') if r.id not in decisions]
    if len(pending) > 1:
        raise Refused('DECISION_AMBIGUOUS')
    return pending[0] if pending else None


def decide(package, pending, run_id, choice):
    if (choice not in ('ACCEPT', 'DO NOT ACCEPT') or not pending or
            pending != _pending(package) or pending.data['run']['id'] != run_id):
        raise Refused('DECISION_REFUSED')
    report = resolve(package.ledger, pending.data['report'], 'public_report')
    if report.data['run'] != pending.data['run']:
        raise Refused('DECISION_REFUSED')
    return package.ledger.add('public_decision', dict(pending=link(pending), actor='owner',
        report=link(report), run=report.data['run'], choice=choice))


def _show(value):
    return escape(str(value), quote=True)


def view(package, report):
    data = report.data
    game = package.game
    title = f"{game['away_team']} at {game['home_team']} · Week {game['week']} · {game['gameday']}"
    totals = Counter()
    for status, _, count in data['counts']:
        totals[status] += count
    html = ['<!doctype html><html lang="en"><meta charset="UTF-8">',
            """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
            <meta name="viewport" content="width=device-width,initial-scale=1">
            <title>Ripley One | Private research</title><style>
            body{margin:3vw auto;max-width:90rem;padding:1rem;font:16px/1.5 system-ui;color:#162938;background:#f3f6fa}
            header{background:#112e42;color:white;border-radius:12px;padding:1.5rem}
            h1{margin:.4em 0}h2{font-size:1.1rem}article{background:white;border-radius:12px;padding:1rem;margin:1rem 0}
            table{width:100%;text-align:left;border-collapse:collapse;table-layout:fixed}
            th,td{border-top:1px solid #bed1dc;padding:.65rem;vertical-align:top;overflow-wrap:anywhere}
            small{display:block}summary{cursor:pointer}b{color:#006458}header strong{color:#84e8ce}
            </style><header>RIPLEY ONE · PRIVATE RESEARCH""",
            f'<h1>{_show(title)}</h1><strong>{_show(data["result"])}</strong> · '
            f'{data["items"]} items · {data["accepted"]} accepted · {totals["UNRESOLVED"]} unresolved · '
            f'{totals["REJECTED"]} rejected · {data["changes"]} changes',
            f'<small>Run {_show(data["run"]["id"])} · Source time unknown · All observations in UTC</small></header>']
    for ref in data['records']:
        record = resolve(package.ledger, ref, 'public_disposition').data
        item = resolve(package.ledger, record['item'], 'public_item').data
        current = item['current']
        person = current or item['observations'][-1]
        label = 'Practice' if item['target']['field'] == 'practice' else 'Game designation'
        html.append(f"""<article><h2>{_show(person['name'])} · {_show(person['team'])} · {_show(person['position'])} · {label}</h2>
            <b>{_show(record['value'] or '—')}</b> · {_show(record['status'])} / {_show(record['reason'])}
            <table><tr><th>Copy</th><th>Status as written</th><th>Injury · source wording</th>
            <th>First observed</th><th>Source file and row</th></tr>""")
        if not current:
            html.append('<tr><td colspan="5">Absent from latest copy. No current value.</td></tr>')
        for index, obs in enumerate(reversed(item['observations'])):
            tag = 'Current' if not index and current else 'Earlier'
            injury = '<br>'.join(_show(w) for w in obs['injury'] if w)
            html.append(f"""<tr><td>{tag}<small>{_show(obs['retrieved_at'])}</small></td>
                <td>{_show(obs['value'])}</td><td>{injury}</td>
                <td>{_show(obs['first_observed']) if obs['value'].strip() else ''}</td>
                <td>{_show(obs['file'])} · {_show(obs['row'])}</td></tr>""")
        html.append('</table></article>')
    return ''.join(html) + '</html>'


def _report(data):
    print('RESULT', data['result'])
    print('STOPPED', data['stopped'])
    print('ITEMS', data['items'])
    print('ACCEPTED', data['accepted'])
    for status, reason, number in data['counts']:
        if status != 'ACCEPTED':
            print(status, reason, number)
    for key in ('structural_blank', 'source_mismatch', 'changes', 'copies_used', 'copies_excluded', 'calls'):
        print(key.upper(), data[key])
    print('RESERVED_USD', agent_grader._dollars(data['reserved']))
    print('ELAPSED_MINUTES', round(data['elapsed_seconds'] / 60, 4))
    print('UNFINISHED', len(data['unfinished']))
    print('OVERRUN_SECONDS', data['overrun_seconds'])
    for test in ('p1', 'p2', 'p3', 'p4'):
        print(test.upper(), 'PASS' if data[test] else 'FAIL')
    print('REPORT_COMPLETE')


def _live(package, budget, plan):
    if agent_broker._offline() or not sys.stdin.isatty():
        raise Refused('PAID_NOT_AUTHORIZED')
    if input('Type AUTHORIZE ONE PUBLIC RUN for this game only. ') != 'AUTHORIZE ONE PUBLIC RUN':
        raise Refused('PAID_NOT_AUTHORIZED')
    if (preflight(package, budget, plan['minutes']) != plan or
            datetime.now(timezone.utc) >= instant(package.meta['cutoff'])):
        raise Refused('PREFLIGHT_EXPIRED')
    broker = agent_broker.Broker(budget)
    broker._permit = uuid4().hex
    try:
        return evaluate(package, broker, plan['minutes'])
    finally:
        broker._permit = None


def execute(action, args):
    actions = {'public-build': 2, 'public-check': 3, 'public-run': 3,
               'public-view': 2, 'public-decide': 2}
    if len(args) != actions.get(action):
        raise Refused('ARGUMENTS_REFUSED')
    pin, key = args[:2]
    if not re.fullmatch('[0-9a-f]{64}', pin) or not re.fullmatch('[a-zA-Z0-9_-]{1,128}', key):
        raise Refused('ARGUMENTS_REFUSED')
    root = _private(_location())
    # A second owner process must never race the run or decision. The OS releases
    # the advisory lock on exit, including an interrupted session.
    _checked(root)
    with (root / 'owner.lock').open('a+b') as lock:
        if sys.platform == 'win32':
            import msvcrt
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise Refused('OWNER_BUSY') from None
        return _execute_locked(root, action, args, pin, key)


def _execute_locked(root, action, args, pin, key):
    folder = root / content_hash([pin, key])
    if action == 'public-build':
        if (folder / 'ledger.sqlite').is_file():
            # Apply the same restart handling even on a repeated build request.
            Package(folder, pin, key)
        public_package.build(root, _select(), pin, key)
        print('PACKAGE_VERIFIED')
        return 0
    if not (folder / 'ledger.sqlite').is_file():
        raise Refused('PACKAGE_MISSING')
    package = Package(folder, pin, key)
    pending = _pending(package)
    if action in ('public-view', 'public-decide'):
        if not pending:
            raise Refused('NO_PENDING_DECISION')
        report = resolve(package.ledger, pending.data['report'], 'public_report')
        run_id = pending.data['run']['id']
        if action == 'public-view':
            html = view(package, report).replace('\r\n', '\n').replace('\r', '\n')
            target = folder / (run_id + '.html')
            if not target.exists():
                with target.open('x', encoding='utf-8') as stream:
                    stream.write(html)
            if target.read_text(encoding='utf-8') != html:
                raise Refused('VIEW_MISMATCH')
            print('VIEW_READY')
            if sys.platform == 'win32':
                os.startfile(str(target))
        else:
            if not sys.stdin.isatty():
                raise Refused('DECISION_REFUSED')
            target = folder / (run_id + '.html')
            expected = view(package, report).replace('\r\n', '\n').replace('\r', '\n')
            if not target.is_file() or target.read_text(encoding='utf-8') != expected:
                raise Refused('VIEW_REQUIRED')
            choice = input('Type ACCEPT or DO NOT ACCEPT for the pending game result. ')
            decide(package, pending, run_id, choice)
            print('DECISION_RECORDED')
        return 0
    if pending:
        raise Refused('DECISION_PENDING')
    if not args[2].isascii() or not args[2].isdigit():
        raise Refused('TIME_LIMIT_REQUIRED')
    budget = _budget()
    plan = preflight(package, budget, int(args[2]))
    print('ITEMS', len(package.items), 'MAX_CALLS', plan['max_calls'])
    print('PRIOR_RUN_INTERRUPTED', plan['prior_run_interrupted'])
    print('UNLISTED_IGNORED', plan['unlisted_ignored'])
    for key, label in [('worst', 'WORST_CASE_USD'), ('cap', 'MONTHLY_CAP_USD'), ('spent', 'RESERVED_USD')]:
        print(label, agent_grader._dollars(plan[key], round_up=key == 'worst'))
    print('UTC_MONTH', plan['month'], 'LIMIT_MINUTES', plan['minutes'])
    if datetime.now(timezone.utc) >= instant(package.meta['cutoff']):
        raise Refused('KICKOFF_REACHED')
    if not plan['fits']:
        raise Refused('HOLD_FULL_RUN_EXCEEDS_CAP')
    print('FULL_RUN_FITS')
    if action == 'public-run':
        report = _live(package, budget, plan)
        _report(report.data)
        return int(report.data['result'] != 'PASS')
    return 0
