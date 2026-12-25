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
        self.assertIn("{add,retire,list}", help_result.stdout)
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

    def test_supersession_chain_keeps_history_and_only_lists_the_current_decision(self):
        self.assertEqual(self.add().returncode, 0)
        original = self.directory / "revised-table.md"
        original_data = original.read_bytes()
        successor = self.add("new-table", tasks=("review", "report"), supersedes="revised-table",
                             why="A later revision fixes a duplicate row.")
        self.assertEqual(successor.returncode, 0, successor.stderr)
        latest = self.add("final-table", supersedes="new-table")
        self.assertEqual(latest.returncode, 0, latest.stderr)
        self.assertEqual(original.read_bytes(), original_data)
        self.assertEqual(list_decisions(self.root, "report"),
                         [{"id": "final-table", "tasks": ["report", "review"], **VALUES}])
        history = {record["id"]: record for record in list_decisions(self.root, "review", history=True)}
        self.assertEqual(history["revised-table"]["state"], "superseded")
        self.assertEqual(history["revised-table"]["superseded_by"], "new-table")
        self.assertEqual(history["revised-table"]["why"], VALUES["why"])
        self.assertEqual(history["new-table"]["supersedes"], "revised-table")
        self.assertEqual(history["new-table"]["superseded_by"], "final-table")
        self.assertEqual(history["final-table"]["state"], "active")
        self.assertEqual(history["final-table"]["supersedes"], "new-table")
        self.assertEqual(list_decisions(self.root, "unmatched", history=True), [])
        normal = self.cli("list", "--task", "report")
        self.assertEqual(normal.returncode, 0, normal.stderr)
        self.assertIn("## final-table", normal.stdout)
        self.assertNotIn("## revised-table", normal.stdout)
        listed = self.cli("list", "--task", "review", "--history")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn("- **Superseded by** — final-table", listed.stdout)
        self.assertIn("- **Supersedes** — revised-table", listed.stdout)
        self.assertIn("- **State** — active", listed.stdout)

    def test_retirement_keeps_rationale_without_reviving_the_predecessor(self):
        self.assertEqual(self.add().returncode, 0)
        self.assertEqual(self.add("latest", supersedes="revised-table").returncode, 0)
        latest = self.directory / "latest.md"
        original = latest.read_bytes()
        reason = "The report now reads directly from the source."
        result = self.cli("retire", "latest", "--reason", reason)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "docs/ai/decisions/retirements/latest.md\n")
        self.assertEqual(latest.read_bytes(), original)
        self.assertEqual(list_decisions(self.root), [])
        history = list_decisions(self.root, "report", history=True)
        self.assertEqual([record["state"] for record in history], ["retired", "superseded"])
        self.assertEqual(history[0]["retirement_reason"], reason)
        self.assertEqual(history[0]["why"], VALUES["why"])
        listed = self.cli("list", "--history")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertIn(f"- **Retirement reason** — {reason}", listed.stdout)
        for refused, error in ((self.cli("retire", "latest", "--reason", reason), "already retired"),
                               (self.add("another", supersedes="latest"), "already retired"),
                               (self.add("latest"), "already exists"),
                               (self.cli("retire", "revised-table", "--reason", reason), "already superseded")):
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn(error, refused.stderr)
        self.assertEqual(list_decisions(self.root, history=True), history)

    def test_rejects_missing_targets_task_changes_and_forks_before_publication(self):
        for refused in (self.add("latest", supersedes="missing"),
                        self.cli("retire", "missing", "--reason", "No longer applies."),
                        self.add("latest", supersedes="latest"),
                        self.add("latest", supersedes="../escape")):
            self.assertNotEqual(refused.returncode, 0)
        self.assertFalse(self.directory.exists())
        self.assertEqual(self.add().returncode, 0)
        different = self.add("latest", tasks=("report",), supersedes="revised-table")
        self.assertNotEqual(different.returncode, 0)
        self.assertIn("same task IDs", different.stderr)
        self.assertNotEqual(self.cli("retire", "revised-table", "--reason", "two\nlines").returncode, 0)
        self.assertFalse((self.directory / "retirements").exists())
        self.assertEqual(self.add("latest", supersedes="revised-table").returncode, 0)
        fork = self.add("fork", supersedes="revised-table")
        self.assertNotEqual(fork.returncode, 0)
        self.assertIn("already superseded", fork.stderr)
        self.assertEqual(sorted(path.name for path in self.directory.iterdir()), ["latest.md", "revised-table.md"])

    def test_manually_authored_invalid_lifecycle_links_are_reported(self):
        self.directory.mkdir(parents=True)
        first = self.directory / "first.md"
        second = self.directory / "second.md"
        third = self.directory / "third.md"
        first.write_text(MANUAL + "- **Supersedes** — second\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing decision 'second'"):
            list_decisions(self.root, "report")
        second.write_text(MANUAL + "- **Supersedes** — first\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "supersession cycle"):
            list_decisions(self.root, history=True)
        second.write_text(MANUAL.replace("report, review", "menu"), encoding="utf-8")
        for task in ("report", "menu"):
            with self.assertRaisesRegex(ValueError, "same task IDs"):
                list_decisions(self.root, task)
        second.write_text(MANUAL, encoding="utf-8")
        third.write_text(MANUAL + "- **Supersedes** — second\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "multiple replacements"):
            list_decisions(self.root)
        self.assertEqual(list_decisions(self.root, "unmatched", history=True), [])

    def test_concurrent_replacement_and_retirement_exclude_each_other(self):
        self.assertEqual(self.add().returncode, 0)
        with ThreadPoolExecutor(max_workers=2) as workers:
            replace = workers.submit(self.add, "later", supersedes="revised-table")
            retire = workers.submit(self.cli, "retire", "revised-table", "--reason", "No longer needed.")
            results = [replace.result(), retire.result()]
        problems = [result for result in results if result.returncode]
        self.assertEqual(len(problems), 1)
        history = {record["id"]: record for record in list_decisions(self.root, history=True)}
        if results[0].returncode == 0:
            self.assertIn("already superseded", problems[0].stderr)
            self.assertEqual(history["revised-table"]["state"], "superseded")
            self.assertEqual(history["later"]["state"], "active")
        else:
            self.assertIn("already retired", problems[0].stderr)
            self.assertEqual(history["revised-table"]["state"], "retired")
            self.assertNotIn("later", history)
        self.assertFalse((self.directory / ".decisions.lock").exists())

    def test_corrupt_retirement_cannot_make_a_decision_current(self):
        self.assertEqual(self.add().returncode, 0)
        self.assertEqual(self.cli("retire", "revised-table", "--reason", "Obsolete choice.").returncode, 0)
        retirement = self.directory / "retirements" / "revised-table.md"
        retirement.write_bytes(b"# Broken retirement\n")
        with self.assertRaisesRegex(ValueError, "unrecognized decision retirement"):
            list_decisions(self.root, "report", warnings=[])
        self.assertEqual(list_decisions(self.root, "unmatched"), [])
        self.assertEqual(retirement.read_bytes(), b"# Broken retirement\n")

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
