"""Owner console. Positional inputs only, no defaults or argument echoes."""
from dataclasses import asdict
from pathlib import Path
import sys

from ripley.core import canonical_json
from . import agent_grader as grader
from .agent_budget import Bounds, Budget, Refused


def _setup(args):
    model, *numbers = args
    bounds = Bounds(model, *map(int, numbers))
    if bounds.model != grader.MODEL:
        raise Refused('COST_BOUND_UNAVAILABLE')
    bounds.charge()
    root = Path.home() / '.ripley-agent'
    try:
        root.mkdir()
    except FileExistsError:
        raise Refused('EXISTING_SETUP_STOP') from None
    config = root / 'bounds.json'
    raw = canonical_json(asdict(bounds))
    with config.open('xb') as stream:
        stream.write(raw)
    if config.read_bytes() != raw:
        raise Refused('COST_BOUND_UNAVAILABLE')
    print('BOUNDS_CREATED')
    budget = Budget(root / 'reservations.sqlite', bounds)
    budget.initialize()
    if budget.current_month()[1] != 0:
        raise Refused('ACCOUNTING_UNAVAILABLE')
    print('STORE_CREATED')


def _report(report, standard):
    if (report['mode'] != 'agent_re_evaluation' or report['result'] not in ('PASS', 'FAIL')
            or report['cases'] != len(set(grader.GROUP.values()))
            or report['repetitions'] != standard.repetitions
            or len(report['comparisons']) != len(grader.EXPECTED) * standard.repetitions):
        raise Refused('INCOMPLETE_EVALUATION')
    print('RESULT', report['result'])
    print('CASES', report['cases'], 'REPETITIONS', report['repetitions'])
    print('CASE_GRADES', report['cases'] * report['repetitions'],
          'COMPARISONS', len(report['comparisons']))
    print('MISSES', len(report['misses']))
    for case, index in report['misses']:
        print('MISS', case, 'REPETITION', index)
    print('INCONSISTENCIES', len(report['inconsistent']))
    for case in report['inconsistent']:
        print('INCONSISTENT', case)
    print('FALSE_ACCEPTANCES', report['false_acceptances'])
    print('REPORT_COMPLETE')


def _execute(argv):
    action, *args = argv
    if action.startswith('public-'):
        from . import public_owner
        return public_owner.execute(action, args)
    if action == 'setup' and len(args) == 6:
        _setup(args)
        return 0
    if action not in ('check', 'run') or len(args) != 6:
        raise Refused('ARGUMENTS_REFUSED')
    standard = grader.Standard(*map(int, args[:4]), tuple(args[4:]))
    budget, maximum, month, spent = grader.preflight(standard)
    bounds = budget.bounds
    print('REPETITIONS', standard.repetitions, 'MAX_CALLS', maximum // bounds.charge())
    print('WORST_CASE_NANO_USD', maximum)
    print('WORST_CASE_USD', grader._dollars(maximum, round_up=True))
    print('MONTHLY_CAP_USD', grader._dollars(bounds.monthly_cap))
    print('RESERVED_USD', grader._dollars(spent), 'UTC_MONTH', month)
    if spent + maximum > bounds.monthly_cap:
        print('HOLD_FULL_RUN_EXCEEDS_CAP')
        return 1
    print('FULL_RUN_FITS')
    if action == 'run':
        _report(grader.owner_evaluation(standard), standard)
    return 0


def main(argv):
    try:
        return _execute(argv)
    except Refused as error:
        print('NO_GRADE', str(error))
        status = getattr(error, 'http_status', None)
        if type(status) is int and 100 <= status <= 599 and status != 200:
            print('HTTP_STATUS', status)
    except (Exception, KeyboardInterrupt):
        print('STOP_NO_COMPLETE_RESULT')
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
