"""Literal text, safe staging and recovery in a disposable project."""

import hashlib
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup/scripts"
sys.path.insert(0, str(SCRIPTS))
import safe_edit
import task_records
sys.path.pop(0)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class SafeEditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "draft.md"
        self.original = b"Keep owner edits\r\n"
        self.file.write_bytes(self.original)

    def cli(self, *args, data=b""):
        return subprocess.run([sys.executable, "-B", "-S", str(SCRIPTS / "safe_edit.py"),
                               self.root, self.file.name, *args], input=data, capture_output=True,
                              cwd=self.root, timeout=15)

    def test_exact_literal_and_revision(self):
        before = self.cli()
        self.assertEqual(before.stdout.strip().decode(), sha(self.original))
        mode = stat.S_IMODE(self.file.stat().st_mode)
        data = "例\r\n`touch EXPANDED` $(touch EXPANDED) $HOME\r\n".encode()
        result = self.cli("--expect", sha(self.original), "--sha256", sha(data), "--write", data=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(sha(data).encode(), result.stdout)
        self.assertEqual(self.file.read_bytes(), data)
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), mode)
        self.assertEqual(list(self.root.iterdir()), [self.file])
        self.assertEqual(safe_edit.apply(self.root, self.file.name, data, sha(data), sha(data)), "unchanged")

    def test_reject_incomplete_stale_and_nontext(self):
        for data, original, staged in [(b"", self.original, b""), (b"partial", self.original, b"partial!"),
                                      (b"text", b"stale", b"text"), (b"\0", self.original, b"\0"),
                                      (b"\xff", self.original, b"\xff"), (b" \n", self.original, b" \n")]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                safe_edit.apply(self.root, self.file.name, data, sha(original), sha(staged))
            self.assertEqual(self.file.read_bytes(), self.original)
        self.assertEqual(list(self.root.iterdir()), [self.file])

    def test_verify_stage_and_recover_from_replace_failure(self):
        real_read = task_records.read_record

        def truncated(path):
            data, info = real_read(path)
            return data[:-1], info

        for failure, error in [(mock.patch.object(task_records, "read_record", truncated), ValueError),
                               (mock.patch("os.replace", side_effect=OSError("busy")), OSError)]:
            with failure, self.assertRaises(error):
                safe_edit.apply(self.root, self.file.name, b"next", sha(self.original), sha(b"next"))
            self.assertEqual(self.file.read_bytes(), self.original)
            self.assertEqual(list(self.root.iterdir()), [self.file])

    def test_failed_producer_and_inspection_after_external_write(self):
        desired = b"Reviewed replacement\n"
        flags = ("--expect", sha(self.original), "--sha256", sha(desired))
        stage = self.root / "replacement.txt"
        # A failed producer can open its output and die before emitting a byte.
        with stage.open("wb") as stream:
            failed = subprocess.run([sys.executable, "-c", "raise SystemExit(7)"], stdout=stream)
        self.assertEqual(failed.returncode, 7)
        result = self.cli("--staged", stage.name, "--write", *flags)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"matches the pre-edit revision", result.stderr)
        self.assertEqual(self.file.read_bytes(), self.original)
        stage.write_bytes(desired)
        self.assertEqual(self.cli("--staged", stage.name, "--write", *flags).returncode, 0)
        for data, state in ((b"", b"destination empty"), (b"partial", b"unexpected destination"),
                            (None, b"destination missing")):
            if data is None:
                self.file.unlink()
            else:
                self.file.write_bytes(data)
            check = self.cli("--verify", *flags)
            self.assertEqual(check.returncode, 2)
            self.assertIn(state, check.stderr)
            self.assertEqual(stage.read_bytes(), desired)
            self.assertEqual(self.file.read_bytes() if self.file.exists() else None, data)

    def test_create_once_and_refuse_escape(self):
        self.assertEqual(safe_edit.apply(self.root, "new.md", b"x", "new", sha(b"x")), "saved")
        for path in ["new.md", "../outside", "/absolute", "D:relative", "a\\b", ".git/config", "a:stream",
                     "a?.md", "a*.md", "aux.txt", "a|b", "a<b"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                safe_edit.apply(self.root, path, b"y", "new", sha(b"y"))
        self.assertEqual((self.root / "new.md").read_bytes(), b"x")

    def test_linked_path_rejected(self):
        link = self.root / "pointer"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlinks unavailable")
        with self.assertRaises(ValueError):
            safe_edit.apply(self.root, "pointer/draft.md", b"x", sha(self.original), sha(b"x"))
        self.assertEqual(self.file.read_bytes(), self.original)

    def test_staged_preview_rejects_drift_then_verifies_saved_content(self):
        staged = self.root / "review draft.txt"
        data = self.original + b"$HOME `touch trap`\r\n"
        staged.write_bytes(data)
        options = ("--staged", staged.name)
        preview = self.cli(*options)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        args = preview.stdout.decode().split()
        self.assertEqual(args, ["--expect", sha(self.original), "--sha256", sha(data)])
        self.assertEqual(self.file.read_bytes(), self.original)
        staged.write_bytes(b"changed")
        self.assertEqual(self.cli(*options, *args, "--write").returncode, 2)
        self.assertEqual(self.file.read_bytes(), self.original)
        staged.write_bytes(data)
        self.file.write_bytes(b"owner update")
        self.assertEqual(self.cli(*options, *args, "--write").returncode, 2)
        self.assertEqual(self.file.read_bytes(), b"owner update")
        self.file.write_bytes(self.original)
        self.assertEqual(self.cli(*options, *args, "--write").returncode, 0)
        self.assertEqual(self.file.read_bytes(), data)
        self.assertEqual(self.cli("--verify", *args).returncode, 0)
        self.assertEqual(self.cli("--verify", "--sha256", sha(data), "--expect", sha(data)).returncode, 2)
        self.file.write_bytes(b"later edit")
        self.assertEqual(self.cli("--verify", *args).returncode, 2)
        self.assertEqual(self.file.read_bytes(), b"later edit")
        self.assertEqual(staged.read_bytes(), data)
        self.assertFalse((self.root / "trap").exists())

    def test_verify_requires_nonempty_content_and_reviewed_digest(self):
        for data in (b"", b"\xef\xbb\xbf  ", b"\0", b"\xff"):
            self.file.write_bytes(data)
            self.assertEqual(self.cli("--verify", "--sha256", sha(data)).returncode, 2)
            self.assertEqual(self.file.read_bytes(), data)
        self.file.unlink()
        self.assertEqual(self.cli("--verify", "--sha256", "new").returncode, 2)
        self.assertEqual(self.cli("--verify", "--sha256", sha(b"text")).returncode, 2)
        self.assertFalse(self.file.exists())

    def test_staged_path_restrictions_and_incompatible_arguments(self):
        for stage in (self.file.name, "../external", ".git/config", "missing", ""):
            self.assertEqual(self.cli("--staged", stage).returncode, 2)
        for flags in (("--verify", "--write"), ("--expect", "new"), ("--verify",),
                      ("--write", "--sha256", sha(b"x")), ("--verify", "--staged", "x"),
                      ("--verify", "--expect", "untrusted", "--sha256", sha(self.original))):
            self.assertEqual(self.cli(*flags).returncode, 2)
        self.assertEqual(self.file.read_bytes(), self.original)
