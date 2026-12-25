"""Check focused context costs and equivalence as unrelated history grows."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli
from test_rehearsal import SCRIPTS, decisions, demo, verification


class LargeHistoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "project"
        self.index = self.root.parent / "memory.json"
        demo(self.root)

    def cli(self, name, *args):
        return run_cli([sys.executable, "-B", "-S", str(SCRIPTS / name), self.root, *args],
                       text=True, capture_output=True, cwd=self.root)

    def write_decision(self, name, task):
        directory = self.root / "docs" / "ai" / "decisions"
        record = dict(tasks=[task], scope="local", choice=f"Use {name}.",
                      why=f"Reason for {name}.", revisit="Review on update.",
                      reference="See export.cfg.")
        (directory / f"{name}.md").write_bytes(decisions.render(record).encode("utf-8"))

    def focus(self, *args, cost=True):
        options = ["--cost"] if cost else []
        result = self.cli("context.py", "--focus", "linux-package", "--role", "reviewer",
                          *options, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        if cost:
            return result.stdout, json.loads(result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout, None

    def build_index(self):
        result = self.cli("memory_index.py", self.index)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_index_preserves_brief_and_reduces_record_reads(self):
        small, small_cost = self.focus()
        self.assertEqual(small_cost["index"], "unused")
        self.assertEqual(small_cost["budget"], 600)
        self.assertGreater(small_cost["relevant"], 0)

        for number in range(300):
            self.write_decision(f"ui-decision-{number}", "menu")
        for number in range(10):
            verification.start(self.root, "menu", f"ui-check-{number}", ["README.md"])

        large, large_cost = self.focus()
        self.assertEqual(large, small)
        self.assertEqual(large_cost["available"], small_cost["available"] + 310)
        self.assertGreater(large_cost["read"], small_cost["read"])
        self.assertEqual(large_cost["relevant"], small_cost["relevant"])
        self.assertEqual(large_cost["words"], small_cost["words"])
        self.assertEqual(self.focus(cost=False)[0], large)

        self.build_index()
        indexed, index_cost = self.focus("--index", self.index)
        self.assertEqual(indexed, large)
        self.assertEqual(self.focus("--index", self.index, cost=False)[0], large)
        self.assertEqual(index_cost["index"], "used")
        for key in ("available", "relevant", "words", "budget"):
            self.assertEqual(index_cost[key], large_cost[key], key)
        self.assertLess(index_cost["read"] * 4, large_cost["read"])

    def test_changed_assignment_and_added_record_fall_back_to_scan(self):
        for mutation in ("assignment", "addition"):
            with self.subTest(mutation=mutation):
                self.write_decision("rerouted", "menu")
                self.build_index()
                before, baseline_cost = self.focus("--index", self.index)
                self.assertEqual(baseline_cost["index"], "used")

                changed = "rerouted" if mutation == "assignment" else "new-decision"
                self.write_decision(changed, "linux-package")
                fresh, fresh_cost = self.focus()
                self.assertNotEqual(fresh, before)
                self.assertIn(f"Reason for {changed}", fresh)
                fallback, fallback_cost = self.focus("--index", self.index)
                self.assertEqual(fallback, fresh)
                self.assertEqual(fallback_cost["index"], "stale")
                for key in ("available", "read", "relevant", "words", "budget"):
                    self.assertEqual(fallback_cost[key], fresh_cost[key], key)
                self.index.unlink()
                (self.root / "docs" / "ai" / "decisions" / f"{changed}.md").unlink()

    def test_retirement_cache_corruption_and_deleted_index_never_restore_a_fix(self):
        self.build_index()
        decisions.retire_decision(self.root, "driver", "Fixed upstream")
        before, cost = self.focus("--index", self.index)
        self.assertNotIn("Default driver produced", before)
        self.assertEqual(cost["index"], "stale")
        self.assertEqual(cost["inactive_decisions"], 1)
        self.index.unlink()
        self.build_index()
        current, cost = self.focus("--index", self.index)
        self.assertEqual(cost["index"], "used")
        self.assertEqual(current, before)
        self.index.write_bytes(b"corrupt")
        for _ in range(2):
            current, cost = self.focus("--index", self.index)
            self.assertEqual(cost["index"], "stale")
            self.assertEqual(current, before)
            self.index.unlink(missing_ok=True)

    def test_restoring_mtime_cannot_hide_a_same_length_task_change(self):
        self.write_decision("rerouted", "other-package")
        path = self.root / "docs/ai/decisions/rerouted.md"
        self.build_index()
        stamp = path.stat()
        self.write_decision("rerouted", "linux-package")
        self.assertEqual(stamp.st_size, path.stat().st_size)
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        brief, cost = self.focus("--index", self.index)
        self.assertEqual(cost["index"], "stale")
        self.assertIn("Reason for rerouted", brief)

    def test_index_must_be_new_and_outside_project(self):
        for path in (self.root / "memory.json", "memory.json"):
            with self.subTest(path=path):
                result = self.cli("memory_index.py", path)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "memory.json").exists())
        self.index.write_bytes(b"keep existing contents\n")
        result = self.cli("memory_index.py", self.index)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.index.read_bytes(), b"keep existing contents\n")
