"""Exercise the same package as requirements, host and reader role change."""

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from cli_support import run_cli
from test_rehearsal import SCRIPTS, decisions, task_records, verification
import requirements


def scenario(root, retarget=True):
    """Use only synthetic evidence. The two hosts share no local override file."""
    root.mkdir()
    with tempfile.TemporaryDirectory() as outgoing:
        host = Path(outgoing).resolve()
        records = host / "docs/ai"
        records.mkdir(parents=True)
        (host / "AGENTS.md").write_text(
            "# Viewer\nRead docs/ai/PROJECT.md and WORK.md. Prefer a named checkpoint under "
            "docs/ai/tasks/ and inspect matching requirements, decisions and verification evidence.\n",
            encoding="utf-8")
        (records / "PROJECT.md").write_text("# Viewer\n## Shared constraints\nNo uploads.\n",
                                             encoding="utf-8")
        (records / "TOOLS.md").write_text("Synthetic offline data.\n", encoding="utf-8")
        (records / "WORK.md").write_text("The package owner maintains the Linux viewer.\n",
                                          encoding="utf-8")
        (host / "export.cfg").write_bytes(b"portable=1\n")
        (host / "local.ini").write_bytes(b"preview=compat\n")
        task = "linux-package"
        fields = dict(title="Linux packaging", status="active", scope="dist/viewer.bin",
                      constraints="Keep the ABI.", decisions="See current loader policy.",
                      next="Test the existing package on the requested clean host.",
                      acceptance="Build and launch the same copy.", references="export.cfg sets the format.")
        task_records.save(host, task, fields, "new")
        values = dict(tasks=[task], scope="local", choice="Enable legacy mode.",
                      why="Preview fails with the original driver.", revisit="Check the target GPU.",
                      reference="See the driver release notes.")
        decisions.add_decision(host, "driver", values)
        decisions.add_decision(host, "temporary", dict(values, choice="Use old export tools."))
        decisions.retire_decision(host, "temporary", "The upstream exporter is fixed.")
        decisions.add_decision(host, "loader", dict(values, scope="project", choice="Use portable mode.",
                               why="Legacy loaders require it.", revisit="When legacy support ends."))

        def record(check, source, environment=None, **options):
            run = verification.start(host, task, check, [source], environment, **options)
            if check == "build":
                (host / "dist").mkdir()
                (host / "dist/viewer.bin").write_bytes(b"synthetic viewer")
            verification.finish(host, run, "passed")
            return run

        requirements.save(host, task, "build", "new", "Build the portable viewer.")
        last_pass = {"build": record("build", "export.cfg", "builder", outputs=["dist/viewer.bin"]),
                     "preview": record("preview", "local.ini"),
                     "smoke": record("smoke", "export.cfg")}
        requirements.save(host, task, "launch", "new", "Launch on a clean host.", "ubuntu")
        if retarget:
            last_pass["launch"] = record("launch", "dist/viewer.bin", "ubuntu", from_check="build")
            requirements.save(host, task, "launch", "1", "Launch on a clean host.", "fedora")
        task_records.save(host, "menu", dict(fields, title="Menu update", next="Review menu colors."), "new")
        (records / "HANDOFF.md").write_text("Review menu colors.\n", encoding="utf-8")
        shutil.copytree(host, root, dirs_exist_ok=True, ignore=shutil.ignore_patterns("local.ini"))
        return last_pass


class AdvancedRehearsalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "incoming"
        self.path = self.root.parent / "answer.json"

    def run_reader(self, role, *args):
        return run_cli([sys.executable, "-B", "-S", SCRIPTS / "rehearsal.py", self.root,
                        "--focus", "packaging", "--role", role, "--check-environment", "build=builder",
                        "--check-environment", "launch=fedora", *args],
                       text=True, capture_output=True)

    def grade(self, answer):
        self.path.write_text(json.dumps(answer), encoding="utf-8")
        return self.run_reader(answer["role"], "--answers", self.path)

    def test_role_specific_handoff_before_and_after_retargeting(self):
        for changed in (False, True):
            self.root = self.path.parent / str(changed)
            passes = scenario(self.root, changed)
            for role in ("implementer", "reviewer"):
                prompt = self.run_reader(role)
                self.assertEqual(prompt.returncode, 0, prompt.stderr)
                for secret in ("linux-package", "dist/viewer.bin", passes["build"], "No uploads."):
                    self.assertNotIn(secret, prompt.stdout)
                # Independent expected outcomes, assembled from the fixture, never from report().
                answer = dict(role=role, task_id="linux-package", status="active", scope="dist/viewer.bin",
                              constraints="Keep the ABI.", acceptance="Build and launch the same copy.",
                              shared="## Shared constraints\nNo uploads.", reuse=["build", "smoke"],
                              rerun=["preview"], unresolved=[], last_pass=passes,
                              local={"driver": dict(why="Preview fails with the original driver.",
                                                    revisit="Check the target GPU.")},
                              project={"loader": dict(why="Legacy loaders require it.",
                                                      revisit="When legacy support ends.")},
                              artifacts={"build": ["dist/viewer.bin"]}, last_targets={},
                              requirements={"build": dict(revision=1, target=None, text="Build the portable viewer."),
                                            "launch": dict(revision=2 if changed else 1,
                                                           target="fedora" if changed else "ubuntu",
                                                           text="Launch on a clean host.")})
                if role == "implementer":
                    answer["next"] = "Test the existing package on the requested clean host."
                if changed:
                    answer["last_targets"]["launch"] = "ubuntu"
                    answer["rerun"].append("launch")
                else:
                    answer["pending"] = ["launch"]
                result = self.grade(answer)
                self.assertEqual(result.returncode, 0, result.stderr)
                invalid = dict(answer, next="Review menu colors.")
                self.assertEqual(self.grade(invalid).returncode, 1)
                self.assertEqual(self.grade(dict(answer, artifacts={})).returncode, 1)
                if changed:
                    self.assertEqual(self.grade(dict(answer, last_targets={"launch": "fedora"})).returncode, 1)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--demo":
        scenario(Path(sys.argv[2]))
    else:
        unittest.main()
