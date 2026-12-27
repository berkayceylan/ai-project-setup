import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import unquote, urlsplit

from cli_support import run_cli, symlink_or_skip


SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup/scripts/scaffold.py"
sys.path.insert(0, str(SCRIPT.parent))
import scaffold
sys.path.pop(0)
SETUP_FILES = {
    Path("AGENTS.md"),
    Path("docs/ai/PROJECT.md"),
    Path("docs/ai/WORK.md"),
    Path("docs/ai/HANDOFF.md"),
    Path("docs/ai/TOOLS.md"),
}


class ScaffoldTests(unittest.TestCase):
    def setUp(self):
        project_dir = tempfile.TemporaryDirectory()
        self.addCleanup(project_dir.cleanup)
        self.workspace = Path(project_dir.name)
        self.root = self.workspace / "sample project"
        self.root.mkdir()

    def scaffold(self, *args, goal="Document project setup"):
        return run_cli(
            [sys.executable, str(SCRIPT), str(self.root), "--goal", goal, *args],
            cwd=self.workspace,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )

    def test_local_edit_route_resolves_owner_choices_before_target(self):
        result = self.scaffold("--choice", "Refunds=Keep the CAD sign after the code",
                               "--agents", "off", "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        entry = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        route = entry.split("## Find the right context")[1].split("## Project workflow")[0]
        self.assertLess(route.index("If missing from context"), route.index("For a local change"))
        path, anchor = re.search(r"\]\(([^)#]+)#([^)]+)\)", route).groups()
        project = (self.root / path).read_text(encoding="utf-8")
        heading = "## " + anchor.replace("-", " ").capitalize()
        choices = project.split(heading)[1].split("\n## ")[0]
        self.assertIn("Keep the CAD sign after the code", choices)
        self.assertNotIn("Keep the CAD sign after the code", entry)
        self.assertIn("When resuming prior work", route)

    def test_preview_renders_without_creating_files(self):
        goal = "Prepare the observatory"
        result = self.scaffold(goal=goal)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(goal, result.stdout)
        for path in SETUP_FILES:
            with self.subTest(path=path):
                self.assertIn(path.as_posix(), result.stdout)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_interrupted_record_does_not_publish_entry_or_remove_owner_content(self):
        record = self.root / "docs/ai/PROJECT.md"
        original_read = scaffold.read_record

        def intervene(path):
            if path == record and path.read_bytes() == b"planned":
                path.write_bytes(b"owner revision")
            return original_read(path)

        with mock.patch.object(scaffold, "read_record", intervene), self.assertRaisesRegex(
                OSError, "saved content differs"):
            scaffold.create_documents(self.root, {
                Path("AGENTS.md"): "entry", Path("docs/ai/PROJECT.md"): "planned",
                Path("docs/ai/HANDOFF.md"): "checkpoint",
            })
        self.assertEqual(record.read_bytes(), b"owner revision")
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / "docs/ai/HANDOFF.md").exists())

    def test_identical_external_replacement_is_preserved(self):
        record = self.root / "docs/ai/PROJECT.md"
        original_read = scaffold.read_record

        def intervene(path):
            if path == record:
                replacement = self.root / "owner.md"
                replacement.write_bytes(record.read_bytes())
                replacement.replace(record)
            return original_read(path)

        with mock.patch.object(scaffold, "read_record", intervene), self.assertRaises(OSError):
            scaffold.create_documents(self.root, {
                Path("AGENTS.md"): "entry", Path("docs/ai/PROJECT.md"): "planned",
            })
        self.assertEqual(record.read_bytes(), b"planned")
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_setup_with_existing_product_carries_daily_rules_and_worker_cap(self):
        source = self.root / "notes.csv"
        source.write_bytes(b"id,owner\r\n34,desk\r\n")
        result = self.scaffold("--parallel", "2", "--tools", "offline", "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        entry = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Parallel workers — 2", entry)
        self.assertIn("--task rules", entry)
        self.assertEqual(source.read_bytes(), b"id,owner\r\n34,desk\r\n")
        manual = (SCRIPT.parents[1] / "SKILL.md").read_text(encoding="utf-8")
        manual = manual.split("**Daily instructions.**")[1].split("\n## ")[0]
        for route in (manual, entry):
            for rule in ("literal patches", "heredoc", "before retrying", "quiet", "skips"):
                self.assertIn(rule, route)

    def test_worker_limit_survives_either_setup_route(self):
        skill = SCRIPT.parents[1]
        instructions = (skill / "SKILL.md").read_text(encoding="utf-8")
        route = instructions.split("## What authorized setup must leave behind")[1].split(
            "**Daily instructions.**")[0]
        orientation = (skill / "references/existing.md").read_text(encoding="utf-8").split(
            "## Inspect existing records")[0]
        self.assertIn("--parallel N", route)
        template = (skill / "assets/DELEGATION.md.tmpl").read_text(encoding="utf-8")
        for guide in (route, orientation):
            self.assertIn("Parallel workers — N", guide)
            self.assertIn("maximum", guide)
        self.assertIn("Parallel workers — ", template)

    def test_orientation_only_route_is_usable_without_standard_records(self):
        skill = SCRIPT.parents[1]
        instructions = (skill / "SKILL.md").read_text(encoding="utf-8")
        saved = instructions.split("## What authorized setup must leave behind")[1].split(
            "**Daily instructions.**")[0]
        route = re.search(
            r"\[[^\]\n]+\]\((references/existing\.md)#(orientation-and-continuity-notes)\)",
            saved,
        )
        self.assertIsNotNone(route)
        section = (skill / route[1]).read_text(encoding="utf-8").split(
            "## " + route[2].replace("-", " ").capitalize() + "\n")[1].split("\n## ")[0]
        rule = "\n".join(line[2:] for line in section.splitlines() if line.startswith("> "))
        self.assertIn("read-only", section)
        for action in ("literal patches", "Never use a heredoc", "recheck the original",
                       "Verify saved changes even on failure", "quiet", "governing source"):
            self.assertIn(action, rule)
        for dependency in ("docs/ai/", "scripts/", "AGENTS.md"):
            self.assertNotIn(dependency, rule)

    def test_write_creates_customized_documents_with_resolving_links(self):
        goal = "Prepare İstanbul — keep ${chat} and {{goal}} literal"
        source = self.root / "README.md"
        source.write_text("Existing project notes\n", encoding="utf-8")
        result = self.scaffold(
            "--chat", "Turkish",
            "--agents", "adaptive",
            "--parallel", "3",
            "--external", "Approved example route",
            "--browser", "Example browser",
            "--tools", "audit",
            "--choice", "storage=SQLite",
            "--choice", "workflow=Unicode → checked",
            "--write",
            goal=goal,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        files = {path.relative_to(self.root) for path in self.root.rglob("*") if path.is_file()}
        self.assertEqual(files, SETUP_FILES | {Path("README.md")})
        self.assertEqual(source.read_text(encoding="utf-8"), "Existing project notes\n")
        documents = {
            path: (self.root / path).read_text(encoding="utf-8")
            for path in SETUP_FILES
        }
        rendered = "\n".join(documents.values())
        expected_values = (
            goal, "Turkish", "Approved example route", "Example browser",
            "storage", "SQLite", "workflow", "Unicode → checked",
        )
        for value in expected_values:
            with self.subTest(value=value):
                self.assertIn(value, rendered)

        linked_setup_files = set()
        for path, content in documents.items():
            for link in re.findall(r"\]\(([^)]+)\)", content):
                target = urlsplit(link.strip("<>"))
                if target.scheme or target.netloc or not target.path:
                    continue
                destination = (self.root / path.parent / unquote(target.path)).resolve()
                with self.subTest(document=path, link=link):
                    self.assertTrue(destination.is_file())
                    relative_destination = destination.relative_to(self.root.resolve())
                    if relative_destination in SETUP_FILES:
                        linked_setup_files.add(relative_destination)
        self.assertTrue(SETUP_FILES - {Path("AGENTS.md")} <= linked_setup_files)

    def test_rerun_preserves_manual_progress_and_preferences(self):
        created = self.scaffold("--chat", "Turkish", "--write")
        self.assertEqual(created.returncode, 0, created.stderr)
        work_log = self.root / "docs/ai/WORK.md"
        with work_log.open("a", encoding="utf-8") as file:
            file.write("Verification passed on the first milestone.\n")
        before = {path: (self.root / path).read_bytes() for path in SETUP_FILES}

        rerun = self.scaffold("--chat", "English", "--write")

        self.assertNotEqual(rerun.returncode, 0)
        self.assertEqual({path: (self.root / path).read_bytes() for path in SETUP_FILES}, before)

    def test_collision_preflights_all_paths_before_writing(self):
        existing = self.root / "docs/ai/TOOLS.md"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"Keep existing tools notes\n")
        before = set(self.root.rglob("*"))

        result = self.scaffold("--write")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(self.root.rglob("*")), before)
        self.assertEqual(existing.read_bytes(), b"Keep existing tools notes\n")

    def test_symlinks_are_rejected_without_writing(self):
        outside = self.workspace / "outside"
        outside.mkdir()
        for relative_link, target in (
            ("docs", outside),
            ("docs/ai", outside),
            ("docs/ai/TOOLS.md", outside / "missing.md"),
        ):
            with self.subTest(relative_link=relative_link):
                link = self.root / relative_link
                link.parent.mkdir(parents=True, exist_ok=True)
                symlink_or_skip(link, target, target_is_directory=target.is_dir())
                link_target = link.readlink()
                before = set(self.root.rglob("*"))

                try:
                    result = self.scaffold("--write")

                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(set(self.root.rglob("*")), before)
                    self.assertTrue(link.is_symlink())
                    self.assertEqual(link.readlink(), link_target)
                    self.assertEqual(list(outside.iterdir()), [])
                finally:
                    if link.is_symlink():
                        link.unlink()

    def test_invalid_inputs_are_rejected_without_writing(self):
        cases = [
            ("Project goal", ("--w",)),
            ("   ", ()),
            ("First line\nSecond line", ()),
            ("Project goal", ("--chat", "  ")),
            ("Project goal", ("--browser", "First line\nSecond line")),
            ("Project goal", ("--choice", "missing-separator")),
            ("Project goal", ("--choice", "=missing-key")),
            ("Project goal", ("--choice", "missing-value=")),
            ("Project goal", ("--choice", "multiline=first\nsecond")),
            ("Project goal", ("--choice", "storage=one", "--choice", "storage=two")),
            ("Project goal", ("--parallel", "0")),
            ("Project goal", ("--agents", "off", "--external", "Example route")),
            ("Project goal", ("--agents", "same", "--external", "Example route")),
        ]
        for goal, args in cases:
            with self.subTest(goal=goal, args=args):
                result = self.scaffold("--write", *args, goal=goal)

                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(list(self.root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
