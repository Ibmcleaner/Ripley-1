"""Cleanup C3: inline output refusal and storage-failure boundary."""
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
from unittest.mock import patch

from ripley.core import Ledger, MockWorker, Ripley, canonical_json
from ripley.storage import SQLiteLedger
from ripley.synthetic import InventoryAdapter


class _C3Contract:
    ledger_class = Ledger

    def setUp(self):
        self.inputs = {'stock': 10, 'demand': 8, 'threshold': 5}
        self.ledger_args = ()
        if self.ledger_class is SQLiteLedger:
            directory = tempfile.TemporaryDirectory()
            self.addCleanup(directory.cleanup)
            self.ledger_args = (Path(directory.name) / 'ledger.sqlite',)
        self.engine = Ripley(ledger=self.ledger_class(*self.ledger_args))

    def test_unstorable_worker_output_is_governed_failure(self):
        class UnstorableWorker(MockWorker):
            def produce(self, task, snapshot, adapter):
                return {'value': object()}

        records = self.engine.run(InventoryAdapter(), self.inputs,
                                  worker=UnstorableWorker())
        self.assertEqual(records['outcome'], 'blocked_worker_failure')
        self.assertIsNotNone(records['failure'])
        self.assertEqual(records['failure'].kind, 'execution_failure')
        self.assertEqual(records['failure'].data['attempt_id'], records['attempt'].id)
        self.assertEqual(self.engine.ledger.task_state(records['task'].id), 'blocked')
        self.assertFalse(any(r.kind in ('result', 'evidence', 'approval')
                             for r in self.engine.ledger.records.values()))
        self.assertEqual(records['failure'].data['exception_type'], 'TypeError')
        self.assertEqual(records['failure'].data['message'], 'Worker output is not storable')
        for kind in ('execution_attempt', 'execution_failure'):
            self.assertEqual(sum(r.kind == kind for r in self.engine.ledger.records.values()), 1)

    def test_valid_preflight_does_not_shift_worker_deadline(self):
        now = datetime(2030, 1, 1, tzinfo=timezone.utc)
        deadline = now
        engine = Ripley(ledger=self.engine.ledger, clock=lambda: now)
        worker = MockWorker()
        original = {'value': 1}

        def serialize(value):
            nonlocal now
            now += timedelta(seconds=1)
            return canonical_json(value)

        with patch.object(worker, 'produce', return_value=original), \
                patch('ripley.core.canonical_json', side_effect=serialize):
            result, failure = engine._observe_inline(worker, None, None, None, deadline)
        self.assertEqual(result, {'output': original})
        self.assertIsNone(failure)

    def test_result_storage_failure_is_not_worker_failure(self):
        class FailingLedger(self.ledger_class):
            def add(self, kind, data, supersedes=None):
                if kind == 'result':
                    raise TypeError('fictional storage failure')
                return super().add(kind, data, supersedes)
        ledger = FailingLedger(*self.ledger_args)
        with self.assertRaisesRegex(TypeError, 'fictional storage failure'):
            Ripley(ledger=ledger).run(InventoryAdapter(), self.inputs)
        task = next(r for r in ledger.records.values() if r.kind == 'task')
        self.assertEqual(ledger.task_state(task.id), 'running')
        self.assertFalse(any(r.kind in ('execution_failure', 'result', 'evidence', 'approval')
                             for r in ledger.records.values()))


class MemoryC3Tests(_C3Contract, unittest.TestCase):
    pass


class SQLiteC3Tests(_C3Contract, unittest.TestCase):
    ledger_class = SQLiteLedger
