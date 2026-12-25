import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup/scripts/parallel.py"


def task(name, *writes, after=()):
    return dict(id=name, writes=writes, after=after, check="Run tests")


class PlanTests(unittest.TestCase):
    def schedule(self, tasks, limit=3, valid=True):
        with tempfile.TemporaryDirectory() as root:
            plan = Path(root) / "plan.json"
            plan.write_text(json.dumps(tasks), encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), str(plan), "--limit", str(limit)],
                                    text=True, capture_output=True)
            if not valid:
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                return
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)["batches"]

    def test_dependency_barriers_and_path_boundaries(self):
        plan = [task("combine", "app", after=["ui", "data"]), task("ui", "src/UI"),
                task("overlap", "src/ui/button"), task("data", "src/ui-data")]
        self.assertEqual(self.schedule(plan), [["ui", "data"], ["combine", "overlap"]])

    def test_limits_and_readonly_tasks(self):
        tasks = [task("a"), task("b"), task("c")]
        self.assertEqual(self.schedule(tasks, 2), [["a", "b"], ["c"]])
        self.assertEqual(self.schedule(tasks, 1), [["a"], ["b"], ["c"]])

    def test_refuses_windows_aliases_even_on_other_platforms(self):
        for path in ("src/config.", "src/config ", "src./config", "src/.. /config", ".git./index",
                     "src/NUL.txt", "aux", "src/CoM1", "src/LPT².txt", "src/a|b", "src/a\x00b"):
            with self.subTest(path=path):
                self.schedule([task("one", "src/config"), task("two", path)], valid=False)
        self.assertEqual(self.schedule([task("one", "src/.config"), task("two", "src/auxiliary")]),
                         [["one", "two"]])

    def test_rejects_ambiguous_plans(self):
        for plan in ([task("a", after=["b"]), task("b", after=["a"])],
                     [task("a", after=["missing"])], [task("a"), task("a")],
                     [task("a", "../escape")], [task("a", "/absolute")],
                     [task("a", "src/*")], [task("a", ".git/index")]):
            with self.subTest(plan=plan):
                self.schedule(plan, valid=False)
