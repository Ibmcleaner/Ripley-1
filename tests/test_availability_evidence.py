"""Authenticate frozen Category A evidence and independently authored oracle.

Prerequisite only: no production result generator or domain execution.
"""
import contextlib
import hashlib
import io
from pathlib import Path
import runpy
import unittest


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "fixtures" / "nfl-availability" / "category-a-r2"
ORACLE = ROOT / "tests" / "availability_acceptance_comparator.py"
ORACLE_SHA256 = "22e639408fd4968516593d2480025c0c93a9b167b725ac6cd0f3ea2958ff233f"
MANIFEST_SHA256 = "ebc9d660ef0694350b5565017447c139cfc74deab76f1b15ee981bd2b0f912da"


class CategoryAEvidenceIntegrityTests(unittest.TestCase):
    def test_frozen_evidence_and_oracle_self_test(self):
        oracle = ORACLE.read_bytes()
        self.assertEqual(len(oracle), 27329)
        self.assertEqual(hashlib.sha256(oracle).hexdigest(), ORACLE_SHA256)
        manifest = (EVIDENCE / "manifest.json").read_bytes()
        self.assertEqual(len(manifest), 8296)
        self.assertEqual(hashlib.sha256(manifest).hexdigest(), MANIFEST_SHA256)
        ids = ["F%02d" % n for n in range(1, 17)] + [
            "N%02d" % n for n in range(1, 8)
        ]
        wanted = {"manifest.json", "controlled", "expected"}
        for case in ids:
            wanted.add("controlled/%s.json" % case)
            wanted.add("expected/%s.expected.json" % case)
        present = {p.relative_to(EVIDENCE).as_posix()
                   for p in EVIDENCE.rglob("*")}
        self.assertEqual(present, wanted)
        compile(oracle, str(ORACLE), "exec")
        namespace = runpy.run_path(str(ORACLE))
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            status = namespace["main"](
                ["--evidence", str(EVIDENCE), "--self-test"]
            )
        output = captured.getvalue()
        self.assertEqual(status, 0, output)
        self.assertIn("EVIDENCE IDENTITY: PASS", output)
        self.assertIn("SELF-TEST CHECKS: 78\n", output)
        self.assertIn("SELF-TEST MISSES: 0\n", output)
        self.assertIn("SELF-TEST RESULT: PASS\n", output)


if __name__ == "__main__":
    unittest.main()
