"""Check selective adoption with no implicit migration or fallback writes."""

import json

from test_assessment import snapshot
from test_discovery import SCRIPTS, WorkspaceTest


class AdoptionTest(WorkspaceTest):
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
