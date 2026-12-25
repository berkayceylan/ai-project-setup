"""Non-code workflows can start fresh or reuse an established queue."""

import json

from test_assessment import snapshot
from test_discovery import SCRIPTS, WorkspaceTest


EXAMPLES = {
    "research": "references.bib",
    "document-management": "document-register.csv",
    "personal-knowledge": "knowledge-map.md",
    "career-management": "applications.csv",
    "content-production": "editorial-calendar.csv",
    "business-operations": "operations-register.csv",
}


class NonCodeTest(WorkspaceTest):
    def test_generic_queue_is_not_enough_to_infer_a_private_domain(self):
        self.assertEqual(json.loads(self.cli("profiles.py"))["profiles"], [])

    def test_all_six_markers_have_actionable_guidance_and_no_tool_requirement(self):
        for marker in EXAMPLES.values():
            (self.root / marker).touch()
        profiles = json.loads(self.cli("profiles.py"))["profiles"]
        self.assertCountEqual([row["name"] for row in profiles], EXAMPLES)
        for row in profiles:
            self.assertEqual(row["tools"], {})
            self.assertIn(EXAMPLES[row["name"]], row["evidence"])
            self.assertTrue((SCRIPTS.parent / row["guide"]).is_file())
            self.assertTrue(all(row["workflow"][key] for key in ("source", "check", "gate")))

    def test_existing_queue_can_use_guidance_without_migration(self):
        before = snapshot(self.base)
        report = json.loads(self.cli("adopt.py", "--mode", "existing", "--enable", "handoff",
                                     "--enable", "verification", "--focus", "alpha",
                                     "--map", SCRIPTS.parent / "assets/records.example.json",
                                     "--profile", "career-management", "--profile", "career-management"))
        self.assertEqual(len(report["profiles"]), 1)
        self.assertIn("approval", report["profiles"][0]["gate"])
        self.assertEqual(report["plan"][0]["status"], "Needs review")
        self.assertEqual(report["plan"][1]["state"], "reuse-source")
        self.assertEqual(report["plan"][1]["evidence"], "unverified")
        self.assertEqual(report["plan"][1]["source"], "06_Queue/alpha/review.md")
        self.assertEqual(snapshot(self.base), before)

    def test_explicit_mixed_profiles_keep_the_standard_five_files(self):
        self.root = self.base / "new"
        self.root.mkdir()
        self.cli("scaffold.py", "--goal", "Publish a research website", "--tools", "offline",
                 "--profile", "research", "--profile", "web-development", "--profile", "research",
                 "--write")
        self.assertEqual(len([p for p in self.root.rglob("*") if p.is_file()]), 5)
        project = (self.root / "docs/ai/PROJECT.md").read_text(encoding="utf-8")
        self.assertIn("research, web-development", project)
        self.assertEqual(project.count("Trace each claim"), 1)
        self.assertFalse((self.root / ".git").exists())

    def test_manual_assessment_accepts_mixed_non_code_profiles(self):
        for name in EXAMPLES:
            with self.subTest(name=name):
                output = json.loads(self.cli("adopt.py", "--profile", name, "--profile", "research"))
                self.assertEqual(output["profiles"][0]["name"], name)
                self.assertTrue(output["read_only"])
                self.assertNotIn("plan", output)
