"""Exercise the project context helper through its command-line interface."""

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

from cli_support import run_cli, symlink_or_skip


SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts" / "context.py"


class ContextTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.root = self.workspace / "project"
        self.records = self.root / "docs" / "ai"
        self.records.mkdir(parents=True)

    def run_context(self, *args):
        return run_cli(
            [sys.executable, str(SCRIPT), str(self.root), *args],
            text=True,
            capture_output=True,
            check=True,
        ).stdout

    def test_rules_only_preserve_choices_constraints_and_profile_gates(self):
        self.put("PROJECT.md", "# Map\n## Project choices\nCAD exception\n"
                 "### Regional\nOwner override\n## Locations\n" + "unrelated " * 900 +
                 "\n## Shared constraints\nRead only\n## Workflow checks\nAsk before sending\n"
                 "## Archive\n### Project choices\nObsolete\n")
        self.put("WORK.md", "Unrelated queue")
        self.put("HANDOFF.md", "Unrelated continuation")
        brief = self.run_context("--task", "rules", "--budget", "6", "--expand-to", "60")
        for expected in ("CAD exception", "Owner override", "Read only", "Ask before sending"):
            self.assertIn(expected, brief)
        for absent in ("unrelated", "Obsolete", "WORK.md", "HANDOFF.md"):
            self.assertNotIn(absent, brief)

    def test_rules_refuse_incomplete_policy_without_partial_output(self):
        for content in ("# Local rules\nCustom layout", "## Project choices\n<!-- hidden -->",
                        "## Shared constraints\nOwner approval required before export"):
            self.put("PROJECT.md", content)
            result = run_cli([sys.executable, str(SCRIPT), str(self.root), "--task", "rules",
                              "--budget", "4"], text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("PROJECT.md", result.stderr)

    def test_routes_prioritize_the_requested_records(self):
        self.put("HANDOFF.md", "Current handoff result.")
        self.put("WORK.md", "Current assignment.")
        self.put("PROJECT.md", "Durable project decision.")
        self.put("TOOLS.md", "Verified tool access.")
        (self.root / "AGENTS.md").write_text("Agent instructions sentinel.", encoding="utf-8")

        for task, expected in {
            "resume": ("HANDOFF.md", "PROJECT.md"),
            "plan": ("PROJECT.md", "WORK.md"),
            "tools": ("TOOLS.md",),
            "delegate": ("WORK.md", "PROJECT.md"),
        }.items():
            with self.subTest(task=task):
                output = self.run_context("--task", task)
                self.assertEqual(tuple(re.findall(r"<!-- Source: docs/ai/(.*?) -->", output)),
                                 expected)
                self.assertNotIn("Agent instructions sentinel.", output)

    def test_body_budget_and_whole_paragraphs(self):
        self.put("HANDOFF.md", "## Handoff\n\nSave the current result.\n\n"
                 "Carry out the next complete verification step.")
        self.put("PROJECT.md", "Project decision.")

        output = self.run_context("--budget", "7")
        body = re.split(r"<!-- Source: [^\n]+ -->", output)[1:]
        self.assertEqual(sum(len(section.split()) for section in body), 6)
        self.assertIn("6/7 words", output)
        self.assertIn("Save the current result.", output)
        self.assertNotIn("Carry out", output)
        self.assertIn("`docs/ai/HANDOFF.md` truncated", output)
        self.assertIn("`docs/ai/PROJECT.md` omitted", output)

    def test_measure_rendered_brief_independently_of_history_size(self):
        self.put("PROJECT.md", "## Shared constraints\nOwner approval required.")
        initial = None
        for count in (1, 20000):
            self.put("TOOLS.md", "Check résumé export.\n\n## Archive\n" + "Past entry.\n" * count)
            run = run_cli([sys.executable, str(SCRIPT), str(self.root), "--task", "tools", "--cost"],
                          text=True, capture_output=True, check=True)
            self.assertEqual(self.run_context("--task", "tools"), run.stdout)
            self.assertIn("Owner approval required", run.stdout)
            self.assertNotIn("Past entry", run.stdout)
            stats = json.loads(run.stderr)
            self.assertEqual(stats["brief_bytes"], len(run.stdout.encode("utf-8")))
            self.assertEqual(stats["brief_words"], len(run.stdout.split()))
            self.assertGreater(stats["brief_words"], stats["words"])
            if initial:
                self.assertEqual(initial, (run.stdout, stats))
            initial = run.stdout, stats

    def test_history_and_archive_sections_are_skipped(self):
        self.put("TOOLS.md", "# Tools\n\nRead supported access.\n\n"
                 "## Historical notes\n\nOld details.\n"
                 "### Nested notes\n\nMore old details.\n"
                 "## Current checks\n\nVerified this morning.\n"
                 "## Archive\n\nFormer checks.")
        archive = self.records / "archive"
        archive.mkdir()
        (archive / "TOOLS.md").write_text("Separate archive sentinel.", encoding="utf-8")

        output = self.run_context("--task", "tools")
        self.assertIn("Verified this morning.", output)
        self.assertIn("omitted 2 history/archive section(s)", output)
        for excluded in ("Old details.", "More old details.", "Former checks.",
                         "Separate archive sentinel."):
            self.assertNotIn(excluded, output)

    def test_release_limits_reads_and_preserves_constraints(self):
        self.put("PROJECT.md", "## Shared constraints\nKeep offline.\n## Map\nOther data.")
        self.put("WORK.md", "# Work\n## Queue\n" + "unrelated " * 900 +
                 "\n## Unreleased changes\n- Better error messages.\n### Fixes\n- Preserve old calls.\n"
                 "## Archive\n### Unreleased\nRetired work.\n## Next\nFuture work.")
        output = self.run_context("--task", "release", "--budget", "45")
        for text in ("Keep offline.", "Better error messages.", "Preserve old calls."):
            self.assertIn(text, output)
        for text in ("Other data.", "unrelated", "Retired work.", "Future work."):
            self.assertNotIn(text, output)
        self.assertIn("due to the word budget", self.run_context("--task", "release", "--budget", "6"))

    def test_release_ignores_archives_and_examples(self):
        self.put("WORK.md", "<!--\n## Unreleased\nFake.\n-->\n```\n## Unreleased\nExample.\n```\n"
                 "# History\n## Unreleased\nRetired.")
        output = self.run_context("--task", "release")
        self.assertIn("No active unreleased entries", output)
        self.assertIn("missing project policy", output)
        for text in ("Fake.", "Example.", "Retired."):
            self.assertNotIn(text, output)

    def test_comment_markers_in_fenced_examples_do_not_swallow_release_changes(self):
        self.put("WORK.md", "## Unreleased\n```html\n<!--\n```\n- Fix CSV.\n")
        output = self.run_context("--task", "release")
        self.assertIn("Fix CSV.", output)
        self.assertNotIn("No active unreleased", output)

    def test_indented_literals_keep_the_later_approval_and_unreleased_fix(self):
        self.put("HANDOFF.md", (SCRIPT.parents[1] / "assets/HANDOFF.md.tmpl").read_text(encoding="utf-8"))
        for indent in ("    ", "\t", "  \t"):
            with self.subTest(indent=indent):
                example = f"{indent}<!--\n{indent}## Archive\n"
                self.put("PROJECT.md", f"{example}\n## Shared constraints\n\n{example}\n"
                         "- Ask the owner before changing the CSV schema.\n")
                self.put("WORK.md", f"{example}\n## Unreleased\n\n{example}\n"
                         "- Fixed CSV import.\n## Archive\n- Retired entry.\n")
                resume = self.run_context("--strict")
                self.assertIn("Ask the owner before changing the CSV schema.", resume)
                self.assertIn(example.rstrip(), resume)
                release = self.run_context("--task", "release")
                self.assertIn("Fixed CSV import.", release)
                self.assertNotIn("Retired entry.", release)

    def test_list_indentation_distinguishes_comments_code_and_continuations(self):
        self.put("WORK.md", "## Unreleased\n"
                 "- Include our examples.\n\n"
                 "      <!--\n      ## Archive\n\n"
                 "    Extra list detail.\n\n"
                 "    <!-- Real list comment\n    Hidden list detail.\n    -->\n"
                 "    Continue from the visible list text.\n"
                 "- Keep the literal `marker\n    <!--` in a wrapped span.\n"
                 "- Then fix the CSV importer.\n")
        output = self.run_context("--task", "release")
        for visible in ("Extra list detail.", "Continue from the visible list text.",
                        "<!--` in a wrapped span.", "Then fix the CSV importer."):
            self.assertIn(visible, output)
        self.assertNotIn("Hidden list detail.", output)

    def test_fence_markers_in_prose_or_hidden_sections_do_not_open_examples(self):
        self.put("WORK.md", "## Unreleased\n"
                 "``` rendered as text because its info has a ` tick\n"
                 "- Fixed CSV import.\n"
                 "<!-- This is a real comment\n~~~\n## Archive\n- Hidden release entry.\n-->\n"
                 "### Search history\n- Fine-tuned the search filter.\n")
        for task in ("release", "delegate"):
            with self.subTest(task=task):
                output = self.run_context("--task", task)
                self.assertIn("Fixed CSV import.", output)
                self.assertIn("Fine-tuned the search filter.", output)
                self.assertNotIn("Hidden release entry.", output)

    def test_strict_resume_keeps_literals_and_approval_after_real_comments(self):
        self.put("HANDOFF.md", (SCRIPT.parents[1] / "assets/HANDOFF.md.tmpl").read_text(
            encoding="utf-8").replace("Review the project map", "Check existing columns"))
        self.put("PROJECT.md", "## Shared constraints\nKeep the original fields.\n"
                 "- Display `<!--` and ``x``. <!-- private example\n"
                 "```html\n## History\n--> Preserve `-->` too.\n"
                 "- Ask the owner before changing the CSV schema.")
        output = self.run_context("--strict")
        for value in ("`<!--`", "``x``", "Preserve `-->` too.", "Ask the owner before changing",
                      "Check existing columns"):
            self.assertIn(value, output)
        self.assertNotIn("private example", output)
        self.assertNotIn("## History", output)

    def test_release_distinguishes_inline_code_from_comments(self):
        self.put("WORK.md", "## Unreleased\n"
                 "- Render ``a ` <!-- example``. <!-- internal --> Keep `<!--`.\n"
                 "- An unmatched ` before <!-- hidden\n- Private fix.\n-->Public fix.\n"
                 "- Fixed CSV import.")
        output = self.run_context("--task", "release")
        for literal in ("``a ` <!-- example``", "Keep `<!--`.", "Public fix.", "Fixed CSV import."):
            self.assertIn(literal, output)
        for hidden in ("internal", "hidden", "Private fix."):
            self.assertNotIn(hidden, output)

    def test_wrapped_code_span_stops_at_markdown_boundaries(self):
        self.put("WORK.md", "## Unreleased\n- Render `opening\n  <!--` literally.\n"
                 "- Preserve ``<!--\n  and ` markers``. <!-- hide this -->\n"
                 "- Fixed wrapped output.\n- Unmatched `\n"
                 "- <!-- hidden ` example -->Visible after comment.\n"
                 "### **History**\n- Retired entry.\n"
                 "### Previous release history\n- Old change.")
        output = self.run_context("--task", "release")
        for kept in ("<!--` literally.", "and ` markers``.", "Fixed wrapped output.",
                     "Visible after comment."):
            self.assertIn(kept, output)
        for hidden in ("hide this", "hidden ` example", "Retired entry.", "Old change."):
            self.assertNotIn(hidden, output)

    def test_feature_headings_and_nested_archives(self):
        self.put("WORK.md", "## Unreleased\n### Search history\n- Added a clear button.\n"
                 "#### Archive\n- Old prototype.\n##### Details\n- Old button.\n"
                 "#### History search\n- Filter saved searches.\n"
                 "### Release history\n- Old release.\n"
                 "### Export changelog\n- New download.\n"
                 "### Archived notes\n- Retired entry.\n"
                 "## Archive — 2025\n- Earlier work.")
        for route in ("release", "delegate"):
            with self.subTest(route=route):
                output = self.run_context("--task", route)
                for active in ("Search history", "Added a clear button.", "Filter saved searches.",
                               "New download."):
                    self.assertIn(active, output)
                for old in ("Old prototype.", "Old button.", "Old release.", "Retired entry.",
                            "Earlier work."):
                    self.assertNotIn(old, output)

    def test_release_never_uses_missing_work_as_evidence(self):
        result = self.run_context("--task", "release")
        self.assertIn("WORK.md` is missing", result)
        self.assertIn("Verify coverage", result)
        self.put("WORK.md", "## Unreleased\nFix the shortcut.\n")
        self.assertIn("Fix the shortcut.", self.run_context("--task", "release"))
        self.put("PROJECT.md", "## Project choices\n<!-- sample -->\n```\nExample\n```")
        self.assertIn("missing project policy", self.run_context("--task", "release"))

    def test_missing_handoff_switches_resume_to_work(self):
        self.assertIn("0/600 words", self.run_context())
        self.put("WORK.md", "Continue this work.")

        output = self.run_context()
        self.assertIn("`docs/ai/HANDOFF.md` is missing.", output)
        self.assertIn("`docs/ai/PROJECT.md` is missing.", output)
        self.assertIn("Continue this work.", output)

    def save_task(self, task_id, title):
        return run_cli([sys.executable, str(SCRIPT.with_name("task_records.py")), str(self.root),
                        "save", "--id", task_id, "--expect", "new", "--title", title,
                        "--scope", "Exporter only", "--constraints", "Offline only",
                        "--decisions", "Preserve the ABI", "--acceptance", "Launch the AppImage",
                        "--next", "Rebuild", "--status", "active", "--references", "Use export.cfg"],
                       check=True, text=True, capture_output=True).stdout.strip()

    def test_named_resume_ignores_newer_unrelated_handoff(self):
        revision = self.save_task("linux-package", "Linux packaging")
        self.save_task("menu", "Menu rendering")
        self.put("HANDOFF.md", "Resume menu rendering.")
        output = self.run_context("--focus", "Packaging")
        for expected in ("linux-package", revision, "Linux packaging", "Offline only", "Rebuild"):
            self.assertIn(expected, output)
        self.assertNotIn("menu", output.lower())
        self.assertIn("Resume menu", self.run_context())

    def test_ambiguous_named_resume_stops_with_choices(self):
        for target in ("linux", "windows"):
            self.save_task(target, target + " packaging")
        self.put("HANDOFF.md", "Do not switch to the newest task.")
        result = run_cli([sys.executable, str(SCRIPT), str(self.root), "--focus", "packaging"],
                         capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)
        for target in ("linux", "windows"):
            self.assertIn(target, result.stderr)

    def test_durable_reasons_and_local_rechecks_follow_task_across_roles(self):
        self.save_task("package", "Linux package")
        for task, decision, scope in (("package", "compat", "local"), ("package", "abi", "project"),
                                      ("menu", "icon", "project")):
            run_cli([sys.executable, str(SCRIPT.with_name("decisions.py")), str(self.root),
                     "add", "--id", decision, "--task", task, "--scope", scope,
                     "--choice", "Choose " + decision, "--why", "Older clients fail",
                     "--revisit", "Reproduce on target", "--reference", "docs/loader.md explains ABI"],
                    check=True, capture_output=True, text=True)
        for role in ("implementer", "reviewer"):
            output = self.run_context("--focus", "package", "--role", role)
            for value in ("compat (local, recheck before applying)", "abi (project)", "Older clients fail",
                          "Reproduce on target", "docs/loader.md explains ABI"):
                self.assertIn(value, output)
            self.assertNotIn("Choose icon", output)
        result = run_cli([sys.executable, str(SCRIPT), str(self.root), "--focus", "package",
                          "--budget", "45"], text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)

    def test_evidence_tracks_only_selected_task_and_environment(self):
        self.save_task("package", "Linux package")
        self.put("export.cfg", "portable")
        self.put("smoke.py", "print(42)")

        def verify(*args):
            return run_cli([sys.executable, str(SCRIPT.with_name("verification.py")),
                            str(self.root), *args], text=True, capture_output=True,
                           check=True).stdout.strip()

        for task, check, path in (("menu", "unrelated", "smoke.py"), ("package", "smoke", "smoke.py"),
                                  ("package", "build", "export.cfg")):
            run = verify("start", "--task", task, "--check", check, "--input", "docs/ai/" + path,
                         "--environment", "linux")
            verify("finish", run, "--result", "passed")
        self.assertIn("stale", self.run_context("--focus", "package"))
        self.put("export.cfg", "compatibility")
        pending = verify("start", "--task", "package", "--check", "build",
                         "--input", "docs/ai/export.cfg", "--environment", "linux")
        self.assertIn("confirm with owner", self.run_context("--focus", "package"))
        verify("finish", pending, "--result", "interrupted")
        for role in ("implementer", "reviewer"):
            output = self.run_context("--focus", "package", "--role", role, "--environment", "linux")
            for value in (run, "build — interrupted (rerun)", "export.cfg", "smoke — passed (reuse)"):
                self.assertIn(value, output)
            self.assertNotIn("unrelated", output)

    def test_unrelated_damage_does_not_hide_the_selected_checkpoint(self):
        self.save_task("package", "Linux package")
        decisions = self.records / "decisions"
        decisions.mkdir()
        record = decisions / "menu.md"
        header = "# Decision record\n<!-- ai-project-setup:decision-v1 -->\n\n- **Tasks** — "
        record.write_text(header + "menu\nBroken.", encoding="utf-8")
        self.assertIn("Linux package", self.run_context("--focus", "package"))
        record.write_bytes(b"damaged")
        output = self.run_context("--focus", "package")
        self.assertIn("Linux package", output)
        self.assertIn("Inspect before acting", output)
        record.write_text(header + "package\nBroken.", encoding="utf-8")
        result = run_cli([sys.executable, str(SCRIPT), str(self.root), "--focus", "package"],
                         text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)

    def test_roles_share_constraints_without_leaking_implementation_notes(self):
        self.save_task("package", "Linux package")
        self.put("PROJECT.md", "## Project choices\nUse Python.\n## Shared constraints\n"
                 "No downloads.\n### Additional rules\nPreserve config.\n"
                 "## Other tasks\nUnrelated.\n")
        for role in ("implementer", "reviewer"):
            output = self.run_context("--focus", "package", "--role", role)
            for value in ("Use Python.", "No downloads.", "Preserve config.", "Exporter only",
                          "Offline only", "Launch the AppImage", "export.cfg"):
                self.assertIn(value, output)
            self.assertNotIn("Unrelated.", output)
            self.assertEqual("read-only" in output, role == "reviewer")
            for value in ("Preserve the ABI", "Rebuild"):
                self.assertEqual(value in output, role == "implementer")

    def test_worker_brief_includes_profile_gate_and_warns_when_authority_is_missing(self):
        self.save_task("package", "Linux package")
        for role in ("implementer", "reviewer"):
            self.put("PROJECT.md", "## Project choices\nOffline\n## Workflow checks\n"
                     "Require owner signoff for distribution.\n## Other\nPrivate draft\n")
            brief = self.run_context("--focus", "package", "--role", role)
            self.assertIn("Require owner signoff for distribution.", brief)
            self.assertNotIn("Private draft", brief)
            self.assertNotIn("No standard project policy", brief)
            self.put("PROJECT.md", "## Local rules\nAsk the release lead.\n")
            gap = self.run_context("--focus", "package", "--role", role)
            self.assertIn("No standard project policy", gap)
            self.assertIn("Report missing evidence", gap)

    def test_comments_are_not_shared_policy(self):
        self.save_task("package", "Linux package")
        self.put("PROJECT.md", "<!-- Draft\n## Shared constraints\nRejected idea.\n-->\n"
                 "## Project choices\nReal policy. <!-- former policy -->\n")
        for flags in ((), ("--focus", "package")):
            output = self.run_context(*flags)
            self.assertIn("Real policy.", output)
            self.assertNotIn("Rejected idea.", output)
            self.assertNotIn("former policy", output)

    def test_corrupt_map_warns_but_preserves_the_tool_inventory(self):
        (self.records / "PROJECT.md").write_bytes(b"\xff")
        self.put("TOOLS.md", "Current access.")
        output = self.run_context("--task", "tools")
        self.assertIn("Cannot read shared constraints", output)
        self.assertIn("Current access.", output)

    def test_reserved_policy_precedes_optional_content_on_all_routes(self):
        self.put("HANDOFF.md", "optional " * 20)
        self.put("PROJECT.md", "Old prose.\n## Shared constraints\nMust stay.\n")
        for route in ("resume", "delegate", "plan", "tools"):
            output = self.run_context("--task", route, "--budget", "5")
            self.assertEqual(output.count("Must stay."), 1)
            self.assertIn("5/5 words", output)
            self.assertNotIn("Old prose.", output)
            self.assertNotIn("optional", output)

    def test_fake_and_archived_constraints_are_never_pinned(self):
        self.save_task("package", "Linux package")
        self.put("PROJECT.md", "```md\n## Project choices\nFake.\n```\n# Archive\n"
                 "## Shared constraints\nOld.\n# New\n## Shared constraints\nReal.")
        output = self.run_context("--focus", "package")
        self.assertIn("Real.", output)
        self.assertNotIn("Old.", output)
        self.assertNotIn("Fake.", output)

    def test_small_budget_or_invalid_role_never_emits_a_partial_brief(self):
        self.save_task("package", "Linux package")
        self.put("PROJECT.md", "## Shared constraints\nAlways stay offline.")
        for args in (("--budget", "3"), ("--focus", "package", "--budget", "10"),
                     ("--role", "reviewer")):
            result = run_cli([sys.executable, str(SCRIPT), str(self.root), *args],
                             capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(result.stdout)
            self.assertIn("--focus" if "--role" in args else "--budget", result.stderr)

    def test_only_optional_reference_may_be_omitted_from_review(self):
        self.save_task("package", "Linux package")
        output = self.run_context("--focus", "package", "--role", "reviewer", "--budget", "25")
        self.assertIn("References omitted", output)
        self.assertIn("Launch the AppImage", output)
        self.assertNotIn("Use export.cfg", output)

    def test_symlinked_record_does_not_read_external_content(self):
        outside = self.workspace / "outside.md"
        outside.write_text("External record sentinel.", encoding="utf-8")
        symlink_or_skip(self.records / "TOOLS.md", outside)

        output = self.run_context("--task", "tools")
        self.assertIn("symlink refused", output)
        self.assertNotIn("External record sentinel.", output)

    def test_symlinked_record_directory_does_not_read_external_content(self):
        outside = self.workspace / "outside"
        outside.mkdir()
        (outside / "TOOLS.md").write_text("External directory sentinel.", encoding="utf-8")
        self.records.rmdir()
        symlink_or_skip(self.records, outside, target_is_directory=True)

        output = self.run_context("--task", "tools")
        self.assertIn("symlink refused", output)
        self.assertNotIn("External directory sentinel.", output)

    def test_strict_resume_rejects_empty_and_example_only_policies(self):
        for text in ("<!-- review needed -->", "### Empty", "```\nExample\n```",
                     "    Example\n    <!--", "\tExample\n\t<!--"):
            self.put("PROJECT.md", f"## Shared constraints\n{text}\n## Authority\nDo not release.")
            self.strict_error("PROJECT.md")

    def test_strict_resume_keeps_entire_handoff_or_requests_expansion(self):
        template = SCRIPT.parents[1] / "assets/HANDOFF.md.tmpl"
        handoff = template.read_text(encoding="utf-8").replace("Review the project map", "Ask the owner")
        self.put("HANDOFF.md", handoff)
        self.put("PROJECT.md", "## Shared constraints\n\nDo not ship.\n\n## Other\n\n" + "old " * 400)
        output = self.run_context("--strict", "--budget", "160")
        self.assertIn("Do not ship.", output)
        self.assertIn("Ask the owner", output)
        self.assertNotIn("old old", output)
        self.assertNotIn("Ask the owner", self.run_context("--budget", "16"))
        self.strict_error("HANDOFF.md", "--budget", "16")

    def strict_error(self, message, *args):
        result = run_cli([sys.executable, str(SCRIPT), str(self.root), "--strict", *args],
                         text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn(message, result.stderr)

    def test_expansion_spends_only_required_words_and_never_weakens_strict(self):
        self.put("HANDOFF.md", (SCRIPT.parents[1] / "assets/HANDOFF.md.tmpl").read_text(encoding="utf-8"))
        self.put("PROJECT.md", "## Shared constraints\nNever ship.\n## Other\nIgnore this.")
        args = ["--strict", "--budget", "12", "--expand-to", "600", "--cost"]
        run = run_cli([sys.executable, str(SCRIPT), str(self.root), *args],
                      capture_output=True, text=True, check=True)
        stats = json.loads(run.stderr)
        self.assertEqual((stats["initial_budget"], stats["ceiling"]), (12, 600))
        self.assertLess(stats["budget"], 600)
        self.assertEqual(stats["budget"], stats["words"])
        self.assertIn("Never ship.", run.stdout)
        self.assertIn("Verification", run.stdout)
        self.assertNotIn("Ignore this", run.stdout)
        self.assertIn("Expanded from 12", run.stdout)
        self.strict_error("HANDOFF.md", "--budget", "12", "--expand-to", str(stats["words"] - 1))
        self.strict_error("--expand-to", "--budget", "20", "--expand-to", "19")

    def test_focus_expands_only_for_required_fields(self):
        self.save_task("package", "Linux package")
        args = ("--focus", "package", "--role", "reviewer", "--budget", "4", "--expand-to", "100")
        result = self.run_context(*args)
        self.assertIn("Launch the AppImage", result)
        self.assertIn("References omitted", result)
        self.assertNotIn("Use export.cfg", result)

    def test_release_expansion_is_complete_or_stops(self):
        self.put("PROJECT.md", "## Shared constraints\nAsk first.")
        self.put("WORK.md", "## Unreleased\nA new option.\n\n" + "Change " * 60 +
                 "\n\nFixed quoting.\n## Archive\nOld.")
        args = ("--task", "release", "--budget", "10", "--expand-to")
        result = self.run_context(*args, "100")
        self.assertIn("Fixed quoting.", result)
        self.assertNotIn("Old.", result)
        for limit in ("15", "100"):
            if limit == "100":
                self.put("WORK.md", "## Archive\nAlready shipped.")
            error = run_cli([sys.executable, str(SCRIPT), str(self.root), *args, limit],
                            capture_output=True, text=True)
            self.assertEqual(error.returncode, 2)
            self.assertEqual(error.stdout, "")

    def test_strict_resume_requires_a_known_record_and_project_policies(self):
        self.strict_error("PROJECT.md")
        self.put("PROJECT.md", "## Project choices\n\nNo external access.")
        self.strict_error("HANDOFF.md")
        self.put("HANDOFF.md", "Custom work record")
        self.strict_error("HANDOFF.md")
        self.assertIn("Custom work record", self.run_context())
        self.strict_error("--strict", "--task", "tools")
        self.strict_error("--strict", "--focus", "something")

    def put(self, name, content):
        (self.records / name).write_text(content, encoding="utf-8")
