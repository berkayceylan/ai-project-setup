"""Verify private owner preferences through the public command-line helpers."""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"


class CustomizationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.owner_settings = self.workspace / "local" / "owner" / "settings.json"
        self.project = self.workspace / "project"
        self.project.mkdir()

    def run_script(self, script, *args, settings=None, check=True):
        env = os.environ.copy()
        env.pop("AI_PROJECT_SETTINGS", None)
        env["PYTHONUTF8"] = "1"
        if settings is not None:
            env["AI_PROJECT_SETTINGS"] = str(settings)
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / f"{script}.py"), *map(str, args)],
            cwd=self.workspace,
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def write_json(self, path, values):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(values), encoding="utf-8")
        return path

    def test_init_creates_private_neutral_settings_and_refuses_overwrite(self):
        self.run_script("settings", "--init", self.owner_settings)
        original = self.owner_settings.read_bytes()
        preferences = json.loads(original)
        self.assertEqual(preferences["project_language"], "English")
        self.assertIn("match", preferences["chat"].lower())
        self.assertEqual(preferences["browser"], "auto")
        self.assertEqual(preferences["external"], "none")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(self.owner_settings.stat().st_mode), 0o600)

        duplicate = self.run_script(
            "settings", "--init", self.owner_settings, "--preset", "tr-firefox-neon",
            check=False,
        )
        self.assertNotEqual(duplicate.returncode, 0)
        self.assertEqual(self.owner_settings.read_bytes(), original)

    def test_preset_is_opt_in_and_check_validates_without_printing_values(self):
        self.run_script("settings", "--init", self.owner_settings, "--preset", "tr-firefox-neon")
        preferences = json.loads(self.owner_settings.read_bytes())
        self.assertEqual(preferences["project_language"], "English")
        self.assertEqual(preferences["chat"], "Turkish")
        self.assertIn("Firefox", preferences["browser"])
        self.assertIn("gemini-4-neon", preferences["external"])

        valid = self.run_script("settings", "--settings", self.owner_settings, "--check")
        for value in ("Turkish", "Firefox", "gemini-4-neon"):
            self.assertNotIn(value, valid.stdout + valid.stderr)

        self.write_json(self.owner_settings, {"context_words": "private invalid value"})
        invalid = self.run_script(
            "settings", "--settings", self.owner_settings, "--check", check=False,
        )
        self.assertNotEqual(invalid.returncode, 0)
        self.assertNotIn("private invalid value", invalid.stdout + invalid.stderr)

    def test_scaffold_reads_environment_preferences_without_copying_private_values(self):
        self.write_json(self.owner_settings, {
            "project_language": "Portuguese",
            "chat": "Private chat language",
            "browser": "Private browser preference",
            "external": "Private external route",
            "agents": "adaptive",
            "parallel": 4,
            "tools": "audit",
            "mode": "economy",
        })
        self.run_script(
            "scaffold", self.project, "--goal", "Prepare a project", "--write",
            settings=self.owner_settings,
        )
        instructions = (self.project / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Portuguese", instructions)
        self.assertIn("Parallel workers — 4", instructions)
        self.assertIn("Cost mode — economy", instructions)
        tools = (self.project / "docs" / "ai" / "TOOLS.md").read_text(encoding="utf-8")
        self.assertIn("Integration mode — audit", tools)
        for path in self.project.rglob("*"):
            if path.is_file():
                with self.subTest(path=path):
                    contents = path.read_text(encoding="utf-8")
                    for value in ("Private chat language", "Private browser preference",
                                  "Private external route", str(self.owner_settings)):
                        self.assertNotIn(value, contents)

    def test_scaffold_prefers_explicit_file_and_project_language(self):
        self.write_json(self.owner_settings, {"project_language": "Portuguese", "mode": "economy"})
        explicit = self.write_json(
            self.workspace / "explicit.json", {"project_language": "German", "mode": "quality"},
        )
        self.run_script(
            "scaffold", self.project, "--goal", "Prepare a project", "--write",
            "--settings", explicit, "--project-language", "French", settings=self.owner_settings,
        )
        instructions = (self.project / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("French", instructions)
        self.assertIn("Cost mode — quality", instructions)
        self.assertNotIn("German", instructions)
        self.assertNotIn("Portuguese", instructions)

    def test_route_uses_settings_from_the_environment_unless_a_file_is_given(self):
        self.write_json(self.owner_settings, {"agents": "off"})
        explicit = self.write_json(self.workspace / "explicit.json", {"agents": "adaptive"})
        request = self.write_json(self.workspace / "request.json", {
            "models": [{"id": "worker", "tier": 2, "available": True, "capabilities": ["code"]}],
        })
        local = self.run_script("route", request, settings=self.owner_settings)
        delegated = self.run_script(
            "route", request, "--settings", explicit, settings=self.owner_settings,
        )
        self.assertEqual(json.loads(local.stdout)["action"], "local")
        self.assertEqual(json.loads(delegated.stdout)["action"], "delegate")
        self.assertEqual(json.loads(delegated.stdout)["model"], "worker")

    def test_context_budget_uses_settings_and_explicit_budget_takes_precedence(self):
        self.write_json(self.owner_settings, {"context_words": 4})
        explicit = self.write_json(self.workspace / "explicit.json", {"context_words": 10})
        records = self.project / "docs" / "ai"
        records.mkdir(parents=True)
        (records / "HANDOFF.md").write_text(
            "Save the current result.\n\nRun the next verification step.\n", encoding="utf-8",
        )
        cases = (
            ((), "4/4 words", False),
            (("--settings", explicit), "9/10 words", True),
            (("--settings", explicit, "--budget", "12"), "9/12 words", True),
        )
        for args, summary, full in cases:
            with self.subTest(args=args):
                result = self.run_script("context", self.project, *args, settings=self.owner_settings)
                self.assertIn(summary, result.stdout)
                self.assertEqual("Run the next verification step." in result.stdout, full)
