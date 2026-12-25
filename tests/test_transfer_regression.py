"""Rehearse a named handoff after copying project records to another directory."""

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from cli_support import run_cli
from test_rehearsal import SCRIPTS, demo, task_records, verification


class TransferRegressionTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        workspace = Path(temporary.name)
        self.source = workspace / "source"
        self.incoming = workspace / "incoming"
        self.answers = workspace / "answers.json"
        self.last_pass = demo(self.source)

        self.shared_constraint = "Keep the build disconnected."
        project = self.source / "docs" / "ai" / "PROJECT.md"
        with project.open("a", encoding="utf-8") as record:
            record.write(self.shared_constraint + "\n")

        self.menu_next = "Check the revised menu layout."
        menu, revision = task_records.load(self.source, "menu")
        task_records.save(self.source, "menu", dict(menu, next=self.menu_next), revision)
        handoff = self.source / "docs" / "ai" / "HANDOFF.md"
        handoff.write_text(self.menu_next + "\n", encoding="utf-8")

        self.local_input = "local-preview.cfg"
        (self.source / self.local_input).write_text("preview=synthetic\n", encoding="utf-8")
        run_id = verification.start(self.source, "linux-package", "local-preview", [self.local_input])
        verification.finish(self.source, run_id, "passed")
        self.last_pass["local-preview"] = run_id

        shutil.copytree(self.source, self.incoming, ignore=shutil.ignore_patterns(self.local_input))
        self.assertTrue((self.source / self.local_input).is_file())
        self.assertFalse((self.incoming / self.local_input).exists())

    def call(self, script, root, *args):
        return run_cli(
            [sys.executable, "-B", "-S", str(SCRIPTS / script), str(root),
             "--focus", "linux-package", "--environment", "linux", *args],
            text=True,
            capture_output=True,
        )

    def brief(self, root, role):
        result = self.call("context.py", root, "--role", role)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def check_line(self, brief, check):
        matches = [line for line in brief.splitlines() if line.startswith(f"- {check} — ")]
        self.assertEqual(len(matches), 1, brief)
        return matches[0]

    def test_both_roles_recover_named_task_and_current_evidence(self):
        source_brief = self.brief(self.source, "implementer")
        self.assertIn("passed (reuse)", self.check_line(source_brief, "local-preview"))

        for role in ("implementer", "reviewer"):
            with self.subTest(role=role):
                brief = self.brief(self.incoming, role)
                for phrase in ("linux-package", "export.cfg only", self.shared_constraint,
                               "Keep the ABI.", "Open the AppImage offline.",
                               "driver (local, recheck before applying)",
                               "Default driver produced a blank preview.", "Test the target GPU.",
                               "loader (project)", "Older clients reject compression.",
                               "When old clients retire."):
                    self.assertIn(phrase, brief)
                for phrase in ("menu-check", "Menu update", self.menu_next):
                    self.assertNotIn(phrase, brief)
                implementer = role == "implementer"
                self.assertEqual("Rebuild the Linux package." in brief, implementer)
                self.assertEqual("read-only" in brief, not implementer)
                self.assertIn("passed (reuse)", self.check_line(brief, "smoke"))
                local_preview = self.check_line(brief, "local-preview")
                self.assertIn("stale (rerun)", local_preview)
                self.assertIn(self.local_input, local_preview)
                self.assertIn(self.last_pass["local-preview"], local_preview)
                build = self.check_line(brief, "build")
                self.assertIn("interrupted (rerun)", build)
                self.assertIn(self.last_pass["build"], build)

    def test_rehearsal_grade_requires_evidence_from_incoming_copy(self):
        # The answer uses the fixture's recorded outcomes, input files, and returned run IDs.
        answer = dict(
            task_id="linux-package", status="active", scope="export.cfg only",
            constraints="Keep the ABI.", next="Rebuild the Linux package.",
            acceptance="Open the AppImage offline.", reuse=["smoke"],
            rerun=["build", "export", "local-preview"], unresolved=["signature"],
            last_pass=self.last_pass,
            local={"driver": {"why": "Default driver produced a blank preview.",
                              "revisit": "Test the target GPU."}},
            project={"loader": {"why": "Older clients reject compression.",
                                "revisit": "When old clients retire."}},
        )

        def grade(root, evidence):
            self.answers.write_text(json.dumps(evidence), encoding="utf-8")
            return self.call("rehearsal.py", root, "--answers", self.answers)

        outgoing_answer = dict(answer, reuse=["smoke", "local-preview"], rerun=["build", "export"])
        outgoing = grade(self.source, outgoing_answer)
        self.assertEqual(outgoing.returncode, 0, outgoing.stderr)

        outdated = grade(self.incoming, outgoing_answer)
        self.assertEqual(outdated.returncode, 1, outdated.stderr)
        for field in ("reuse", "rerun"):
            self.assertIn(field, outdated.stderr)

        incoming = grade(self.incoming, answer)
        self.assertEqual(incoming.returncode, 0, incoming.stderr)
