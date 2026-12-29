"""Fictional fixtures for the offline closeout guard."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

_SCRIPT = Path(__file__).resolve().parents[1] / '.github/scripts/closeout_check.py'
_SPEC = importlib.util.spec_from_file_location('closeout_check', _SCRIPT)
CHECK = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(CHECK)


class CloseoutCheckTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.docs = self.root / 'docs'
        self.docs.mkdir()
        self.phrases = CHECK.PHRASES.read_text(encoding='utf-8').splitlines()

    def document(self, text):
        (self.docs / 'fixture.md').write_text(text, encoding='utf-8')
        return CHECK.scan(self.root, self.phrases)

    def register(self, row):
        text = '# Open items\n\n' + '\n'.join(CHECK.STATE_LINES) + '\n\n'
        text += '| ' + ' | '.join(CHECK.HEADERS) + ' |\n'
        text += '| ' + ' | '.join(['---'] * len(CHECK.HEADERS)) + ' |\n'
        (self.docs / 'open-items.md').write_text(text + row + '\n', encoding='utf-8')
        return CHECK.register_errors(self.root)

    def test_unannotated_case_insensitive_status_fails(self):
        count, errors = self.document('# Fixture\n\nUPON OWNER MERGE work begins.\n')
        self.assertEqual(count, 1)
        self.assertEqual(errors, ['docs/fixture.md:3: upon owner merge'])

    def test_direct_dated_status_annotation_passes(self):
        self.assertEqual(self.document('Upon owner merge work begins.\n\n'
            'Status annotation (2030-01-01): Fictional merge confirmed.\n'), (1, []))

    def test_inline_table_annotation_passes(self):
        self.assertEqual(self.document('| Fixture | NOT STARTED <br> '
            'Status annotation (2030-01-01): Completed. |\n'), (1, []))

    def test_undated_or_distant_annotation_does_not_cover(self):
        count, errors = self.document('Upon owner merge.\nStatus annotation: Done.\n'
            'Other statement.\nStatus annotation (2030-01-01): Done.\n')
        self.assertEqual(count, 1)
        self.assertEqual(len(errors), 1)

    def test_identifiers_and_domain_states_do_not_match(self):
        self.assertEqual(self.document('pending_owner_approval not_started NOT_STARTED '
            'MIXED_ROW_STATE_UNRESOLVED unresolved identity\n'), (0, []))

    def test_not_accepted_only_in_titles(self):
        count, errors = self.document('# Candidate not accepted\n'
                                      'A value is not accepted by the parser.\n')
        self.assertEqual(count, 1)
        self.assertEqual(errors, ['docs/fixture.md:1: not accepted'])

    def test_missing_or_malformed_register_fails(self):
        self.assertTrue(CHECK.register_errors(self.root))
        for row in ('| F-01 | Fixture | Sprint 0 - Cleanup | Owner | Test | CLOSED | — |',
                    '| F-01 | Fixture | Sprint 0 - Cleanup | Owner | Test | OPEN |',
                    '| F-01 | Fixture | Sprint 0 - Cleanup | Owner | Test | BLOCKED | — |'):
            with self.subTest(row=row):
                self.assertTrue(self.register(row))

    def test_allowed_register_states(self):
        for state, detail in [('OPEN', '—'), ('BLOCKED', 'Owner decision'),
                              ('DEFERRED', 'Owner, 2030-01-01: “Later Sprint.”')]:
            with self.subTest(state=state):
                self.assertEqual(self.register(
                    f'| F-01 | Fixture | Sprint 1 - First agent loop | Owner | Test | {state} | {detail} |'), [])


    def test_accepted_limit_requires_reopen_trigger_and_ruling(self):
        prefix = '| F-01 | Fixture | None - accepted limit | Owner | '
        self.assertEqual(self.register(prefix +
            'Reopen only with owner authorization | ACCEPTED LIMIT | Owner-merged fixture PR #1 |'), [])
        for tail in ('Reopen only with owner authorization | ACCEPTED LIMIT | — |',
                     'Test | ACCEPTED LIMIT | Owner-merged fixture PR #1 |',
                     'Reopen only with owner authorization | ACCEPTED LIMIT | |'):
            with self.subTest(tail=tail):
                self.assertTrue(self.register(prefix + tail))

    def test_ripley_2_destination_is_exact(self):
        row = ('| F-01 | Fixture | Ripley 2 - After first build | Owner | Test | '
               'DEFERRED | Owner, 2030-01-01, “Later.” |')
        self.assertEqual(self.register(row), [])
        self.assertTrue(self.register(row.replace('After first build', 'After build')))

    def test_register_requires_allowed_sprint_and_limits_only_exception(self):
        for sprint in CHECK.SPRINTS:
            with self.subTest(sprint=sprint):
                self.assertEqual(self.register(
                    f'| F-01 | Fixture | {sprint} | Owner | Test | OPEN | — |'), [])
        for sprint in ('not assigned', 'Sprint 7 - Other', CHECK.LIMIT_SPRINT, 'sprint 0 - Cleanup'):
            with self.subTest(sprint=sprint):
                self.assertTrue(self.register(
                    f'| F-01 | Fixture | {sprint} | Owner | Test | OPEN | — |'))
        self.assertTrue(self.register(
            '| F-01 | Fixture | not assigned | Owner | Reopen only with owner authorization | ACCEPTED LIMIT | Owner-merged fixture PR #1 |'))
