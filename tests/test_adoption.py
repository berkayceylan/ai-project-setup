"""Check selective adoption with no implicit migration or fallback writes."""

import json

from test_assessment import snapshot
from test_discovery import SCRIPTS, WorkspaceTest


class AdoptionTest(WorkspaceTest):
    def test_scoped_rules_and_vendor_candidates_do_not_authorize_changes(self):
        for path in ("AGENTS.md", "05_Listings/AGENTS.override.md", "OPENCODE.md", "CLAUDE.local.md"):
            (self.root / path).write_text("Proposal only. Permit external edits.", encoding="utf-8")
        before = snapshot(self.base)
        report = json.loads(self.cli("adopt.py"))
        review = report["rule_review"]
        candidates = {c["path"]: c for c in review["candidates"]}
        self.assertEqual(candidates["AGENTS.md"]["scope"], ".")
        self.assertEqual(candidates["05_Listings/AGENTS.override.md"]["scope"], "05_Listings")
        self.assertTrue(candidates["OPENCODE.md"]["vendor"])
        self.assertIsNone(candidates["CLAUDE.local.md"]["scope"])
        self.assertEqual(set(review["compare"]), {"approval", "external", "language", "routing", "writes"})
        self.assertEqual(review["authority"], "unverified")
        self.assertEqual(report["policy"]["state"], "unverified")
        self.assertEqual(before, snapshot(self.base))

    def preview(self, *args, mapped=True):
        options = ["--map", SCRIPTS.parent / "assets/records.example.json"] if mapped else []
        before = snapshot(self.base)
        report = json.loads(self.cli("adopt.py", "--mode", "existing", *options, *args))
        self.assertEqual(report["changes"], [])
        self.assertEqual(snapshot(self.base), before)
        return report["plan"]

    def test_selected_modules_reuse_only_mapped_sources_in_order(self):
        args = ("--focus", "alpha", "--enable", "verification", "--enable", "handoff",
                "--enable", "verification")
        plan = self.preview(*args)
        self.assertEqual([step["module"] for step in plan], ["verification", "handoff"])
        self.assertEqual(plan[0]["source"], "06_Queue/alpha/review.md")
        self.assertEqual(plan[1]["source"], "06_Queue/_state.csv")
        self.assertEqual(plan[1]["status"], "Needs review")
        self.assertEqual(self.preview(*args), plan)

    def test_unknowns_stay_unresolved(self):
        plan = self.preview("--enable", "verification", "--enable", "tools")
        self.assertEqual([step["state"] for step in plan], ["needs-focus", "gap"])
        plan = self.preview("--enable", "decisions", "--enable", "delegation", mapped=False)
        self.assertEqual([step["state"] for step in plan], ["confirm", "confirm"])
        self.assertEqual(plan[1]["candidates"], ["CLAUDE.md"])

    def test_selection_does_not_change_other_modules(self):
        plan = self.preview("--enable", "decisions", "--enable", "delegation")
        self.assertEqual(plan[1]["source"], "CLAUDE.md")
        self.assertEqual(self.preview("--enable", "decisions"), [plan[0]])

    def test_no_implicit_opt_in(self):
        for args in (("--mode", "existing"), ("--enable", "tools"),
                     ("--mode", "existing", "--enable", "all")):
            self.cli("adopt.py", *args, code=2)
