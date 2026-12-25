"""Check read-only adoption against explicit policy for a fictional workspace."""

import json
import sys

from cli_support import run_cli, symlink_or_skip
from existing_fixture import PRIVATE_TEST_MARKER
from test_assessment import snapshot
from test_discovery import SCRIPTS, WorkspaceTest


class PolicyConflictTest(WorkspaceTest):
    def setUp(self):
        super().setUp()
        self.current = {
            "language": "English",
            "routing": "named",
            "approval": "required",
            "external": "disabled",
            "writable": ["06_Queue"],
            "read_only": ["00_Facts"],
        }

    def policy_file(self, proposed):
        path = self.base / "policy.json"
        path.write_text(
            json.dumps({"current": self.current, "proposed": proposed}),
            encoding="utf-8",
        )
        return path.resolve()

    def adopt(self, policy=None, *, code=0):
        command = [
            sys.executable, "-S", str(SCRIPTS / "adopt.py"), str(self.root),
            "--mode", "existing", "--enable", "handoff",
        ]
        if policy is not None:
            command.extend(("--policy", str(policy)))
        before = snapshot(self.base)
        result = run_cli(command, cwd=self.base, capture_output=True, text=True, timeout=15)
        self.assertEqual(snapshot(self.base), before)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn(PRIVATE_TEST_MARKER, result.stdout + result.stderr)
        return result

    def assert_blocked(self, policy, fields):
        report = json.loads(self.adopt(policy, code=2).stdout)
        self.assertEqual(report["policy"]["state"], "blocked")
        self.assertEqual({row["field"] for row in report["policy"]["conflicts"]}, fields)
        self.assertNotIn("plan", report)

    def test_sample_reports_all_five_conflict_fields_without_plan(self):
        self.assert_blocked(
            SCRIPTS.parent / "assets/policy.example.json",
            {"language", "routing", "approval", "external", "writes"},
        )

    def test_restrictive_proposal_with_omitted_fields_is_compatible(self):
        self.current.update(approval="none", external="enabled")
        path = self.policy_file({
            "approval": "required",
            "external": "disabled",
            "writes": ["06_Queue/alpha/review.md"],
        })
        report = json.loads(self.adopt(path).stdout)
        self.assertEqual(report["policy"]["state"], "compatible")
        self.assertEqual(report["policy"]["conflicts"], [])
        self.assertEqual([step["module"] for step in report["plan"]], ["handoff"])

    def test_writable_prefix_requires_a_component_boundary(self):
        self.assert_blocked(
            self.policy_file({"writes": ["06_Queue_other/review.md"]}),
            {"writes"},
        )

    def test_read_only_subtree_inside_writable_scope_is_protected(self):
        self.current["read_only"].append("06_Queue/alpha")
        self.assert_blocked(
            self.policy_file({"writes": ["06_Queue/alpha/review.md"]}),
            {"writes"},
        )
        report = json.loads(
            self.adopt(self.policy_file({"writes": ["06_Queue/alpha_other/review.md"]})).stdout
        )
        self.assertEqual(report["policy"]["state"], "compatible")

    def test_missing_current_value_requires_review(self):
        del self.current["language"]
        path = self.policy_file({"language": "English"})
        report = json.loads(self.adopt(path, code=1).stdout)
        self.assertEqual(report["policy"]["state"], "review")
        self.assertNotIn("plan", report)

    def test_invalid_policy_input_returns_an_error(self):
        path = (self.base / "policy.json").resolve()
        for contents in ("{", '{"current": [], "proposed": {}}'):
            with self.subTest(contents=contents):
                path.write_text(contents, encoding="utf-8")
                self.adopt(path, code=2)

    def test_symlink_cannot_redirect_a_proposed_write(self):
        symlink_or_skip(
            self.root / "06_Queue/linked", self.root / "00_Facts", target_is_directory=True,
        )
        self.assert_blocked(
            self.policy_file({"writes": ["06_Queue/linked/STATUS.md"]}),
            {"writes"},
        )

    def test_missing_policy_preserves_plan_with_unverified_advisory(self):
        report = json.loads(self.adopt().stdout)
        self.assertEqual(report["policy"]["state"], "unverified")
        self.assertEqual([step["module"] for step in report["plan"]], ["handoff"])
