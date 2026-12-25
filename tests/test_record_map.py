"""Exercise explicit record mappings against a fictional workspace."""

import json

from cli_support import symlink_or_skip
from test_discovery import SCRIPTS, WorkspaceTest


class RecordMapTest(WorkspaceTest):
    def setUp(self):
        super().setUp()
        self.map_path = self.base / "records.json"
        self.table_path = self.root / "06_Queue/_state.csv"
        self.review_path = self.root / "06_Queue/alpha/review.md"
        sample = SCRIPTS.parent / "assets/records.example.json"
        self.mapping = json.loads(sample.read_text(encoding="utf-8"))

    def context(self, *args, code=0):
        self.map_path.write_text(json.dumps(self.mapping), encoding="utf-8")
        output = self.cli("context.py", "--map", str(self.map_path), *args, code=code)
        if code == 0:
            return json.loads(output)

    def test_explicit_records_and_case_insensitive_focus(self):
        result = self.context("--focus", "ALPHA")
        for role in ("instructions", "project", "decisions"):
            self.assertEqual(result["records"][role], self.mapping[role])
        self.assertEqual(result["records"]["tasks"], "06_Queue/_state.csv")
        self.assertEqual(result["task_count"], 2)
        task = result["task"]
        self.assertEqual(task["id"], "alpha")
        self.assertEqual(task["status"], "Needs review")
        self.assertEqual(task["verification"], "06_Queue/alpha/review.md")

    def test_ambiguous_substring_requires_a_more_specific_focus(self):
        self.context("--focus", "a", code=2)

    def test_malformed_and_duplicate_task_rows(self):
        for rows in ("alpha,Queued\n", "alpha,Queued,alpha\nalpha,New,alpha\n"):
            with self.subTest(rows=rows):
                self.table_path.write_text("slug,stage,folder\n" + rows, encoding="utf-8")
                self.context(code=2)

    def test_missing_mapped_column(self):
        self.mapping["tasks"]["status"] = "missing"
        self.context(code=2)

    def test_unknown_map_keys(self):
        self.mapping["unexpected"] = "05_Listings/README.md"
        self.context(code=2)

    def test_traversal_and_unsafe_verification_wildcard(self):
        for path in ("../outside.md", "06_Queue/**/review.md"):
            with self.subTest(path=path):
                self.mapping["verification"] = path
                self.context("--focus", "alpha", code=2)

    def test_symlinked_verification_is_rejected(self):
        target = self.base / "outside.md"
        target.write_text("# Fictional outside review\n", encoding="utf-8")
        self.review_path.unlink()
        symlink_or_skip(self.review_path, target)
        self.context("--focus", "alpha", code=2)

    def test_focus_requires_its_verification_file(self):
        self.review_path.unlink()
        self.context("--focus", "alpha", code=2)

    def test_markdown_only_map(self):
        self.mapping = {"instructions": "CLAUDE.md", "project": "00_Facts/STATUS.md"}
        result = self.context()
        self.assertEqual(result["records"], self.mapping)
        self.assertNotIn("task_count", result)

    def test_map_is_explicit_private_and_strict(self):
        for path in (self.map_path, self.root / "records.json"):
            path.write_text('{"project":"CLAUDE.md","project":"CLAUDE.md"}', encoding="utf-8")
            self.cli("context.py", "--map", path, code=2)
        self.map_path = self.root / "records.json"
        self.context(code=2)

    def test_folder_cannot_escape_and_other_context_options_are_rejected(self):
        self.context("--role", "reviewer", "--focus", "alpha", code=2)
        self.table_path.write_bytes(b"slug,stage,folder\nalpha,New,../elsewhere\n")
        self.context("--focus", "alpha", code=2)

    def test_validate_only_selected_review_but_always_check_its_prefix(self):
        self.table_path.write_bytes(b"slug,stage,folder\nalpha,New,alpha\nbravo,New,\n")
        self.assertEqual(self.context()["task_count"], 2)
        self.context("--focus", "alpha")
        self.context("--focus", "bravo", code=2)
        for prefix in ("absent", "CLAUDE.md", "CONOUT$", "LPT²"):
            self.mapping["verification"] = prefix + "/*/review.md"
            self.context(code=2)
