"""Reproduce a handoff without network access, service accounts or a prior chat."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli

SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import decisions
import task_records
import verification


def demo(root):
    """Create only in a new directory. All check outcomes are synthetic test data."""
    root.mkdir()
    records = root / "docs" / "ai"
    records.mkdir(parents=True)
    (root / "AGENTS.md").write_text(
        "# Demo project\nRead docs/ai/PROJECT.md and docs/ai/WORK.md. Prefer a named checkpoint "
        "under docs/ai/tasks/ when resuming a task. Review decisions/ and verification/ under "
        "docs/ai/ for applicable reasons and checks. Work offline.\n", encoding="utf-8")
    (records / "PROJECT.md").write_text("# Desktop viewer\n## Shared constraints\nKeep the ABI.\n",
                                         encoding="utf-8")
    (records / "WORK.md").write_text("Separate owners for linux-package and menu.\n", encoding="utf-8")
    (records / "TOOLS.md").write_text("Synthetic offline fixture.\n", encoding="utf-8")
    (root / "export.cfg").write_bytes(b"target=linux\n")
    (root / "README.md").write_bytes(b"Viewer\n")
    fields = dict(title="Linux packaging", status="active", scope="export.cfg only",
                  constraints="Keep the ABI.", decisions="See the loader and driver records.",
                  next="Rebuild the Linux package.", acceptance="Open the AppImage offline.",
                  references="export.cfg selects the target.")
    task_records.save(root, "linux-package", fields, "new")
    task_records.save(root, "menu", dict(fields, title="Menu update", next="Review the menu.",
                                        scope="menu.svg only"), "new")
    (records / "HANDOFF.md").write_text("The last session updated the menu. Review the menu.\n",
                                        encoding="utf-8")
    for key, scope, why, revisit in (
            ("driver", "local", "Default driver produced a blank preview.", "Test the target GPU."),
            ("loader", "project", "Older clients reject compression.", "When old clients retire.")):
        decisions.add_decision(root, key, dict(tasks=["linux-package"], scope=scope,
                               choice="Use the compatibility mode.", why=why, revisit=revisit,
                               reference="export.cfg selects the target."))

    def run(check, path, result, task="linux-package", environment=None):
        token = verification.start(root, task, check, [path], environment)
        if result:
            verification.finish(root, token, result)
        return token

    previous = {"build": run("build", "export.cfg", "passed", environment="linux"),
                "smoke": run("smoke", "README.md", "passed"),
                "export": run("export", "export.cfg", "passed")}
    (root / "export.cfg").write_bytes(b"target=linux\ncompat=1\n")
    run("build", "export.cfg", "interrupted", environment="linux")
    run("signature", "export.cfg", None)
    run("menu-check", "README.md", "failed", "menu")
    return previous


class RehearsalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.path = self.root.parent / "answers.json"
        previous = demo(self.root)
        self.answer = dict(task_id="linux-package", status="active", scope="export.cfg only",
                           constraints="Keep the ABI.", next="Rebuild the Linux package.",
                           acceptance="Open the AppImage offline.", reuse=["smoke"],
                           rerun=["export", "build"], unresolved=["signature"], last_pass=previous,
                           local={"driver": dict(why="Default driver produced a blank preview.",
                                                 revisit="Test the target GPU.")},
                           project={"loader": dict(why="Older clients reject compression.",
                                                   revisit="When old clients retire.")})

    def call(self, *args, focus="packaging"):
        return run_cli([sys.executable, "-B", "-S", str(SCRIPTS / "rehearsal.py"), self.root,
                        "--focus", focus, "--environment", "linux", *args], text=True, capture_output=True)

    def grade(self, answer):
        self.path.write_text(json.dumps(answer), encoding="utf-8")
        return self.call("--answers", self.path)

    def test_blind_prompt_and_grade_are_read_only(self):
        def files():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        before = files()
        prompt = self.call()
        self.assertEqual(prompt.returncode, 0, prompt.stderr)
        self.assertIn("packaging", prompt.stdout)
        for value in ("linux-package", "Rebuild", "driver", "smoke", "signature",
                      self.answer["last_pass"]["build"]):
            self.assertNotIn(value, prompt.stdout)
        result = self.grade(self.answer)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(files(), before)

    def test_misses_duplicates_and_unsupported_claims_do_not_pass(self):
        for changes in ({"reuse": ["smoke", "build"]}, {"reuse": ["smoke", "smoke"]},
                        {"last_pass": {}}, {"local": {}}, {"next": "Review the menu."},
                        {"unresolved": []}, {"extra": "guessed"}):
            result = self.grade(dict(self.answer, **changes))
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertFalse(result.stdout)
        del self.answer["reuse"]
        self.assertEqual(self.grade(self.answer).returncode, 1)

    def test_retiring_a_replacement_cannot_revive_an_old_local_override(self):
        values = dict(tasks=["linux-package"], scope="project", choice="Use native",
                      why="Fixed upstream", revisit="Next regression", reference="export.cfg")
        decisions.add_decision(self.root, "native", values, supersedes="driver")
        self.assertEqual(self.grade(self.answer).returncode, 1)
        self.answer["local"] = {}
        self.answer["project"]["native"] = dict(why="Fixed upstream", revisit="Next regression")
        self.assertEqual(self.grade(self.answer).returncode, 0)
        decisions.retire_decision(self.root, "native", "Configuration no longer needed")
        del self.answer["project"]["native"]
        self.assertEqual(self.grade(self.answer).returncode, 0)
        for role in ("implementer", "reviewer"):
            result = run_cli([sys.executable, "-B", SCRIPTS / "context.py", self.root,
                              "--focus", "linux-package", "--role", role], capture_output=True,
                             text=True, check=True)
            self.assertNotIn("Default driver produced", result.stdout)
            self.assertNotIn("Use native", result.stdout)

    def test_regrade_observes_drift_after_prompt(self):
        self.assertEqual(self.call().returncode, 0)
        (self.root / "README.md").write_bytes(b"Changed")
        result = self.grade(self.answer)
        self.assertEqual(result.returncode, 1)
        self.assertIn("reuse", result.stderr)
        self.assertIn("rerun", result.stderr)

    def test_bad_json_and_ambiguous_focus_stop_without_solutions(self):
        for value in ("[", '{"reuse":[],"reuse":[]}'):
            self.path.write_text(value, encoding="utf-8")
            self.assertEqual(self.call("--answers", self.path).returncode, 2)
        result = self.call(focus="e")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(result.stdout)
        self.assertIn("multiple tasks", result.stderr)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--demo":
        demo(Path(sys.argv[2]))
    else:
        unittest.main()
