import os
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli, symlink_or_skip

SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup/scripts/adapter.py"


class AdapterTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "new project"
        self.root.mkdir()
        self.source = self.root / "AGENTS.md"
        self.source.write_text("# Shared rules\n", encoding="utf-8")

    def invoke(self, host, *args):
        return run_cli([sys.executable, "-B", "-S", str(SCRIPT), str(self.root),
                        "--host", host, *args], text=True, capture_output=True, timeout=10)

    def test_preview_write_and_repeat(self):
        for host, filename, content in (("claude-code", "CLAUDE.md", b"@AGENTS.md\n"),
                                        ("gemini-cli", "GEMINI.md", b"@./AGENTS.md\n")):
            with self.subTest(host=host):
                target = self.root / filename
                preview = self.invoke(host)
                self.assertEqual(preview.returncode, 0, preview.stderr)
                self.assertIn(content.decode().strip(), preview.stdout)
                self.assertFalse(target.exists())
                self.assertEqual(self.invoke(host, "--write").returncode, 0)
                self.assertEqual(target.read_bytes(), content)
                os.utime(target, (1000000000, 1000000000))
                before = target.stat().st_mtime_ns
                self.assertEqual(self.invoke(host, "--write").returncode, 0)
                self.assertEqual(target.stat().st_mtime_ns, before)
                self.assertEqual(self.source.read_text(encoding="utf-8"), "# Shared rules\n")

    def test_existing_instructions_preserved(self):
        target = self.root / "CLAUDE.md"
        target.write_bytes(b"Local rules")
        self.assertEqual(self.invoke("claude-code", "--write").returncode, 2)
        self.assertEqual(target.read_bytes(), b"Local rules")

    def test_bad_source_or_host_cannot_create_file(self):
        self.assertEqual(self.invoke("codex", "--write").returncode, 2)
        for data in (b" ", b"@./GEMINI.md\n", b"\xff", None):
            with self.subTest(data=data):
                if data is None:
                    self.source.unlink()
                else:
                    self.source.write_bytes(data)
                self.assertEqual(self.invoke("gemini-cli", "--write").returncode, 2)
                self.assertFalse((self.root / "GEMINI.md").exists())

    def test_no_linked_sources_or_destinations(self):
        outside = self.root.parent / "outside"
        target = self.root / "CLAUDE.md"
        symlink_or_skip(target, outside)
        self.assertEqual(self.invoke("claude-code", "--write").returncode, 2)
        self.assertTrue(target.is_symlink())
        self.assertFalse(outside.exists())
        self.source.rename(outside)
        symlink_or_skip(self.source, outside)
        self.assertEqual(self.invoke("gemini-cli", "--write").returncode, 2)
        self.assertFalse((self.root / "GEMINI.md").exists())
