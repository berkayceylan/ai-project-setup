"""Exercise decision records through the public helper and CLI in disposable projects."""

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
    from decisions import list_decisions
finally:
    sys.path.pop(0)


VALUES = {
    "choice": "Use résumé data from the revised table.",
    "why": "The revised table includes the missing rows.",
    "scope": "project",
    "revisit": "When the source table changes.",
    "reference": "docs/source.md",
}
MANUAL = """# Decision record
<!-- ai-project-setup:decision-v1 -->

- **Tasks** — report, review
- **Choice** — Use the local preview.
- **Why** — The local preview includes pending changes.
- **Scope** — local
- **Revisit** — Before publishing the report.
- **Reference** — docs/preview.md
"""


class DecisionTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name) / "sample project"
        self.root.mkdir()
        self.directory = self.root / "docs" / "ai" / "decisions"

    def cli(self, *args, scripts=SCRIPTS):
        return run_cli([sys.executable, "-S", str(scripts / "decisions.py"), str(self.root), *args],
                       capture_output=True, encoding="utf-8", timeout=10)

    def add(self, decision_id="revised-table", tasks=("report", "review"), **fields):
        task_args = [arg for task in tasks for arg in ("--task", task)]
        field_args = [arg for key, value in (VALUES | fields).items() for arg in (f"--{key}", value)]
        return self.cli("add", "--id", decision_id, *task_args, *field_args)

    def test_list_and_help_leave_project_and_helper_unchanged(self):
        scripts = self.root / "helpers"
        scripts.mkdir()
        for name in ("decisions.py", "portable.py", "task_records.py"):
            shutil.copyfile(SCRIPTS / name, scripts / name)
        help_result = self.cli("--help", scripts=scripts)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("{add,list}", help_result.stdout)
        listed = self.cli("list", scripts=scripts)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual(listed.stdout, "")
        self.assertEqual(list_decisions(self.root), [])
        self.assertEqual(list(self.root.iterdir()), [scripts])
        self.assertFalse((scripts / "__pycache__").exists())

    def test_add_and_list_round_trip_without_task_checkpoints(self):
        saved = self.add()
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertEqual(saved.stdout, "docs/ai/decisions/revised-table.md\n")
        self.assertFalse((self.directory.parent / "tasks").exists())
        self.assertEqual(list_decisions(self.root), [{"id": "revised-table", "tasks": ["report", "review"], **VALUES}])
        self.assertEqual(list_decisions(self.root, task="report"), list_decisions(self.root))
        self.assertEqual(list_decisions(self.root, task="unmatched"), [])
        listed = self.cli("list", "--task", "review")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("## revised-table\n", listed.stdout)
        for value in VALUES.values():
            self.assertIn(value, listed.stdout)
        self.assertEqual(self.cli("list", "--task", "unmatched").stdout, "")

    def test_concurrent_adds_preserve_one_record_and_refuse_overwrite(self):
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda _: self.add(), range(2)))
        problems = [result for result in results if result.returncode]
        self.assertEqual(len(problems), 1)
        self.assertIn("already exists", problems[0].stderr)
        record = self.directory / "revised-table.md"
        original = record.read_bytes()
        refused = self.add(choice="Overwrite the current choice.")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("already exists", refused.stderr)
        self.assertEqual(record.read_bytes(), original)
        self.assertEqual(list(self.directory.iterdir()), [record])

    def test_manually_created_crlf_record_is_read_and_local_scope_is_flagged(self):
        self.assertEqual(self.add().returncode, 0)
        manual = self.directory / "local-preview.md"
        manual.write_bytes(MANUAL.replace("\n", "\r\n").encode("utf-8"))
        decisions = list_decisions(self.root, task="report")
        self.assertEqual([decision["id"] for decision in decisions], ["local-preview", "revised-table"])
        self.assertEqual(decisions[0]["scope"], "local")
        listed = self.cli("list")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("local (recheck before applying)", listed.stdout)
        self.assertEqual(manual.read_bytes(), MANUAL.replace("\n", "\r\n").encode("utf-8"))

    def test_invalid_inputs_do_not_create_the_directory(self):
        for args in ({"decision_id": "../escape"}, {"tasks": ()}, {"tasks": ("CON",)},
                     {"tasks": ("report", "report")}, {"scope": "machine"},
                     {"choice": "first\nsecond"}, {"reference": " "}):
            with self.subTest(args=args):
                self.assertNotEqual(self.add(**args).returncode, 0)
        self.assertNotEqual(self.cli("list", "--task", "../escape").returncode, 0)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_malformed_record_is_reported_and_preserved(self):
        self.directory.mkdir(parents=True)
        manual = self.directory / "revised-table.md"
        for invalid in (b"\xff", b"# Existing notes\n", MANUAL.replace("**Why**", "**Reason**").encode("utf-8")):
            with self.subTest(invalid=invalid):
                manual.write_bytes(invalid)
                listed = self.cli("list")
                self.assertNotEqual(listed.returncode, 0)
                self.assertIn("unrecognized decision record", listed.stderr)
                self.assertIn(manual.name, listed.stderr)
                self.assertNotEqual(self.add().returncode, 0)
                self.assertEqual(manual.read_bytes(), invalid)

    def test_case_collision_is_refused_and_preserved(self):
        self.directory.mkdir(parents=True)
        alternate = self.directory / "Revised-Table.MD"
        alternate.write_bytes(b"Keep this file.\n")
        for result in (self.cli("list"), self.add()):
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("filename collision", result.stderr)
        self.assertEqual(alternate.read_bytes(), b"Keep this file.\n")

    def test_refuses_linked_decisions_directory(self):
        outside = self.root / "outside"
        outside.mkdir()
        self.directory.parent.mkdir(parents=True)
        symlink_or_skip(self.directory, outside, target_is_directory=True)
        for result in (self.cli("list"), self.add()):
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing symlink or junction", result.stderr)
        self.assertEqual(list(outside.iterdir()), [])

    def test_refuses_linked_record(self):
        outside = self.root / "outside.md"
        outside.write_bytes(b"Keep these notes.\n")
        self.directory.mkdir(parents=True)
        symlink_or_skip(self.directory / "revised-table.md", outside)
        for result in (self.cli("list"), self.add()):
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing symlink or junction", result.stderr)
        self.assertEqual(outside.read_bytes(), b"Keep these notes.\n")
