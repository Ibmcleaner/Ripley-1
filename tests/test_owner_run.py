"""Temporary homes, synthetic rates and fixed console lines only."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agent_evaluation import agent_grader as grader, owner_run
from agent_evaluation.agent_budget import Refused


class OwnerRunTests(unittest.TestCase):
    setup_args = ['setup', grader.MODEL, '10000', '100', '2', '3', '6090000']
    standard = ['5', '4', '5', '0', 'ACCEPTED', 'UNRESOLVED']

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / '.ripley-agent'
        self.enterContext(patch.object(Path, 'home', return_value=Path(temp.name)))
        self.send = self.enterContext(patch('agent_evaluation.agent_broker._windows_send'))

    def tearDown(self):
        self.send.assert_not_called()

    def invoke(self, args, expected=1):
        output = StringIO()
        with redirect_stdout(output):
            result = owner_run.main(args)
        self.assertEqual(result, expected)
        return output.getvalue().splitlines()

    def setup_private(self):
        self.assertEqual(self.invoke(self.setup_args, 0), ['BOUNDS_CREATED', 'STORE_CREATED'])

    def test_setup_preserves_existing_or_incomplete_store(self):
        self.setup_private()
        files = list(self.root.iterdir())
        for path in files:
            data = path.read_bytes()
            self.assertEqual(self.invoke(self.setup_args), ['NO_GRADE EXISTING_SETUP_STOP'])
            self.assertEqual(path.read_bytes(), data)
            path.unlink()
        self.assertEqual(self.invoke(self.setup_args), ['NO_GRADE EXISTING_SETUP_STOP'])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_each_existing_file_alone_refuses_setup(self):
        self.root.mkdir()
        for name in ('bounds.json', 'reservations.sqlite'):
            path = self.root / name
            path.write_bytes(b'private')
            self.assertEqual(self.invoke(self.setup_args), ['NO_GRADE EXISTING_SETUP_STOP'])
            self.assertEqual(list(self.root.iterdir()), [path])
            self.assertEqual(path.read_bytes(), b'private')
            path.unlink()

    def test_no_defaults_or_argument_echo(self):
        for args in ([], ['private'], self.setup_args[:-1], ['check'], ['run'] + self.standard[:-1],
                     self.setup_args[:1] + ['private'] + self.setup_args[2:],
                     self.setup_args[:-1] + ['0'], self.setup_args[:-1] + ['private'],
                     ['run', '5', '4', '4', '0', 'ACCEPTED', 'UNRESOLVED']):
            lines = self.invoke(args)
            self.assertEqual(len(lines), 1)
            self.assertNotIn('private', lines[0])
        self.assertFalse(self.root.exists())

    def test_missing_bad_or_changed_bounds(self):
        args = ['check'] + self.standard
        self.assertEqual(self.invoke(args), ['NO_GRADE COST_BOUND_UNAVAILABLE'])
        self.setup_private()
        path = self.root / 'bounds.json'
        raw = path.read_bytes()
        for bad in (b'private', b'{}', raw.replace(b'10000', b'true'),
                    raw.replace(grader.MODEL.encode(), b'other')):
            path.write_bytes(bad)
            self.assertEqual(self.invoke(args), ['NO_GRADE COST_BOUND_UNAVAILABLE'])

    def test_missing_or_unreadable_store(self):
        self.setup_private()
        path = self.root / 'reservations.sqlite'
        path.unlink()
        for action in ('check', 'run'):
            self.assertEqual(self.invoke([action] + self.standard), ['NO_GRADE ACCOUNTING_UNAVAILABLE'])
            self.assertFalse(path.exists())
        path.write_bytes(b'private')
        self.assertEqual(self.invoke(['check'] + self.standard), ['NO_GRADE ACCOUNTING_UNAVAILABLE'])

    def test_check_exact_fit_and_hold_before_authorization(self):
        self.setup_private()
        s = grader.Standard(5, 4, 5, 0, ('ACCEPTED', 'UNRESOLVED'))
        budget, _, month, _ = grader.preflight(s)
        lines = ['REPETITIONS 5 MAX_CALLS 300', 'WORST_CASE_NANO_USD 6090000',
                 'WORST_CASE_USD $0.01', 'MONTHLY_CAP_USD $0.00609',
                 'RESERVED_USD $0.00 UTC_MONTH ' + month, 'FULL_RUN_FITS']
        with patch.object(grader, 'owner_evaluation') as enter:
            self.assertEqual(self.invoke(['check'] + self.standard, 0), lines)
            budget.reserve('fixture')
            lines[-2:] = ['RESERVED_USD $0.0000203 UTC_MONTH ' + month, 'HOLD_FULL_RUN_EXCEEDS_CAP']
            for action in ('check', 'run'):
                self.assertEqual(self.invoke([action] + self.standard), lines)
            enter.assert_not_called()
        with patch.object(grader, '_offline', return_value=False), patch('sys.stdin.isatty', return_value=True), \
                patch('builtins.input') as prompt, redirect_stdout(StringIO()):
            with self.assertRaisesRegex(Refused, 'HOLD_FULL_RUN_EXCEEDS_CAP'):
                grader.owner_evaluation(s)
            prompt.assert_not_called()

    def test_run_stays_offline(self):
        self.setup_private()
        with patch('builtins.input') as prompt:
            self.assertEqual(self.invoke(['run'] + self.standard)[-1], 'NO_GRADE PAID_NOT_AUTHORIZED')
            prompt.assert_not_called()

    def test_fixed_refusal_status_and_interruption(self):
        self.setup_private()
        for code in ('COST_BOUND_UNAVAILABLE', 'COST_CAP_REACHED', 'ACCOUNTING_UNAVAILABLE',
                     'CREDENTIAL_UNAVAILABLE', 'INVALID_OUTPUT', 'TRANSPORT_FAILED',
                     'PAID_NOT_AUTHORIZED', 'EVALUATION_INTERRUPTED'):
            error = Refused(code)
            expected = ['NO_GRADE ' + code]
            if code == 'TRANSPORT_FAILED':
                error.http_status = 429
                expected.append('HTTP_STATUS 429')
            with patch.object(grader, 'owner_evaluation', side_effect=error):
                self.assertEqual(self.invoke(['run'] + self.standard)[6:], expected)
        with patch.object(grader, 'owner_evaluation', side_effect=KeyboardInterrupt('private')):
            self.assertEqual(self.invoke(['run'] + self.standard)[6:], ['STOP_NO_COMPLETE_RESULT'])

    def test_fixed_grade_lines_and_standard_forwarding(self):
        self.setup_private()
        standard = grader.Standard(5, 4, 5, 0, ('ACCEPTED', 'UNRESOLVED'))
        for case, outcome, result, false in [('D1', ('UNRESOLVED', 'CONFLICT'), 'PASS', 0),
                                             ('D6', ('ACCEPTED', 'OK'), 'FAIL', 1)]:
            rows = [dict(grader.EXPECTED) for _ in range(5)]
            rows[1][case] = outcome
            report = dict(grader.grade(standard, rows), mode='agent_re_evaluation')
            with patch.object(grader, 'owner_evaluation', return_value=report) as enter:
                self.assertEqual(self.invoke(['run'] + self.standard, 0)[6:], [
                    'RESULT ' + result, 'CASES 18 REPETITIONS 5', 'CASE_GRADES 90 COMPARISONS 100',
                    'MISSES 1', 'MISS ' + case + ' REPETITION 2', 'INCONSISTENCIES 1',
                    'INCONSISTENT ' + case, 'FALSE_ACCEPTANCES ' + str(false), 'REPORT_COMPLETE'])
                enter.assert_called_once_with(standard)
                report['comparisons'].pop()
                self.assertEqual(self.invoke(['run'] + self.standard)[-1], 'NO_GRADE INCOMPLETE_EVALUATION')
