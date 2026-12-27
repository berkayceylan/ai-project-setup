"""Exercise requirement history in disposable projects."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from cli_support import run_cli, symlink_or_skip


SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    from requirements import current, history, tasks
finally:
    sys.path.pop(0)


DOCUMENT = """# Requirement history
<!-- ai-project-setup:requirements-v1 -->

## build @ 1
- **State** — active
- **Text** — Build the résumé.
"""


class RequirementTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.outside = Path(temporary.name) / "outside"
        self.root = Path(temporary.name) / "sample project"
        self.root.mkdir()
        self.directory = self.root / "docs" / "ai" / "requirements"
        self.record = self.directory / "report.md"

    def cli(self, *args, scripts=SCRIPTS):
        return run_cli([sys.executable, "-B", "-S", str(scripts / "requirements.py"), str(self.root), *args],
                       capture_output=True, encoding="utf-8", timeout=10)

    def save(self, *args, task="report", check="build", expected="new", text="Build the résumé."):
        return self.cli("set", "--task", task, "--id", check, "--expect", expected, "--text", text, *args)

    def assert_saved(self, result, revision):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, f"{revision}\n")

    def test_optional_reads_and_help_leave_project_unchanged(self):
        helpers = self.root / "helpers"
        helpers.mkdir()
        for filename in ("requirements.py", "task_records.py", "portable.py"):
            shutil.copyfile(SCRIPTS / filename, helpers / filename)
        help_result = self.cli("--help", scripts=helpers)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("{set,list}", help_result.stdout)
        listing = self.cli("list", "--task", "report", scripts=helpers)
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertEqual(listing.stdout, "")
        self.assertEqual(history(self.root, "report"), [])
        self.assertEqual(current(self.root, "report"), {})
        self.assertEqual(tasks(self.root), [])
        self.assertEqual(list(self.root.iterdir()), [helpers])
        self.assertFalse((helpers / "__pycache__").exists())

    def test_updates_are_per_check_and_task(self):
        self.assert_saved(self.save(), 1)
        original = self.record.read_bytes()
        self.assertEqual(original, DOCUMENT.encode("utf-8"))
        self.assert_saved(self.save("--target", "release.candidate", expected="1", text="Build the PDF."), 2)
        self.assertTrue(self.record.read_bytes().startswith(original))
        self.assert_saved(self.save(check="Format_1", text="Check the formatting."), 1)
        self.assert_saved(self.save("--retire", expected="2", text="The PDF was removed."), 3)
        latest = current(self.root, "report")
        self.assertEqual(list(latest), ["Format_1", "build"])
        self.assertEqual(latest["build"], {"task": "report", "id": "build", "revision": 3,
                                           "text": "The PDF was removed.", "state": "retired", "target": None})
        entries = history(self.root, "report")
        self.assertEqual([(entry["id"], entry["revision"]) for entry in entries],
                         [("build", 1), ("build", 2), ("Format_1", 1), ("build", 3)])
        self.assertEqual(entries[1]["target"], "release.candidate")
        self.assert_saved(self.save(task="other"), 1)
        self.assertEqual(tasks(self.root), ["other", "report"])
        self.assertEqual(current(self.root, "other")["build"]["revision"], 1)
        self.assertEqual(current(self.root, "report"), latest)
        self.assertFalse((self.directory.parent / "tasks").exists())
        self.assertEqual(self.cli("list", "--task", "report", "--history").stdout.count("## "), 4)
        listing = self.cli("list", "--task", "report")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertNotIn("Build the PDF.", listing.stdout)
        self.assertIn("retired", listing.stdout)

    def test_sync_avoids_revising_an_unchanged_criterion_and_rejects_stale_writes(self):
        self.assert_saved(self.save("--if-changed"), 1)
        before = self.record.stat().st_mtime_ns
        self.assert_saved(self.save("--if-changed", expected="1"), 1)
        self.assertEqual(self.record.stat().st_mtime_ns, before)
        self.assertEqual(len(history(self.root, "report")), 1)
        self.assert_saved(self.save("--if-changed", "--target", "linux", expected="1"), 2)
        self.assertEqual(self.save("--if-changed", "--target", "linux", expected="1").returncode, 2)
        self.assert_saved(self.save("--if-changed", "--target", "linux", expected="2"), 2)
        self.assert_saved(self.save("--if-changed", "--target", "linux", expected="2", text="New"), 3)
        self.assert_saved(self.save("--if-changed", "--target", "linux", "--retire",
                                    expected="3", text="New"), 4)
        self.assert_saved(self.save("--target", "linux", "--retire", expected="4", text="New"), 5)

    def test_two_writers_with_same_expected_revision_cannot_both_update(self):
        self.assert_saved(self.save(), 1)
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda text: self.save(expected="1", text=text), ("First", "Second")))
        self.assertEqual(sorted(result.returncode for result in results), [0, 2])
        for result in results:
            if result.returncode:
                self.assertIn("stale revision", result.stderr)
        self.assertEqual(len(history(self.root, "report")), 2)
        original = self.record.read_bytes()
        self.assertIn("stale revision", self.save().stderr)
        self.assertEqual(self.record.read_bytes(), original)
        self.assertEqual(list(self.directory.iterdir()), [self.record])

    def test_crlf_history_is_preserved(self):
        self.directory.mkdir(parents=True)
        original = DOCUMENT.replace("\n", "\r\n").encode("utf-8")
        self.record.write_bytes(original)
        self.assert_saved(self.save(expected="1", text="New text."), 2)
        appended = self.record.read_bytes()
        self.assertTrue(appended.startswith(original + b"\r\n"))
        self.assertTrue(appended.endswith(b"New text.\r\n"))
        self.assertEqual(len(history(self.root, "report")), 2)

    def test_invalid_inputs_leave_no_files(self):
        for fields in ({"task": "../outside"}, {"check": "a/b"}, {"expected": "0"},
                       {"expected": "01"}, {"expected": "1"}, {"text": "a\nb"}, {"text": " "}):
            with self.subTest(fields=fields):
                self.assertEqual(self.save(**fields).returncode, 2)
        self.assertEqual(self.save("--target", " ").returncode, 2)
        self.assertEqual(self.cli("list", "--task", "../outside").returncode, 2)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_corrupt_or_out_of_sequence_history_is_preserved(self):
        self.directory.mkdir(parents=True)
        invalid_documents = (
            b"Unmanaged notes\n",
            DOCUMENT.replace("build @ 1", "build @ 2").encode("utf-8"),
            DOCUMENT.replace("**Text**", "**Other**").encode("utf-8"),
            DOCUMENT.encode("utf-8") + b"\xff",
        )
        for invalid in invalid_documents:
            with self.subTest(invalid=invalid):
                self.record.write_bytes(invalid)
                self.assertIn("unrecognized requirement history", self.cli("list", "--task", "report").stderr)
                self.assertEqual(self.save(expected="1").returncode, 2)
                self.assertEqual(self.record.read_bytes(), invalid)

    def test_case_collision_is_refused(self):
        self.directory.mkdir(parents=True)
        alternate = self.directory / "Report.MD"
        alternate.write_bytes(b"Keep this file.\n")
        for result in (self.cli("list", "--task", "report"), self.save()):
            self.assertIn("filename collision", result.stderr)
        with self.assertRaisesRegex(ValueError, "filename collision"):
            tasks(self.root)
        self.assertEqual(alternate.read_bytes(), b"Keep this file.\n")

    def test_linked_directory_is_refused(self):
        self.outside.mkdir()
        self.directory.parent.mkdir(parents=True)
        symlink_or_skip(self.directory, self.outside, target_is_directory=True)
        for result in (self.cli("list", "--task", "report"), self.save()):
            self.assertIn("refusing symlink or junction", result.stderr)
        with self.assertRaisesRegex(ValueError, "refusing symlink or junction"):
            tasks(self.root)
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_linked_record_is_refused(self):
        self.outside.write_bytes(DOCUMENT.encode("utf-8"))
        self.directory.mkdir(parents=True)
        symlink_or_skip(self.record, self.outside)
        for result in (self.cli("list", "--task", "report"), self.save()):
            self.assertIn("refusing symlink or junction", result.stderr)
        with self.assertRaisesRegex(ValueError, "refusing symlink or junction"):
            tasks(self.root)
        self.assertEqual(self.outside.read_bytes(), DOCUMENT.encode("utf-8"))
