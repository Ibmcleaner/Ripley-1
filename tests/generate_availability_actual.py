"""Generate actual results solely from the controlled input directory."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ripley.player_availability_domain import normalize_case
from availability_fixture_loader import load_cases


def generate(controlled, output):
    controlled, output = Path(controlled), Path(output)
    if any(output.iterdir()):
        raise ValueError('actual-result directory must be empty')
    for path in sorted(controlled.glob('*.json')):
        fixture = json.loads(path.read_bytes())
        case_id = fixture['fixture_id']
        if case_id != path.stem:
            raise ValueError('fixture filename mismatch')
        outcomes = [(label, normalize_case(case)) for label, case in load_cases(fixture)]
        # The frozen R2 comparator predates rule attribution. Its input
        # projection removes only the newly introduced rule identifiers.
        for _, outcome in outcomes:
            for key in ('governing', 'flags', 'excluded_evidence'):
                for row in outcome[key]:
                    row.pop('rule_id')
        if len(outcomes) == 1 and outcomes[0][0] is None:
            actual = outcomes[0][1]
        else:
            actual = {'subcases': [dict(outcome, id=label) for label, outcome in outcomes]}
        with (output / (case_id + '.actual.json')).open('x', encoding='utf-8') as handle:
            json.dump(actual, handle, ensure_ascii=True, sort_keys=True)
            handle.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--controlled', required=True)
    parser.add_argument('--actual', required=True)
    args = parser.parse_args()
    generate(args.controlled, args.actual)
