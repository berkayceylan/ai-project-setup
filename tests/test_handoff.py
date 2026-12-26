"""Exercise the session handoff and resume workflow through the CLI."""

import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest

from cli_support import run_cli, symlink_or_skip


SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"
FIELDS = {
    "done": "Finished the initial energy report.",
    "pending": "Review the final section.",
    "failed": "No failed checks.",
    "issues": "No open issues.",
    "changed": "Updated docs/report.md.",
    "next": "Check the reported totals.",
    "verify": "Compare totals with the source table.",
}


class HandoffTest(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name) / "sample project"
        self.root.mkdir()
        self.records = self.root / "docs" / "ai"
        self.latest = self.records / "HANDOFF.md"
        self.archive = self.records / "archive"

    def run_script(self, script, *args):
        return run_cli(
            [sys.executable, str(SCRIPTS / script), str(self.root), *args],
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )

    def test_unconfirmed_save_never_reports_success(self):
        from unittest.mock import patch
        with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            import handoff
        with patch.object(handoff, "replace_record", return_value="Created handoff"):
            with self.assertRaisesRegex(ValueError, "save unconfirmed"):
                handoff.checkpoint(self.root, handoff.render(FIELDS))
        self.assertFalse(self.latest.exists())

    def handoff(self, *args, **changes):
        fields = [arg for key, value in (FIELDS | changes).items()
                  for arg in (f"--{key}", value)]
        return self.run_script("handoff.py", *fields, *args)

    def write_handoff(self, **changes):
        result = self.handoff("--write", **changes)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_preview_renders_without_creating_files(self):
        result = self.handoff()

        self.assertEqual(result.returncode, 0, result.stderr)
        for value in FIELDS.values():
            self.assertIn(value, result.stdout)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_first_write_and_identical_rerun(self):
        self.write_handoff()
        initial = self.latest.read_bytes()
        for value in FIELDS.values():
            self.assertIn(value.encode("utf-8"), initial)
        self.assertEqual(list(self.archive.glob("*.md")), [])
        os.utime(self.latest, (946684800, 946684800))
        modified = self.latest.stat().st_mtime_ns
        before = set(self.root.rglob("*"))

        self.write_handoff()

        self.assertEqual(self.latest.read_bytes(), initial)
        self.assertEqual(self.latest.stat().st_mtime_ns, modified)
        self.assertEqual(set(self.root.rglob("*")), before)

    def test_changed_handoff_archives_previous_bytes_and_resumes_latest(self):
        self.write_handoff()
        initial = self.latest.read_bytes()
        work = self.records / "WORK.md"
        work.write_bytes(b"Keep the existing work notes.\r\n")
        self.archive.mkdir(exist_ok=True)
        notes = self.archive / "notes.md"
        notes.write_bytes(b"Keep the older archive notes.\r\n")
        updated = "Completed the revised energy report."

        self.write_handoff(done=updated)

        snapshots = set(self.archive.glob("*.md")) - {notes}
        self.assertEqual(len(snapshots), 1)
        self.assertEqual(snapshots.pop().read_bytes(), initial)
        self.assertEqual(work.read_bytes(), b"Keep the existing work notes.\r\n")
        self.assertEqual(notes.read_bytes(), b"Keep the older archive notes.\r\n")
        self.assertIn(updated, self.latest.read_text(encoding="utf-8"))
        resume = self.run_script("context.py", "--task", "resume")
        self.assertEqual(resume.returncode, 0, resume.stderr)
        self.assertIn(updated, resume.stdout)
        self.assertNotIn(FIELDS["done"], resume.stdout)
        self.assertNotIn("Keep the older archive notes.", resume.stdout)

    def test_scaffold_handoff_can_be_updated_after_windows_checkout(self):
        result = self.run_script("scaffold.py", "--goal", "Prepare a project", "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        original = self.latest.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8")
        self.latest.write_bytes(original)
        self.write_handoff()
        self.assertEqual(next(self.archive.glob("*.md")).read_bytes(), original)

    @unittest.skipUnless(os.name == "posix", "requires POSIX file permissions")
    def test_checkpoint_preserves_latest_mode_and_limits_snapshot_mode(self):
        for mode in (0o600, 0o640, 0o644):
            with self.subTest(mode=oct(mode)):
                self.write_handoff(done=f"Initial record for mode {oct(mode)}.")
                original = self.latest.read_bytes()
                self.latest.chmod(mode)
                snapshots_before = set(self.archive.glob("*.md"))

                self.write_handoff(done=f"Updated record for mode {oct(mode)}.")

                snapshots = set(self.archive.glob("*.md")) - snapshots_before
                self.assertEqual(len(snapshots), 1)
                snapshot = snapshots.pop()
                self.assertEqual(snapshot.read_bytes(), original)
                self.assertEqual(stat.S_IMODE(snapshot.stat().st_mode) & ~mode, 0)
                self.assertEqual(stat.S_IMODE(self.latest.stat().st_mode), mode)

    def test_refuses_unmanaged_handoff(self):
        self.records.mkdir(parents=True)
        initial = b"Manual session notes.\r\n"
        self.latest.write_bytes(initial)
        before = set(self.root.rglob("*"))

        result = self.handoff("--write")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.latest.read_bytes(), initial)
        self.assertEqual(set(self.root.rglob("*")), before)

    def test_revision_prevents_a_second_session_from_replacing_newer_work(self):
        self.assertEqual(self.run_script("handoff.py", "--revision").stdout.strip(), "new")
        self.assertFalse(self.records.exists())
        self.assertEqual(self.handoff("--write", "--expect", "new").returncode, 0)
        first = self.run_script("handoff.py", "--revision").stdout.strip()
        self.assertEqual(len(first), 64)
        self.assertEqual(self.handoff("--write", "--expect", first, done="First session").returncode, 0)
        before = self.latest.read_bytes()
        for stale in (first, "new"):
            result = self.handoff("--write", "--expect", stale, done="Other session")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("revision changed", result.stderr)
            self.assertEqual(before, self.latest.read_bytes())
        self.assertEqual(len(list(self.archive.glob("*.md"))), 1)

    def test_refuses_blank_fields_without_changing_latest(self):
        self.write_handoff()
        initial = self.latest.read_bytes()
        before = set(self.root.rglob("*"))

        for field in FIELDS:
            with self.subTest(field=field):
                result = self.handoff("--write", **{field: "  "})

                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.latest.read_bytes(), initial)
                self.assertEqual(set(self.root.rglob("*")), before)

    def test_refuses_symlinked_archive(self):
        self.write_handoff()
        initial = self.latest.read_bytes()
        if self.archive.is_dir():
            self.archive.rmdir()
        outside = self.root.with_name("outside")
        outside.mkdir()
        symlink_or_skip(self.archive, outside, target_is_directory=True)
        link_target = self.archive.readlink()
        before = set(self.root.rglob("*"))

        result = self.handoff("--write", done="Updated session result.")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.latest.read_bytes(), initial)
        self.assertEqual(self.archive.readlink(), link_target)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(set(self.root.rglob("*")), before)
