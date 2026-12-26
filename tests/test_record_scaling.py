"""Exercise bounded mapping and count listings in full memory reads."""

from collections import Counter
import csv
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from cli_support import symlink_or_skip
from test_assessment import snapshot
from test_discovery import SCRIPTS, WorkspaceTest

sys.path.insert(0, str(SCRIPTS))
try:
    import audit
    import record_map
    import requirements
    import task_records
    import verification
finally:
    sys.path.pop(0)


class MappedTableScalingTest(WorkspaceTest):
    def setUp(self):
        super().setUp()
        self.source = self.base / "records.json"
        self.table = self.root / "06_Queue/_state.csv"
        sample = SCRIPTS.parent / "assets/records.example.json"
        self.mapping = json.loads(sample.read_text(encoding="utf-8"))

    def run_map(self, script, *args, code=0):
        self.source.write_text(json.dumps(self.mapping), encoding="utf-8")
        return self.cli(script, "--map", str(self.source), *args, code=code)

    def test_large_quoted_rows_and_duplicate_after_focused_match(self):
        note = 'é' * 131_070 + '\r\n"'
        self.assertEqual(len(note), 131_073)
        with self.table.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["slug", "stage", "folder", "notes"])
            writer.writerow(["alpha", "Needs review", "alpha", note])
            for index in range(19):
                writer.writerow([f"other-{index}", "Queued", "other", note])
        self.assertGreater(self.table.stat().st_size, 4 * 1024 * 1024)
        args = ("--focus", "ALPHA")
        expected = json.loads(self.run_map("context.py", *args))
        self.assertEqual(expected["task_count"], 20)
        self.assertEqual(expected["task"], {"id": "alpha", "status": "Needs review",
                                           "verification": "06_Queue/alpha/review.md"})
        before = snapshot(self.base)
        result = json.loads(self.cli("adopt.py", "--map", str(self.source), *args))
        self.assertEqual(result["context"], expected)
        self.assertEqual(snapshot(self.base), before)
        with self.table.open("ab") as stream:
            stream.write(b"ALPHA,New,alpha,\r\n")
        self.assertIn("duplicate task ID", self.run_map("context.py", *args, code=2))

    def test_byte_budget_uses_exact_size_and_requires_a_positive_integer(self):
        raw = b"\xef\xbb\xbfslug,stage,folder\ralpha,Queued,alpha\r"
        self.table.write_bytes(raw)
        for invalid in (False, 0, -1, "64", 4.5, None):
            with self.subTest(invalid=invalid):
                self.mapping["tasks"]["max_bytes"] = invalid
                self.assertIn("max_bytes must be a positive integer", self.run_map("context.py", code=2))
        self.mapping["tasks"]["max_bytes"] = len(raw) - 1
        self.assertIn(f"exceeds {len(raw) - 1} bytes", self.run_map("adopt.py", code=2))
        self.mapping["tasks"]["max_bytes"] = len(raw)
        self.assertEqual(json.loads(self.run_map("context.py"))["task_count"], 1)

    def test_stream_detects_growth_beyond_byte_budget(self):
        raw = b"slug,stage,folder\nalpha,Queued,alpha\n"
        self.table.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "exceeds .* bytes"):
            with record_map.open_csv(self.table, len(raw)) as stream:
                with self.table.open("ab") as append:
                    append.write(b"bravo,Queued,bravo\n")
                list(record_map.csv_rows(stream))

    def test_change_within_budget_cannot_confirm_old_lookup(self):
        with self.assertRaisesRegex(ValueError, "changed during reading"):
            with record_map.open_csv(self.table, 1_000_000) as stream:
                list(record_map.csv_rows(stream))
                with self.table.open("ab") as append:
                    append.write(b"charlie,Queued,charlie\n")

    def test_encoding_format_and_multiline_size_fail_with_distinct_diagnostics(self):
        self.source.write_text(json.dumps(self.mapping), encoding="utf-8")
        limit = record_map.MAX_CSV_RECORD_CHARS
        previous = csv.field_size_limit()
        for raw, error in (
            (b"\xff", "invalid UTF-8 encoding"),
            (b'alpha,Queued,alpha,"unclosed\nline\n', "invalid mapped CSV format"),
            (b"alpha,Queued\n", "irregular CSV row"),
            (b"alpha,Queued,alpha," + b"x" * limit, "record exceeds .* characters"),
            (b'alpha,Queued,alpha,"' + b"x\n" * (limit // 2), "record exceeds .* characters"),
        ):
            with self.subTest(error=error, size=len(raw)):
                self.table.write_bytes(b"slug,stage,folder,notes\n" + raw)
                with self.assertRaisesRegex(ValueError, error):
                    record_map.mapped(self.root, self.source)
                self.assertEqual(csv.field_size_limit(), previous)

    def test_mapped_csv_symlink_is_not_read(self):
        self.table.unlink()
        outside = self.base / "outside.csv"
        outside.write_bytes(b"slug,stage,folder\nalpha,Queued,alpha\n")
        symlink_or_skip(self.table, outside)
        self.assertIn("linked record paths", self.run_map("context.py", code=2))


class MemoryListingTest(WorkspaceTest):
    def setUp(self):
        super().setUp()
        self.root = self.root.resolve()
        self.task_dir = self.root / "docs/ai/tasks"
        self.requirement_dir = self.root / "docs/ai/requirements"
        self.task_dir.mkdir(parents=True)
        self.requirement_dir.mkdir()
        self.checkpoint = {key: "Review fixture." for key in task_records.LABELS}
        self.checkpoint["status"] = "done"

    def write_task(self, task):
        path = self.task_dir / f"{task}.md"
        path.write_text(task_records.render(self.checkpoint), encoding="utf-8")
        return path

    def write_requirement(self, task, filename=None):
        path = self.requirement_dir / (filename or f"{task}.md")
        requirement = {"id": "build", "revision": 1, "state": "active",
                       "text": "Check the build output.", "target": None, "task": task}
        path.write_text(requirements.HEADER + requirements.render(requirement) + "\n", encoding="utf-8")
        return path

    def test_full_report_and_audit_list_each_record_directory_once(self):
        size = 160
        for index in range(size):
            task = f"task-{index:03d}"
            self.write_task(task)
            self.write_requirement(task)
        calls = Counter()
        original = Path.iterdir

        def tracked(path):
            calls[path] += 1
            return original(path)

        findings, warnings = [], []
        with patch.object(Path, "iterdir", tracked):
            rows = verification.report(self.root)
            self.assertEqual(len(rows), size)
            self.assertTrue(all(row["status"] == "pending" for row in rows))
            self.assertEqual(calls[self.requirement_dir], 1)
            calls.clear()
            audit.audit_memory(self.root, lambda *row: findings.append(row),
                               lambda *row: warnings.append(row), None, {})
        self.assertEqual(calls[self.task_dir], 1)
        self.assertEqual(calls[self.requirement_dir], 1)
        self.assertEqual(findings, [])
        self.assertEqual(len(warnings), size)
        self.assertTrue(all(row[0] == "completion-evidence" for row in warnings))

    def test_full_reads_refuse_case_mismatches_and_continue_other_task_checks(self):
        self.write_task("kept-task")
        alternate = self.task_dir / "Other-Task.MD"
        alternate.write_text(task_records.render(self.checkpoint), encoding="utf-8")
        self.write_requirement("other-task", "Other-Task.MD")
        with self.assertRaisesRegex(ValueError, "filename collision"):
            verification.report(self.root)
        findings, warnings = [], []
        audit.audit_memory(self.root, lambda *row: findings.append(row),
                           lambda *row: warnings.append(row), None, {})
        self.assertEqual({row[0] for row in findings}, {"evidence-integrity", "task-integrity"})
        self.assertEqual([row[1] for row in warnings], ["docs/ai/tasks/kept-task.md"])

    def test_inventory_refresh_detects_changed_spelling(self):
        original = self.write_task("task")
        inventory = {}
        task_records.load(self.root, "task", inventory=inventory)
        earlier = self.task_dir.stat()
        temporary = original.rename(self.task_dir / "temporary-name")
        temporary.rename(self.task_dir / "Task.MD")
        os.utime(self.task_dir, ns=(earlier.st_atime_ns, earlier.st_mtime_ns + 2_000_000_000))
        with self.assertRaisesRegex(ValueError, "filename collision"):
            task_records.load(self.root, "task", inventory=inventory)

    def test_full_reads_refuse_symlinked_records(self):
        other = self.base / "unrelated.md"
        other.write_text("Unrelated file.\n", encoding="utf-8")
        symlink_or_skip(self.requirement_dir / "task.md", other)
        symlink_or_skip(self.task_dir / "task.md", other)
        findings = []
        audit.audit_memory(self.root, lambda *row: findings.append(row), self.fail, None, {})
        self.assertEqual({row[0] for row in findings}, {"evidence-integrity", "task-integrity"})
        self.assertTrue(all("symlink or junction" in row[2] for row in findings))


if __name__ == "__main__":
    unittest.main()
