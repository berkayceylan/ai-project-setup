"""Portable distribution tests with no assumptions about a host application."""

from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

from cli_support import run_cli

PACKAGE = Path(__file__).resolve().parents[1] / "ai-project-setup"


class PackageTests(unittest.TestCase):
    def test_instructions_reach_every_module_inside_package(self):
        found, queue = set(), [PACKAGE / "SKILL.md"]
        while queue:
            path = queue.pop()
            if path in found:
                continue
            found.add(path)
            if path.suffix != ".md":
                continue
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path:
                    continue
                target = (path.parent / unquote(url.path)).resolve()
                self.assertTrue(target.is_relative_to(PACKAGE) and target.is_file(), (path, link))
                queue.append(target)
        for directory in ("assets", "references", "scripts"):
            for resource in (PACKAGE / directory).rglob("*"):
                if resource.is_file() and resource.suffix in (".md", ".py", ".tmpl", ".json"):
                    self.assertIn(resource, found)

    def test_clean_copy_without_host_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = shutil.copytree(PACKAGE, root / "portable skill",
                                    ignore=shutil.ignore_patterns("agents", "__pycache__", ".DS_Store"))
            target = root / "new project"
            target.mkdir()

            def run(tool, *args):
                return run_cli([sys.executable, "-B", "-S", str(skill / "scripts" / tool),
                                       *args], cwd=root, text=True, capture_output=True, timeout=15)

            for script in (skill / "scripts").glob("*.py"):
                result = run(script.name, "--help")
                self.assertEqual(result.returncode, 0, (script, result.stderr))
            copy = root / "local-settings.json"
            shutil.copyfile(skill / "assets/settings.example.json", copy)
            result = run("scaffold.py", target, "--settings", copy, "--goal", "Prepare a game.",
                         "--tools", "offline", "--profile", "game-development", "--write")
            self.assertEqual(result.returncode, 0, result.stderr)
            resume = run("context.py", target, "--task", "resume")
            self.assertEqual(resume.returncode, 0, resume.stderr)
            self.assertIn("game-development", resume.stdout)
            self.assertEqual(run("audit.py", target, "--json").returncode, 2)
            self.assertFalse(any(skill.rglob("__pycache__")))
