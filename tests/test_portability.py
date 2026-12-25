"""Cross-platform behavior independent of the test runner's locale and user profile."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PACKAGE = Path(__file__).resolve().parents[1] / "ai-project-setup"


class PortabilityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.root = self.workspace / "sample project"
        self.root.mkdir()

    def run_tool(self, name, *args, skill=PACKAGE, status=0):
        env = dict(os.environ, PYTHONUTF8="0", PYTHONCOERCECLOCALE="0", LC_ALL="C",
                   PYTHONIOENCODING="ascii:strict")
        env.pop("AI_PROJECT_SETTINGS", None)
        result = subprocess.run([sys.executable, "-B", "-S", str(skill / "scripts" / (name + ".py")),
                                 *args], cwd=self.workspace, capture_output=True, timeout=15, env=env)
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
        return result.stdout.decode("utf-8")

    def test_piped_markdown_survives_legacy_console_encodings(self):
        prefs = self.workspace / "settings.json"
        prefs.write_text(json.dumps({"project_language": "Português"}), encoding="utf-8")
        args = (str(self.root), "--settings", str(prefs), "--goal", "Prepare a game.")
        preview = self.run_tool("scaffold", *args)
        self.assertIn("Project language — Português", preview)
        self.assertEqual(list(self.root.iterdir()), [])
        self.run_tool("scaffold", *args, "--write")
        self.assertIn("—", self.run_tool("context", str(self.root)))
        self.assertIn("Project audit — blocked", self.run_tool("audit", str(self.root), status=2))
        self.assertEqual(json.loads(self.run_tool("settings", "--settings", str(prefs)))["project_language"],
                         "Português")

    def test_host_metadata_does_not_change_generated_project(self):
        contents = []
        for label, ignore in (("full", None), ("portable", shutil.ignore_patterns("agents"))):
            installed = shutil.copytree(PACKAGE, self.workspace / label / "ai-project-setup", ignore=ignore)
            project = self.workspace / label / "project"
            project.mkdir()
            self.run_tool("scaffold", str(project), "--goal", "Compare layouts", "--tools", "offline",
                          "--write", skill=installed)
            contents.append({p.relative_to(project): p.read_bytes() for p in project.rglob("*") if p.is_file()})
        self.assertEqual(len(contents[0]), 5)
        self.assertEqual(contents[0], contents[1])

    @unittest.skipUnless(os.name == "nt", "requires Windows junctions")
    def test_windows_junction_cannot_redirect_project_writes(self):
        outside = self.workspace / "outside"
        outside.mkdir()
        link = self.root / "docs"
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(outside)],
                       check=True, capture_output=True, timeout=10)
        try:
            self.run_tool("scaffold", str(self.root), "--goal", "Demo", "--write", status=1)
            fields = ("done", "pending", "failed", "issues", "changed", "next", "verify")
            args = [arg for key in fields for arg in ("--" + key, "Example")]
            self.run_tool("handoff", str(self.root), *args, "--write", status=2)
            self.assertFalse((self.root / "AGENTS.md").exists())
            self.assertEqual(list(outside.iterdir()), [])
        finally:
            link.rmdir()
