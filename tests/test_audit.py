"""Verify project readiness through the read-only audit CLI."""

from datetime import date, timedelta
import json
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli, symlink_or_skip


SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"
RECORDS = Path("docs/ai")
EXIT_CODES = {"pass": 0, "review": 1, "blocked": 2}


class AuditTest(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name) / "sample project"
        self.root.mkdir()

    def run_script(self, script, *args):
        return run_cli(
            [sys.executable, str(SCRIPTS / script), str(self.root), *args],
            cwd=self.root,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )

    def write(self, path, content):
        (self.root / path).write_text(content, encoding="utf-8")

    def write_tools(self, checked=None, capability="Python", status="Verified"):
        self.write(
            RECORDS / "TOOLS.md",
            "# Tool checks\n\n"
            f"Checked on {checked or date.today()} for local development.\n\n"
            "| Capability and purpose | Required or optional | Status | Evidence or failure | Source, fallback or action |\n"
            "| --- | --- | --- | --- | --- |\n"
            f"| {capability} | Required | {status} | Check exit status recorded | See current work |\n",
        )

    def write_ready_project(self):
        (self.root / RECORDS).mkdir(parents=True)
        self.write(
            "AGENTS.md",
            "# Project instructions\n\nOwner conversation — Turkish\n\n"
            "- [Project map](docs/ai/PROJECT.md)\n"
            "- [Work log](docs/ai/WORK.md)\n"
            "- [Tool checks](docs/ai/TOOLS.md)\n"
            "- [Session handoff](docs/ai/HANDOFF.md)\n",
        )
        self.write("app.py", 'print("Hello")\n')
        self.write(RECORDS / "PROJECT.md", "# Project map\n\nVerify [the entry point](../../app.py) with Python.\n")
        self.write(RECORDS / "WORK.md", "# Current work\n\nThe entry point prints a greeting. Next, check its output.\n")
        self.write_tools()
        result = self.run_script(
            "handoff.py",
            "--write",
            "--done", "Recorded the project entry point.",
            "--pending", "Check the greeting.",
            "--failed", "No failed checks.",
            "--issues", "No known issues.",
            "--changed", "Added app.py and the project records.",
            "--next", "Run app.py.",
            "--verify", "Run python3 app.py and confirm it prints Hello.",
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_worker_limit_is_distinct_from_current_usage(self):
        self.write_ready_project()
        entry = self.root / "AGENTS.md"
        text = entry.read_text(encoding="utf-8")
        for declaration in ("## Parallel workers — 0", "- Parallel workers — 0",
                            "**Parallel workers**: -1", "## Parallel workers — 3\n- Parallel workers — 2"):
            with self.subTest(declaration=declaration):
                self.write("AGENTS.md", text + "\n" + declaration + "\n")
                self.assert_audit("blocked")
        self.write("AGENTS.md", text + "\n## Parallel workers — 2\nActive workers — 0\n")
        self.assert_audit("pass", "--expect-workers", "2")
        self.write("AGENTS.md", text + "\n## History\n### Parallel workers — 0\n")
        self.assert_audit("pass")

    def test_transition_requires_the_requested_worker_cap(self):
        self.write_ready_project()
        entry = self.root / "AGENTS.md"
        text = entry.read_text(encoding="utf-8")
        self.assert_audit("blocked", "--expect-workers", "2")
        for hidden in ("<!--\nParallel workers — 2\n-->", "## History\nParallel workers — 2",
                       "```text\nParallel workers — 2\n```"):
            self.write("AGENTS.md", text + "\n" + hidden)
            self.assert_audit("blocked", "--expect-workers", "2")
        for cap in ("2", "3"):
            self.write("AGENTS.md", text + f"\n- Parallel workers — {cap}\n")
            self.assert_audit("pass", "--expect-workers", cap)
            self.assert_audit("blocked", "--expect-workers", "4")

    def assert_audit(self, status, *args):
        result = self.run_script("audit.py", "--json", *args)
        self.assertEqual(result.returncode, EXIT_CODES[status], result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], status)
        findings = report["findings"]
        if status == "pass":
            self.assertEqual(findings, [])
        else:
            expected_level = {"review": "warning", "blocked": "error"}[status]
            self.assertIn(expected_level, {finding["level"] for finding in findings})
            for finding in findings:
                for field in ("code", "path", "message"):
                    self.assertIsInstance(finding[field], str)
        return findings

    def test_memory_audit_resolves_lifecycle_links_and_completed_work_read_only(self):
        self.write_ready_project()

        def run(script, *args):
            result = self.run_script(script + ".py", *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.strip()

        def decision(name, choice, *extra):
            run("decisions", "add", "--id", name, "--task", "package", "--choice", choice,
                "--why", "Compatibility", "--scope", "project", "--revisit", "New driver",
                "--reference", "[source](../../../app.py)", "--topic", "renderer", *extra)

        decision("old", "legacy")
        decision("current", "native")
        run("task_records", "save", "--id", "package", "--expect", "new", "--status", "done",
            "--title", "Linux package", "--scope", "Package", "--decisions", "See renderer",
            "--constraints", "No network", "--next", "Review", "--acceptance", "Launch",
            "--references", "[check](../../../check.py)")
        self.assert_audit("pass")
        before = self.snapshot()
        result = self.run_script("audit.py", "--memory", "--json")
        self.assertEqual(result.returncode, 2)
        codes = {entry["code"] for entry in json.loads(result.stdout)["findings"]}
        self.assertTrue({"decision-conflict", "memory-link", "completion-evidence"} <= codes)
        self.assertEqual(self.snapshot(), before)
        run("decisions", "retire", "old", "--reason", "Driver fixed")
        self.write("check.py", "pass")
        run("requirements", "set", "--task", "package", "--id", "launch", "--expect", "new",
            "--text", "Open the package")
        self.assert_audit("review", "--memory")
        attempt = run("verification", "start", "--task", "package", "--check", "launch",
                      "--input", "check.py")
        run("verification", "finish", attempt, "--result", "passed")
        self.assert_audit("pass", "--memory")
        self.write("check.py", "changed")
        self.assert_audit("review", "--memory")
        decision("latest", "default", "--supersedes", "current")
        (self.root / RECORDS / "decisions/current.md").unlink()
        self.assert_audit("blocked", "--memory")

    def test_corrupt_memory_reports_independent_failures(self):
        self.write_ready_project()
        for folder in ("decisions", "tasks", "requirements"):
            (self.root / RECORDS / folder).mkdir()
            self.write(RECORDS / folder / "broken.md", "unknown")
        before = self.snapshot()
        report = self.run_script("audit.py", "--memory", "--json")
        self.assertEqual(report.returncode, 2)
        codes = {row["code"] for row in json.loads(report.stdout)["findings"]}
        self.assertTrue({"decision-integrity", "task-integrity", "evidence-integrity"} <= codes)
        self.assertEqual(before, self.snapshot())

    def snapshot(self):
        return {
            path.relative_to(self.root): (
                path.stat().st_mtime_ns,
                path.read_bytes() if path.is_file() else None,
            )
            for path in [self.root, *self.root.rglob("*")]
        }

    def test_completed_project_passes_without_writing(self):
        self.write_ready_project()
        before = self.snapshot()

        self.assert_audit("pass")

        self.assertEqual(self.snapshot(), before)

    def test_host_evidence_is_separate_from_file_presence(self):
        self.write_ready_project()
        self.write("CLAUDE.local.md", "Other instructions")
        before = self.snapshot()
        for host in ("claude-code", "codex", "gemini-cli", "opencode", "antigravity", "copilot", "other"):
            with self.subTest(host=host):
                result = self.run_script("audit.py", "--json", "--host", host)
                self.assertEqual(result.returncode, 1, result.stderr)
                check = json.loads(result.stdout)["instructions"]
                self.assertEqual(check["autoload"], "unknown")
                self.assertEqual(check["check_paths"], ["CLAUDE.local.md"] if host == "claude-code" else [])
        self.assert_audit("review", "--host", "gemini-cli", "--autoload", "missed")
        self.assert_audit("pass", "--host", "claude-code", "--autoload", "verified")
        self.assertEqual(self.snapshot(), before)

    def test_autoload_evidence_cannot_mask_bad_records(self):
        self.write_ready_project()
        self.write("AGENTS.override.md", "Alternate entry")
        result = self.run_script("audit.py", "--host", "codex")
        self.assertIn("AGENTS.override.md", result.stdout)
        self.assertEqual(self.run_script("audit.py", "--autoload", "verified").returncode, 2)
        (self.root / "AGENTS.md").unlink()
        self.assert_audit("blocked", "--host", "codex", "--autoload", "verified")

    def test_uncompleted_scaffold_is_blocked(self):
        result = self.run_script("scaffold.py", "--goal", "Prepare a project", "--write")
        self.assertEqual(result.returncode, 0, result.stderr)

        self.assert_audit("blocked")

    def test_resume_budget_is_optional_and_flags_omissions(self):
        self.write_ready_project()
        self.assert_audit("pass")
        self.assert_audit("review", "--resume-budget", "240")
        self.write(RECORDS / "PROJECT.md", "## Shared constraints\n\nNo deployments.\n")
        self.assert_audit("review", "--resume-budget", "10")
        self.assert_audit("pass", "--resume-budget", "240")

    def test_missing_record_is_blocked(self):
        self.write_ready_project()
        (self.root / RECORDS / "WORK.md").unlink()

        self.assert_audit("blocked")

    def test_broken_project_link_is_blocked(self):
        self.write_ready_project()
        (self.root / "app.py").unlink()

        self.assert_audit("blocked")

    def test_project_link_through_symlink_cannot_escape_root(self):
        self.write_ready_project()
        entry_point = self.root / "app.py"
        outside = self.root.with_name("outside.py")
        entry_point.rename(outside)
        symlink_or_skip(entry_point, outside)

        self.assert_audit("blocked")

    def test_conflicting_owner_languages_are_blocked(self):
        self.write_ready_project()
        with (self.root / "AGENTS.md").open("a", encoding="utf-8") as file:
            file.write("\nOwner conversation — English\n")

        self.assert_audit("blocked")

    def test_stale_tool_check_requires_review(self):
        self.write_ready_project()
        self.write_tools(checked=date.today() - timedelta(days=31))

        self.assert_audit("review")
        self.assert_audit("pass", "--max-age-days", "60")

    def test_blocked_required_tool_blocks_readiness(self):
        self.write_ready_project()
        self.write_tools(capability="MCP", status="Blocked")

        self.assert_audit("blocked")

    def test_qualified_tool_rows_need_review_without_guessing_their_priority(self):
        self.write_ready_project()
        path = self.root / RECORDS / "TOOLS.md"
        with path.open("a", encoding="utf-8") as file:
            file.write("| Scene import | Required for release | Skipped | Offline | Check the engine |\n"
                       "| Mesh conversion | Optional until needed | Blocked | No editor | Use original |\n"
                       "| Tool discovery | Optional | | CLI only | Recheck |\n")
        before = path.read_bytes()
        findings = self.assert_audit("review")
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual([row["code"] for row in findings], ["tool-format"] * 3)
        expected = ("Scene import at line 8", "Mesh conversion at line 9", "Tool discovery at line 10")
        for row, item in zip(findings, expected):
            self.assertIn(item, row["message"])
        with path.open("a", encoding="utf-8") as file:
            file.write("| Playback | Required | Blocked | No output | Connect display |\n")
        self.assertIn("blocked", {row["code"] for row in self.assert_audit("blocked")})

    def test_tool_checks_exclude_examples_archives_and_unrelated_conditions(self):
        self.write_ready_project()
        path = self.root / RECORDS / "TOOLS.md"
        current = path.read_text(encoding="utf-8")
        example = current.replace("Verified", "Blocked") + "| Export | Required later | Skipped |\n"
        self.write(RECORDS / "TOOLS.md",
                   f"<!--\n{example}-->\n\n```md\n{example}```\n\n{current}\n"
                   "| Episode | Operator | Status |\n| --- | --- | --- |\n| Pilot | Producer | Editing |\n\n"
                   f"# Archive\n{example.replace('# Tool checks', '## Previous checks')}")
        self.assert_audit("pass")

    def test_archived_tool_evidence_alone_cannot_confirm_current_access(self):
        self.write_ready_project()
        path = self.root / RECORDS / "TOOLS.md"
        table = path.read_text(encoding="utf-8").split("\n\n", 2)[2]
        self.write(RECORDS / "TOOLS.md", f"# Tool checks\n\nReviewed {date.today()}\n\n## Archive\n\n{table}")
        self.assertEqual([row["code"] for row in self.assert_audit("review")], ["tool-format"])

    def test_historical_footage_is_an_active_operation(self):
        self.write_ready_project()
        self.write_tools(capability="Tape ingest", status="Blocked")
        path = self.root / RECORDS / "TOOLS.md"
        intro, table = path.read_text(encoding="utf-8").split("| Capability", 1)
        self.write(RECORDS / "TOOLS.md", intro + "## Historical footage ingestion\n\n| Capability" + table)
        findings = self.assert_audit("blocked")
        self.assertIn("Tape ingest", findings[0]["message"])

    def test_unrelated_fresh_evidence_does_not_refresh_an_old_exporter(self):
        self.write_ready_project()
        today = date.today()
        self.write(RECORDS / "TOOLS.md",
                   f"| Exporter | Required | Verified | {today - timedelta(days=45)} | Rebuild |\n"
                   f"| UI | Optional | Verified | {today} | Review |\n")
        report = json.loads(self.run_script("audit.py", "--json").stdout)
        self.assertEqual(report["status"], "review")
        self.assertEqual(len(report["findings"]), 1)
        self.assertIn("Exporter", report["findings"][0]["message"])
        self.assert_audit("pass", "--max-age-days", "45")

    def test_missing_invalid_and_future_dates_are_independent(self):
        self.write_ready_project()
        self.write(RECORDS / "TOOLS.md",
                   f"| UI | Optional | Verified | {date.today()} | Review |\n"
                   f"| Build | Required | Verified | {date.today() + timedelta(days=1)} | |\n"
                   "| SDK | Required | Verified | 2026-02-31 | |\n"
                   f"| Export | Required | Verified | Unknown | Recheck {date.today()} |\n")
        findings = json.loads(self.run_script("audit.py", "--json").stdout)["findings"]
        self.assertEqual([f["code"] for f in findings], ["freshness", "date", "freshness"])

    def test_blocker_points_back_to_its_evidence(self):
        self.write_ready_project()
        self.write_tools(capability="Exporter", status="Blocked")
        report = json.loads(self.run_script("audit.py", "--json").stdout)
        self.assertEqual(report["supplied_observations"], 0)
        finding, = report["findings"]
        self.assertEqual(finding["code"], "blocked")
        self.assertIn("exporter", finding["message"].lower())
        lines = (self.root / finding["path"]).read_text(encoding="utf-8").splitlines()
        line = next(i for i, text in enumerate(lines, start=1) if "Exporter" in text)
        self.assertIn(str(line), finding["message"])

    def test_live_observations_can_override_a_recorded_success(self):
        self.write_ready_project()
        probes = self.root / "probes.json"
        for state, needed, required, expected in (
                ("verified", True, True, "pass"),
                ("blocked", True, True, "blocked"),
                ("unverified", True, False, "blocked"),
                ("verified", False, False, "review")):
            with self.subTest(state=state, needed=needed):
                probes.write_text(
                    json.dumps([{"name": "Python", "status": state,
                                 "needed": needed, "required": required}]),
                    encoding="utf-8",
                )
                self.assert_audit(expected, "--probes", str(probes))

    def test_new_stack_evidence_triggers_review(self):
        self.write_ready_project()
        with (self.root / RECORDS / "PROJECT.md").open("a", encoding="utf-8") as project:
            project.write("\nProject profiles — general\n")
        self.assert_audit("pass")
        self.write("project.godot", "config_version=5")
        self.assert_audit("review")

    def test_missing_route_and_optional_tool_failure_need_review(self):
        self.write_ready_project()
        with (self.root / RECORDS / "TOOLS.md").open("a", encoding="utf-8") as tools:
            tools.write("| Scene tool | Optional | Blocked | No connection | Local inspection |\n")
        self.assert_audit("review")
        self.write_tools()
        self.write("AGENTS.md", "# Instructions\n")
        self.assert_audit("review")

    def test_disabled_workers_cannot_have_a_parallel_assignment(self):
        self.write_ready_project()
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        for declaration in (
            "Subagents — off\nParallel workers — 2",
            "- Subagents — off\n- Parallel workers — 2",
            "## Subagents — off\n## Parallel workers — 2",
            "- **Subagents**: off\n- **Parallel workers**: 2",
            "- __Subagents__: off\n- __Parallel workers__: 2",
            "Display `<!--` literally.\n- **Subagents:** off\n- **Parallel workers:** 2",
            "Subagents — off\n## Parallel workers — 2",
            "## Subagents — off\n- Parallel workers — 2",
            "- **Subagents**: off\n## Parallel workers — 2",
        ):
            self.write("AGENTS.md", f"{text}\n{declaration}\n")
            for args in ((), ("--expect-workers", "2")):
                with self.subTest(declaration=declaration, args=args):
                    findings = self.assert_audit("blocked", *args)
                    self.assertIn("parallel", {finding["code"] for finding in findings})

    def test_inactive_worker_settings_do_not_conflict_with_the_active_cap(self):
        self.write_ready_project()
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.write("AGENTS.md", text + "\n## Subagents — adaptive\n"
                   "- **Parallel workers**: 2\n- Active workers — 0\n"
                   "\n<!--\n## Subagents — off\nParallel workers — 4\n-->\n"
                   "\n```markdown\n- Subagents — off\n- Parallel workers — 3\n```\n"
                   "\n## **History**\nSubagents — off\n### Parallel workers — 0\n"
                   "\n## Previous release history\n- Subagents — off\n")
        self.assert_audit("pass", "--expect-workers", "2")

    def test_worker_settings_follow_indented_literal_comment_markers(self):
        self.write_ready_project()
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        for indent in ("    ", "\t", "  \t"):
            with self.subTest(indent=indent):
                example = f"{indent}<!--\n{indent}Subagents — off\n{indent}Parallel workers — 3\n"
                self.write("AGENTS.md", f"{text}\n## Runtime policies\n\n{example}\nSubagents — adaptive\nParallel workers — 2\n")
                self.assert_audit("pass", "--expect-workers", "2")
                self.write("AGENTS.md", f"{text}\n## Runtime policies\n\n{example}\nSubagents — off\nParallel workers — 2\n")
                findings = self.assert_audit("blocked")
                self.assertIn("parallel", {finding["code"] for finding in findings})

    def test_worker_examples_do_not_count_as_active_declarations(self):
        self.write_ready_project()
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        for example in ("    Parallel workers — 2", "\tParallel workers — 2",
                        "`Parallel workers — 2`", "Display `a literal\nParallel workers — 2\nvalue`.",
                        "- Example with space for code.\n\n      Parallel workers — 2",
                        "- ```md\n  Parallel workers — 2\n  ```"):
            with self.subTest(example=example):
                self.write("AGENTS.md", f"{text}\n## Runtime policies\n\n{example}\n")
                self.assert_audit("blocked", "--expect-workers", "2")

    def test_live_list_continuations_and_real_comments_keep_their_scope(self):
        self.write_ready_project()
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.write("AGENTS.md", text + "\n100. Current settings.\n\n"
                   "     <!-- This comment is inside the list.\n"
                   "     Subagents — off\n     Parallel workers — 3\n     -->\n"
                   "     `Subagents` — adaptive\n     `Parallel workers`: 2\n")
        self.assert_audit("pass", "--expect-workers", "2")

    def test_disabled_parallel_setting_allows_serial_or_disabled_workers(self):
        self.write_ready_project()
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        for mode in ("adaptive", "off"):
            with self.subTest(mode=mode):
                self.write("AGENTS.md", f"{text}\n## Subagents — {mode}\n- **Parallel workers**: off\n")
                self.assert_audit("pass")
