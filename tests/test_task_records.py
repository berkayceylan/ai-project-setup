"""Exercise optional named checkpoints in disposable projects."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from cli_support import run_cli, symlink_or_skip


SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import task_records
finally:
    sys.path.pop(0)


VALUES = {
    "title": "Résumé report", "scope": "Prepare report totals.",
    "constraints": "Keep the source table intact.", "decisions": "Use the revised source table.",
    "acceptance": "Verify totals against the source.", "next": "Compare remaining rows.",
    "status": "active", "references": "docs/source.md — Source table for verification.",
}


class TaskRecordTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name) / "sample project"
        self.root.mkdir()
        self.directory = self.root / "docs" / "ai" / "tasks"
        self.record = self.directory / "report.md"

    def save(self, task_id="report", expected="new", **changes):
        return task_records.save(self.root, task_id, VALUES | changes, expected)

    def cli(self, *args):
        return run_cli([sys.executable, str(SCRIPTS / "task_records.py"), str(self.root), *args],
                       capture_output=True, encoding="utf-8", timeout=10)

    def test_discovery_is_read_only_when_optional_directory_is_missing(self):
        self.assertEqual(task_records.available(self.root), {})
        self.assertEqual(self.cli("list").stdout, "")
        with self.assertRaisesRegex(ValueError, "Available tasks: none"):
            task_records.select(self.root, "missing")
        with self.assertRaises(FileNotFoundError):
            task_records.load(self.root, "missing")
        with self.assertRaisesRegex(ValueError, "stale revision"):
            self.save(expected="0" * 64)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_round_trip_new_revision_update_and_unchanged_write(self):
        first = self.save()
        self.assertEqual(task_records.load(self.root, "report"), (VALUES, first))
        self.assertEqual(first, hashlib.sha256(self.record.read_bytes()).hexdigest())
        self.assertEqual(task_records.available(self.root), {"report": VALUES["title"]})

        updated = self.save(expected=first, status="blocked")
        self.assertNotEqual(first, updated)
        self.assertEqual(task_records.load(self.root, "report"), (VALUES | {"status": "blocked"}, updated))
        os.utime(self.record, (946684800, 946684800))
        modified = self.record.stat().st_mtime_ns
        self.assertEqual(self.save(expected=updated, status="blocked"), updated)
        self.assertEqual(self.record.stat().st_mtime_ns, modified)
        self.assertEqual(list(self.directory.iterdir()), [self.record])

    def test_select_names_title_matches_and_reports_choices(self):
        self.save()
        self.save("report-review", title="Budget review")
        self.assertEqual(task_records.select(self.root, "report"), "report")
        self.assertEqual(task_records.select(self.root, "RÉSUMÉ"), "report")
        self.assertEqual(task_records.select(self.root, "Budget"), "report-review")
        with self.assertRaisesRegex(ValueError, r"multiple tasks match.*report.*report-review"):
            task_records.select(self.root, "rep")
        with self.assertRaisesRegex(ValueError, r"no task matches.*Available tasks: report.*report-review"):
            task_records.select(self.root, "unknown")
        with self.assertRaisesRegex(ValueError, "provide a task ID"):
            task_records.select(self.root, " ")

    def test_resolve_reads_each_needed_file_once_and_refreshes_next_call(self):
        first = self.save()
        self.save(task_id="other", title="Other work")
        for query, reads in (("report", 1), ("RÉSUMÉ", 2)):
            with patch.object(task_records, "read_record", wraps=task_records.read_record) as observed:
                self.assertEqual(task_records.resolve(self.root, query), ("report", VALUES, first))
            self.assertEqual(observed.call_count, reads)
            self.assertEqual(sum(call.args[0] == self.record for call in observed.call_args_list), 1)
        newer = self.save(expected=first, status="blocked")
        _, updated, digest = task_records.resolve(self.root, "report")
        self.assertEqual((updated["status"], digest), ("blocked", newer))
        with self.assertRaisesRegex(ValueError, "stale revision"):
            self.save(expected=first, status="done")

    def test_exact_lookup_does_not_read_an_unrelated_malformed_record(self):
        self.save()
        other = self.directory / "unrelated.md"
        other.write_text("# Manual notes\n", encoding="utf-8")
        original = other.read_bytes()

        self.assertEqual(task_records.select(self.root, "report"), "report")
        self.assertEqual(task_records.load(self.root, "report")[0], VALUES)
        with self.assertRaisesRegex(ValueError, "unrecognized task checkpoint"):
            task_records.available(self.root)
        self.assertEqual(other.read_bytes(), original)

    def test_invalid_ids_and_fields_do_not_create_task_directory(self):
        for task_id in ("", "../report", "a/b", "a\\b", "Report", "report.md", "draft--report",
                        "draft-", "con", "lpt1", "a" * 65):
            with self.subTest(task_id=task_id), self.assertRaisesRegex(ValueError, "invalid task ID"):
                self.save(task_id)
        for changes in ({"title": " "}, {"scope": "first\nsecond"}, {"next": "work\x00"},
                        {"status": "maybe"}, {"extra": "unexpected"}, {"references": None}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.save(**changes)
        with self.assertRaises(ValueError):
            self.save(expected="made-up")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_case_collision_is_refused_and_preserved(self):
        self.directory.mkdir(parents=True)
        alternate = self.directory / "Report.MD"
        alternate.write_bytes(b"Manual checkpoint.\n")
        with self.assertRaisesRegex(ValueError, "filename collision"):
            self.save()
        with self.assertRaisesRegex(ValueError, "filename collision"):
            task_records.load(self.root, "report")
        self.assertEqual(alternate.read_bytes(), b"Manual checkpoint.\n")
        self.assertEqual(list(self.directory.iterdir()), [alternate])

    def test_stale_revision_preserves_a_valid_manual_edit(self):
        initial = self.save()
        manual = self.record.read_bytes().replace(b"Compare remaining rows.", b"Review the totals manually.")
        self.record.write_bytes(manual)
        edits, current = task_records.load(self.root, "report")
        self.assertEqual(edits["next"], "Review the totals manually.")
        self.assertNotEqual(current, initial)
        for expected in ("new", initial):
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, "stale revision"):
                self.save(expected=expected, status="done")
            self.assertEqual(self.record.read_bytes(), manual)
        task_records.save(self.root, "report", edits | {"status": "blocked"}, current)
        self.assertEqual(task_records.load(self.root, "report")[0]["next"], edits["next"])

    def test_custom_content_is_never_replaced_even_with_its_current_revision(self):
        self.save()
        custom = self.record.read_bytes() + b"\n## Additional notes\n\nKeep this discussion.\n"
        self.record.write_bytes(custom)
        with self.assertRaisesRegex(ValueError, "unrecognized task checkpoint"):
            self.save(expected=hashlib.sha256(custom).hexdigest(), status="done")
        self.assertEqual(self.record.read_bytes(), custom)
        self.assertEqual(list(self.directory.iterdir()), [self.record])

    def test_windows_line_endings_round_trip(self):
        self.save()
        original = self.record.read_bytes().replace(b"\n", b"\r\n")
        self.record.write_bytes(original)
        values, current = task_records.load(self.root, "report")
        self.assertEqual(values, VALUES)
        self.assertEqual(current, self.save(expected=current))
        self.assertEqual(self.record.read_bytes(), original)
        self.save(expected=current, status="done")
        self.assertEqual(self.record.read_bytes(), original.replace(b"active", b"done"))

    def test_refuses_linked_task_directory(self):
        outside = self.root / "outside"
        outside.mkdir()
        self.directory.parent.mkdir(parents=True)
        symlink_or_skip(self.directory, outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "refusing symlink or junction"):
            self.save()
        with self.assertRaisesRegex(ValueError, "refusing symlink or junction"):
            task_records.available(self.root)
        self.assertEqual(list(outside.iterdir()), [])

    def test_refuses_task_file_symlink(self):
        self.directory.mkdir(parents=True)
        outside = self.root / "outside.md"
        outside.write_bytes(b"Keep these external notes.\n")
        symlink_or_skip(self.record, outside)
        with self.assertRaisesRegex(ValueError, "refusing symlink or junction"):
            self.save()
        with self.assertRaisesRegex(ValueError, "refusing symlink or junction"):
            task_records.load(self.root, "report")
        self.assertEqual(outside.read_bytes(), b"Keep these external notes.\n")

    def test_lock_is_exclusive_and_released_after_exception(self):
        lock = self.root / ".handoff.lock"
        with self.assertRaisesRegex(RuntimeError, "simulated failure"):
            with task_records.locked(self.root, "handoff"):
                self.assertTrue(lock.is_dir())
                with patch.object(task_records, "LOCK_WAIT", 0):
                    with self.assertRaisesRegex(ValueError, "write lock is busy"):
                        with task_records.locked(self.root, "handoff"):
                            self.fail("second writer acquired the lock")
                raise RuntimeError("simulated failure")
        self.assertFalse(lock.exists())
        with task_records.locked(self.root, "handoff"):
            self.assertTrue(lock.is_dir())
        with self.assertRaisesRegex(ValueError, "invalid task ID"):
            with task_records.locked(self.root, "../lock"):
                self.fail("invalid lock name was accepted")

    def test_two_concurrent_writers_cannot_use_the_same_old_revision(self):
        initial = self.save()
        ready = Barrier(2, timeout=5)

        def write(status):
            ready.wait()
            try:
                return status, self.save(expected=initial, status=status)
            except ValueError as error:
                self.assertIn("stale revision", str(error))
                return None

        with ThreadPoolExecutor(max_workers=2) as workers:
            outcomes = list(workers.map(write, ("blocked", "done")))
        winners = [outcome for outcome in outcomes if outcome is not None]
        self.assertEqual(len(winners), 1)
        status, current = winners[0]
        self.assertEqual(task_records.load(self.root, "report"), (VALUES | {"status": status}, current))
        self.assertEqual(list(self.directory.iterdir()), [self.record])

    def test_concurrent_manual_creation_never_gets_overwritten(self):
        manual = b"A manual checkpoint created while the new record is being prepared.\n"
        original_write = task_records.write_record

        def late_create(path, data):
            path.write_bytes(manual)
            return original_write(path, data)

        with patch.object(task_records, "write_record", late_create), self.assertRaises(FileExistsError):
            self.save()
        self.assertEqual(self.record.read_bytes(), manual)
        self.assertEqual(list(self.directory.iterdir()), [self.record])

    def test_concurrent_manual_update_never_gets_overwritten(self):
        first = self.save()
        manual = b"A manual version written while an update is being prepared.\n"
        original_read = task_records.read_record
        read_count = 0

        def late_edit(path):
            nonlocal read_count
            read_count += 1
            if read_count == 2:
                path.write_bytes(manual)
            return original_read(path)

        with patch.object(task_records, "read_record", late_edit):
            with self.assertRaisesRegex(ValueError, "task file changed during update"):
                self.save(expected=first, status="done")
        self.assertEqual(self.record.read_bytes(), manual)
        self.assertEqual(list(self.directory.iterdir()), [self.record])

    def test_cli_has_help_and_explicit_save_then_read(self):
        help_result = self.cli("--help")
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("{list,show,save}", help_result.stdout)
        self.assertEqual(list(self.root.iterdir()), [])
        fields = [arg for key, value in VALUES.items() for arg in (f"--{key}", value)]
        saved = self.cli("save", "--id", "report", "--expect", "new", *fields)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        shown = self.cli("show", "Résumé")
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn(f"Revision: {saved.stdout.strip()}", shown.stdout)
        self.assertIn(VALUES["references"], shown.stdout)
        self.assertEqual(self.cli("list").stdout, "report\tRésumé report\n")
