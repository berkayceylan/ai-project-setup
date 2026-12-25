import json
import sys
import tempfile
import unittest
from pathlib import Path

from cli_support import run_cli

SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup/scripts"


class PreferenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "project"
        self.root.mkdir()
        self.config = self.root.parent / "preferences.json"

    def run_script(self, name, *args):
        return run_cli([sys.executable, str(SCRIPTS / name), "--settings", str(self.config),
                               *args], text=True, capture_output=True, timeout=10)

    def test_local_values_are_read_but_kept_out_of_project(self):
        private = {"chat": "Personal chat", "external": "Private provider",
                   "browser": "My browser", "parallel": 2, "tools": "offline"}
        self.config.write_text(json.dumps(private), encoding="utf-8")
        self.assertEqual(json.loads(self.run_script("settings.py").stdout), private)
        result = self.run_script("scaffold.py", self.root, "--goal", "Test", "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        content = "".join(p.read_text(encoding="utf-8") for p in self.root.rglob("*.md"))
        for key in ("chat", "external", "browser"):
            self.assertNotIn(private[key], content)
        self.assertIn("— 2", content)
        self.assertIn("— offline", content)
        self.assertEqual(json.loads(self.config.read_text(encoding="utf-8")), private)

    def test_project_override_disables_inherited_workers(self):
        self.config.write_text('{"external":"Alternate","parallel":3,"chat":"Local"}', encoding="utf-8")
        result = self.run_script("scaffold.py", self.root, "--goal", "Test", "--agents", "off",
                                 "--chat", "English")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("— English", result.stdout)
        self.assertNotIn("Alternate", result.stdout)
        self.assertNotIn("adaptive", result.stdout)
        self.assertNotIn("worktrees", result.stdout)
        self.assertNotIn("— 3", result.stdout)

    def test_custom_routing_depends_on_private_order(self):
        args = (self.root, "--goal", "Test", "--mode", "custom", "--write")
        self.config.write_text("{}", encoding="utf-8")
        self.assertNotEqual(self.run_script("scaffold.py", *args).returncode, 0)
        self.assertEqual(list(self.root.iterdir()), [])
        self.config.write_text('{"order":["personal-worker"]}', encoding="utf-8")
        result = self.run_script("scaffold.py", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("custom", text)
        self.assertNotIn("personal-worker", text)

    def test_unsupported_or_malformed_settings_are_rejected(self):
        for body in ('{"token":"private"}', '{"parallel":false}', '{"tools":"bad"}',
                     '{"chat":"a","chat":"b"}', '{"context_words":-1}', '[]', '{'):
            self.config.write_text(body, encoding="utf-8")
            result = self.run_script("scaffold.py", self.root, "--goal", "Test", "--write")
            self.assertNotEqual(result.returncode, 0, body)
            self.assertNotIn("private", result.stderr)
            self.assertEqual(list(self.root.iterdir()), [])
