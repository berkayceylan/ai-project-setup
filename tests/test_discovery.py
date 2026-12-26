"""Check discovery against a wholly fictional established project."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli, symlink_or_skip
from existing_fixture import make_workspace, PRIVATE_TEST_MARKER

SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "fictional career"
        make_workspace(self.root)

    def cli(self, script, *args, code=0):
        result = run_cli([sys.executable, "-S", str(SCRIPTS / script), str(self.root), *args],
                         cwd=self.base, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn(PRIVATE_TEST_MARKER, result.stdout + result.stderr)
        return result.stdout if code == 0 else result.stderr


class DiscoveryTest(WorkspaceTest):
    def test_source_candidates_are_hints_and_refresh_without_git(self):
        desk = self.root / "desk"
        desk.mkdir()
        for name in ("Issue-2027-09-11.md", "issue-2027-09-11-b.md", "issue.txt",
                     "other.csv", ".issue.md", "issue-2027-02-31.md"):
            (desk / name).write_text(PRIVATE_TEST_MARKER, encoding="utf-8")
        args = ("discovery.py", "--sources", "desk", "--topic", "issue")
        first = json.loads(self.cli(*args))
        self.assertTrue(first["review_required"])
        self.assertEqual(len(first["candidates"]), 4)
        self.assertEqual([x["filename_date"] for x in first["candidates"]],
                         ["2027-09-11", "2027-09-11", None, None])
        self.assertTrue(first["warnings"])
        (desk / "issue-2027-10-02.md").write_text("Withdrawn.", encoding="utf-8")
        current = json.loads(self.cli(*args))
        self.assertEqual(current["candidates"][0]["filename_date"], "2027-10-02")
        self.assertNotIn("approved", current)

    def test_source_directory_stays_in_scope(self):
        for bad in ("/tmp", "../desk", "a//b", "secrets", ".git", "missing", ""):
            self.cli("discovery.py", "--sources", bad, code=2)
        self.cli("discovery.py", "--topic", "issue", code=2)
        symlink_or_skip(self.root / "alias", self.base, target_is_directory=True)
        self.cli("discovery.py", "--sources", "alias", code=2)

    def scan(self):
        return json.loads(self.cli("discovery.py"))

    def test_scoped_rules_csv_config_and_gates(self):
        (self.root / "05_Listings/AGENTS.md").write_text("Review only", encoding="utf-8")
        result = self.scan()
        by_path = {row["path"]: row for row in result["records"]}
        self.assertTrue(result["review_required"])
        self.assertEqual(by_path["05_Listings/AGENTS.md"]["role"], "instructions")
        rules = by_path["CLAUDE.md"]["signals"]
        for key in ("language", "routing", "read-only", "writes", "external", "approval"):
            self.assertTrue(rules[key])
        self.assertEqual(by_path["06_Queue/_state.csv"]["columns"], ["slug", "stage", "folder"])
        self.assertEqual(by_path[".claude/settings.json"]["role"], "configuration")
        self.assertEqual(by_path["06_Queue/alpha/review.md"]["role"], "verification")
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_no_follow_or_private_paths(self):
        for name in (".git", "node_modules", "private", "secrets"):
            (self.root / name).mkdir()
            (self.root / name / "AGENTS.md").touch()
        symlink_or_skip(self.root / "AGENTS.md", self.root / "CLAUDE.md")
        result = self.scan()
        self.assertNotIn("AGENTS.md", json.dumps(result))
        self.assertIn("Skipped linked entries.", result["warnings"])

    def test_bounded_scan_reports_incomplete_data(self):
        deep = self.root / "a/b/c/d/e"
        deep.mkdir(parents=True)
        (deep / "instructions.md").touch()
        (self.root / "tasks.csv").write_bytes(b"x" * 9000)
        (self.root / "rules.md").write_bytes(b"x" * 70000)
        result = self.scan()
        self.assertNotIn("instructions.md", json.dumps(result))
        self.assertTrue(next(r for r in result["records"] if r["path"] == "rules.md")["partial"])
        self.assertGreaterEqual(len(result["warnings"]), 2)

    def test_missing_root_is_never_created(self):
        self.root = self.base / "absent"
        self.cli("discovery.py", code=2)
        self.assertFalse(self.root.exists())
