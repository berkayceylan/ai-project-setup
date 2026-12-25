"""Changing acceptance alone must not rewrite earlier verification evidence."""

import sys
import tempfile
import unittest
from pathlib import Path

from cli_support import run_cli

SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import requirements
import task_records
import verification


class CoverageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "source.txt").write_bytes(b"same bytes")
        task_records.save(self.root, "linux", dict(
            title="Linux packaging", status="active", scope="Package", constraints="Offline",
            next="Check acceptance", acceptance="Follow the current criteria",
            decisions="Use a portable archive", references="source.txt"), "new")

    def record(self, check, environment=None):
        run = verification.start(self.root, "linux", check, ["source.txt"], environment)
        verification.finish(self.root, run, "passed")
        return run

    def rows(self, environment=None):
        return {r["check"]: r for r in verification.report(self.root, environment=environment)}

    def test_new_requirement_is_visible_before_first_attempt(self):
        self.record("build")
        requirements.save(self.root, "linux", "launch", "new", "Open on a clean host", "distro-a")
        rows = self.rows()
        self.assertEqual(rows["build"]["status"], "passed")
        self.assertEqual(rows["launch"]["status"], "pending")
        self.assertIsNone(rows["launch"]["run_id"])
        self.assertIsNone(rows["launch"]["last_pass"])
        for role in ("implementer", "reviewer"):
            result = run_cli([sys.executable, "-B", SCRIPTS / "context.py", self.root,
                              "--focus", "linux", "--role", role], text=True,
                             capture_output=True, check=True)
            self.assertIn("launch — pending", result.stdout)
            self.assertIn("Open on a clean host", result.stdout)

    def test_retarget_and_retire_preserve_old_results_as_history(self):
        self.record("build")
        requirements.save(self.root, "linux", "launch", "new", "Open", "distro-a")
        with self.assertRaises(ValueError):
            self.record("launch", "distro-b")
        first = self.record("launch", "distro-a")
        self.assertEqual(self.rows("distro-a")["launch"]["status"], "passed")
        requirements.save(self.root, "linux", "launch", "1", "Open", "distro-b")
        rows = self.rows("distro-a")
        self.assertEqual(rows["build"]["status"], "passed")
        launch = rows["launch"]
        self.assertEqual(launch["status"], "stale")
        self.assertEqual(launch["last_pass"]["start"]["run_id"], first)
        self.assertIn("r1 on distro-a", launch["reason"])
        self.assertIn("r2 on distro-b", launch["reason"])
        self.record("launch", "distro-b")
        self.assertEqual(self.rows("distro-b")["launch"]["status"], "passed")
        requirements.save(self.root, "linux", "launch", "2", "No longer in scope", retire=True)
        self.assertEqual(set(self.rows()), {"build"})
        with self.assertRaises(ValueError):
            self.record("launch")

    def test_unbound_missing_and_mid_run_changes_are_not_credited(self):
        self.record("build")
        requirements.save(self.root, "linux", "build", "new", "Build")
        self.assertEqual(self.rows()["build"]["status"], "stale")
        run = verification.start(self.root, "linux", "build", ["source.txt"])
        requirements.save(self.root, "linux", "build", "1", "Build and sign")
        verification.finish(self.root, run, "passed")
        self.assertEqual(self.rows()["build"]["status"], "stale")
        self.record("build")
        self.assertEqual(self.rows()["build"]["status"], "passed")
        (self.root / "docs/ai/requirements/linux.md").unlink()
        self.assertEqual(self.rows()["build"]["status"], "stale")

    def test_old_non_slug_task_labels_still_work(self):
        run = verification.start(self.root, "Release.1", "smoke", ["source.txt"])
        verification.finish(self.root, run, "passed")
        self.assertEqual(verification.report(self.root, "Release.1")[0]["status"], "passed")
