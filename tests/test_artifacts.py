"""Exercise build artifacts and the checks that consume them in disposable projects."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli


SCRIPTS = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts"


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name)
        self.source = self.root / "source.txt"
        self.source.write_bytes(b"")
        self.package = self.root / "package.bin"
        self.records = self.root / "docs" / "ai" / "verification"

    def cli(self, script, *args, success=True):
        result = run_cli([sys.executable, "-B", str(SCRIPTS / script), str(self.root), *args],
                         cwd=self.root, capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(result.returncode, 0 if success else 2, result.stderr or result.stdout)
        if not success:
            self.assertTrue(result.stderr.startswith("error: "), result.stderr)
        return result.stdout.strip()

    def start(self, check, path, *args, success=True):
        return self.cli("verification.py", "start", "--task", "linux", "--check", check,
                        "--input", path, *args, success=success)

    def finish(self, run_id):
        return self.cli("verification.py", "finish", run_id, "--result", "passed")

    def report(self, launch_target="distro-a"):
        output = self.cli("verification.py", "report", "--task", "linux", "--check-environment",
                          "build=builder", "--check-environment", f"launch={launch_target}", "--json")
        return {row["check"]: row for row in json.loads(output)}

    def set_launch_target(self, target, expected):
        return self.cli("requirements.py", "set", "--task", "linux", "--id", "launch",
                        "--expect", expected, "--text", "Launch", "--target", target)

    def start_build(self, *args):
        return self.start("build", self.source.name, "--output", self.package.name,
                          "--environment", "builder", *args)

    def build(self):
        run_id = self.start_build()
        self.package.write_bytes(b"built package\x00")
        self.finish(run_id)
        return run_id

    def launch(self):
        self.assertEqual(self.set_launch_target("distro-a", "new"), "1")
        run_id = self.start("launch", self.package.name, "--from-check", "build",
                            "--environment", "distro-a")
        self.finish(run_id)
        return run_id

    def test_target_revision_only_invalidates_the_consumer(self):
        build = self.build()
        launch = self.launch()
        smoke = self.start("smoke", self.source.name)
        self.finish(smoke)
        rows = self.report()
        for check, run_id in (("build", build), ("launch", launch), ("smoke", smoke)):
            self.assertEqual(rows[check]["status"], "passed", rows[check])
            self.assertEqual(rows[check]["last_pass"]["start"]["run_id"], run_id)

        self.assertEqual(self.set_launch_target("distro-b", "1"), "2")
        self.assertEqual(self.report()["launch"]["status"], "stale")
        changed_rows = self.report("distro-b")
        self.assertEqual(changed_rows["launch"]["status"], "stale")
        self.assertEqual(changed_rows["launch"]["last_pass"]["start"]["run_id"], launch)
        self.assertEqual(changed_rows["build"], rows["build"])
        self.assertEqual(changed_rows["smoke"], rows["smoke"])

    def test_changed_or_removed_output_invalidates_build_and_launch(self):
        build = self.build()
        launch = self.launch()
        self.package.write_bytes(b"modified package")
        for missing in (False, True):
            with self.subTest(missing=missing):
                if missing:
                    self.package.unlink()
                rows = self.report()
                for check, run_id in (("build", build), ("launch", launch)):
                    self.assertEqual(rows[check]["status"], "stale", rows[check])
                    self.assertEqual(rows[check]["last_pass"]["start"]["run_id"], run_id)

    def test_preexisting_output_cannot_be_credited_to_a_new_attempt(self):
        self.build()
        self.launch()
        self.source.write_bytes(b"new source")
        run = self.start_build()
        self.assertIn("stale", self.finish(run))
        self.assertEqual(self.report()["launch"]["status"], "stale")

    def test_every_consumed_output_must_remain_proven(self):
        manifest = self.root / "manifest.txt"
        first = self.start_build("--output", manifest.name)
        self.package.write_bytes(b"artifact")
        manifest.write_bytes(b"v1")
        self.finish(first)
        self.finish(self.start("launch", self.package.name, "--input", manifest.name,
                               "--from-check", "build"))
        self.assertEqual(self.report()["launch"]["status"], "passed")
        self.source.write_bytes(b"new")
        manifest.unlink()
        second = self.start("build", self.source.name, "--output", manifest.name)
        manifest.write_bytes(b"v1")
        self.finish(second)
        self.assertEqual(self.report()["build"]["status"], "passed")
        self.assertEqual(self.report()["launch"]["status"], "stale")

    def test_same_bytes_cannot_fill_a_missing_provenance_record(self):
        old = self.build()
        self.launch()
        self.package.unlink()
        self.build()
        self.assertEqual(self.report()["launch"]["status"], "passed")
        (self.records / old).rename(self.root / "missing-evidence")
        self.assertEqual(self.report()["launch"]["status"], "stale")

    def test_all_declared_outputs_must_exist_to_pass(self):
        run_id = self.start_build("--output", "manifest.txt")
        self.package.write_bytes(b"built package")
        self.assertIn("stale", self.finish(run_id))
        row = self.report()["build"]
        self.assertEqual(row["status"], "stale")
        self.assertIsNone(row["last_pass"])

        run_id = self.start_build("--output", "manifest.txt")
        self.package.write_bytes(b"rebuilt package")
        (self.root / "manifest.txt").write_bytes(b"")
        self.finish(run_id)
        self.assertEqual(self.report()["build"]["status"], "passed")

    def test_unproven_or_self_referencing_consumers_leave_no_run(self):
        self.package.write_bytes(b"unverified package")
        self.start("launch", self.package.name, "--from-check", "build", success=False)
        self.assertFalse(self.records.exists())

        self.build()
        duplicate = self.root / "copy.bin"
        duplicate.write_bytes(self.package.read_bytes())
        before = list(self.records.iterdir())
        self.start("launch", duplicate.name, "--from-check", "build", success=False)
        self.start("build", self.package.name, "--from-check", "build",
                   "--environment", "builder", success=False)
        self.assertCountEqual(self.records.iterdir(), before)

    def test_impact_follows_an_input_change_even_when_old_output_remains(self):
        self.build()
        self.launch()
        self.finish(self.start("docs", "notes.txt"))  # missing input cannot establish a pass
        self.set_launch_target("distro-b", "1")
        self.cli("requirements.py", "set", "--task", "linux", "--id", "new", "--expect", "new",
                 "--text", "Inspect package metadata")
        self.start("in-progress", self.source.name)
        args = ("report", "--task", "linux", "--environment", "distro-b",
                "--check-environment", "build=builder", "--impact", "--json")
        groups = json.loads(self.cli("verification.py", *args))
        self.assertEqual(groups["reuse"], ["linux/build"])
        self.assertEqual(groups["verify"], ["linux/new"])
        self.assertEqual(groups["confirm with owner"], ["linux/in-progress"])
        self.assertEqual(groups["rerun"], ["linux/docs", "linux/launch"])
        self.set_launch_target("distro-a", "2")
        self.finish(self.start("launch", self.package.name, "--from-check", "build",
                               "--environment", "distro-a"))
        self.source.write_bytes(b"changed")
        self.assertEqual(self.report()["launch"]["status"], "stale")
        self.cli("verification.py", *args, "--check-environment", "build=other", success=False)

    def test_output_must_not_overlap_an_input(self):
        self.start("build", self.source.name, "--output", self.source.name, success=False)
        self.assertFalse(self.records.exists())


if __name__ == "__main__":
    unittest.main()
