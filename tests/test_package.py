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
                if url.scheme or url.netloc:
                    continue
                target = (path.parent / unquote(url.path)).resolve() if url.path else path
                self.assertTrue(target.is_relative_to(PACKAGE) and target.is_file(), (path, link))
                if url.fragment:
                    # The skill uses simple, unique ATX headings for internal navigation.
                    headings = re.findall(r"^#{1,6} (.+)$", target.read_text(encoding="utf-8"), re.M)
                    anchors = [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings]
                    self.assertIn(unquote(url.fragment), anchors, (path, link))
                queue.append(target)
        for directory in ("assets", "references", "scripts"):
            for resource in (PACKAGE / directory).rglob("*"):
                if resource.is_file() and resource.suffix in (".md", ".py", ".tmpl", ".json"):
                    self.assertIn(resource, found)

    def test_documented_project_locations_keep_the_package_usable(self):
        guide = (PACKAGE / "references/platforms.md").read_text(encoding="utf-8")
        locations = set(re.findall(r"`(\.[a-z]+/skills/)`", guide))
        self.assertTrue({".agents/skills/", ".claude/skills/", ".github/skills/"} <= locations)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for directory in locations:
                with self.subTest(directory=directory):
                    skill = shutil.copytree(PACKAGE, root / directory / PACKAGE.name)
                    entry = (skill / "SKILL.md").read_text(encoding="utf-8")
                    self.assertIn(f"\nname: {skill.name}\n", entry)
                    preview = run_cli([sys.executable, "-B", "-S", str(skill / "scripts/scaffold.py"),
                                       str(root), "--goal", "Check portability", "--tools", "offline"],
                                      cwd=root, capture_output=True, text=True, timeout=15)
                    self.assertEqual(preview.returncode, 0, preview.stderr)
                    self.assertIn("docs/ai/HANDOFF.md", preview.stdout)
                    self.assertFalse((root / "AGENTS.md").exists())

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
