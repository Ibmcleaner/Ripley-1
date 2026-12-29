"""Offline closeout guard. Run from the checkout root; no Git or network needed."""
from pathlib import Path
import re
import sys

PHRASES = Path(__file__).with_name('closeout_phrases.txt')
ANNOTATION = re.compile(r'^Status annotation \(\d{4}-\d{2}-\d{2}\):\s+\S')
INLINE = re.compile(r'<br\s*/?>\s*(?=Status annotation \(\d{4}-\d{2}-\d{2}\):)')
HEADERS = ('ID', 'Item', 'Sprint', 'Owner', 'Closes when', 'State', 'Dependency or ruling')
STATES = {'OPEN', 'BLOCKED', 'DEFERRED', 'ACCEPTED LIMIT'}
SPRINTS = (
    'Sprint 0 - Cleanup', 'Sprint 1 - First agent loop',
    'Sprint 2 - Real public data', 'Sprint 3 - History',
    'Sprint 4 - Collectors', 'Sprint 5 - Projection',
    'Sprint 6 - Launch preparation', 'Ripley 2 - After first build',
)
LIMIT_SPRINT = 'None - accepted limit'
STATE_LINES = (
    'OPEN is unfinished work in the current Sprint.',
    "DEFERRED is work assigned to a later Sprint under the owner's quoted ruling.",
    'BLOCKED is work assigned to a Sprint that also waits on a named outside dependency.',
    'ACCEPTED LIMIT is a recorded design boundary, not work.',
)


def scan(root, phrases):
    """Return (match count, unannotated diagnostics) across docs Markdown."""
    patterns = [(p, re.compile(r'(?<![\w-])' + re.escape(p) + r'(?![\w-])', re.I))
                for p in phrases]
    total, failures = 0, []
    for path in sorted((root / 'docs').rglob('*.md')):
        lines = path.read_text(encoding='utf-8').splitlines()
        for i, raw in enumerate(lines):
            line = raw.strip()
            if ANNOTATION.match(line):
                continue
            statement, *notes = INLINE.split(line, maxsplit=1)
            inline = bool(notes and ANNOTATION.match(notes[0]))
            next_line = next((x.strip() for x in lines[i + 1:] if x.strip()), '')
            covered = inline or bool(ANNOTATION.match(next_line))
            for phrase, pattern in patterns:
                if phrase == 'not accepted' and not re.match(r'^#{1,6}\s', statement):
                    continue
                if pattern.search(statement):
                    total += 1
                    if not covered:
                        failures.append(f'{path.relative_to(root).as_posix()}:{i+1}: {phrase}')
    return total, failures


def register_errors(root):
    path = root / 'docs/open-items.md'
    if not path.is_file():
        return ['docs/open-items.md: missing register']
    numbered = [(i, row.strip()) for i, row in enumerate(
        path.read_text(encoding='utf-8').splitlines(), 1) if row.strip()]
    def cells(row):
        return tuple(cell.strip() for cell in row[1:-1].split('|')) if (
            row.startswith('|') and row.endswith('|')) else ()
    first_table = 1 + len(STATE_LINES)
    if (len(numbered) < first_table + 2 or numbered[0][1] != '# Open items'
            or tuple(row for _, row in numbered[1:first_table]) != STATE_LINES
            or cells(numbered[first_table][1]) != HEADERS
            or cells(numbered[first_table + 1][1]) != ('---',) * len(HEADERS)):
        return ['docs/open-items.md: malformed heading or table']
    errors, seen = [], set()
    for i, row in numbered[first_table + 2:]:
        fields = cells(row)
        if (len(fields) != len(HEADERS) or not all(fields) or fields[0] in seen
                or fields[5] not in STATES
                or (fields[2] not in SPRINTS
                    and not (fields[5] == 'ACCEPTED LIMIT' and fields[2] == LIMIT_SPRINT))
                or (fields[5] in ('BLOCKED', 'DEFERRED', 'ACCEPTED LIMIT')
                    and fields[6] == '—')
                or (fields[5] == 'ACCEPTED LIMIT'
                    and not fields[4].startswith('Reopen only '))):
            errors.append(f'docs/open-items.md:{i}: malformed register line or state')
        else:
            seen.add(fields[0])
    return errors


def main():
    phrases = PHRASES.read_text(encoding='utf-8').splitlines()
    total, failures = scan(Path.cwd(), phrases)
    errors = register_errors(Path.cwd())
    for entry in failures + errors:
        print(entry)
    print(f'CLOSEOUT MATCHES {total}; UNANNOTATED {len(failures)}; REGISTER ERRORS {len(errors)}')
    return int(bool(failures or errors))


if __name__ == '__main__':
    sys.exit(main())
