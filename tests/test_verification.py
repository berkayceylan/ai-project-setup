"""Exercise portable verification evidence, interrupted runs and safe input paths."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from cli_support import run_cli, symlink_or_skip


SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts" / "verification.py"


class VerificationTest(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name) / "project"
        self.root.mkdir()
        self.config = self.root / "build.toml"
        self.config.write_bytes(b"mode = 'fast'\n")
        self.records = self.root / "docs" / "ai" / "verification"

    def run_script(self, *args, root=None, success=True):
        result = run_cli([sys.executable, "-B", str(SCRIPT), str(root or self.root), *args],
                         cwd=self.root, capture_output=True, encoding="utf-8", timeout=10)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertEqual(result.returncode, 2, result.stdout)
            self.assertTrue(result.stderr.startswith("error: "), result.stderr)
        return result

    def start(self, check="build", path="build.toml", *args):
        return self.run_script("start", "--task", "task1", "--check", check,
                               "--input", path, *args).stdout.strip()

    def finish(self, run_id, result="passed"):
        return self.run_script("finish", run_id, "--result", result).stdout.strip()

    def report(self, *args, root=None):
        output = self.run_script("report", "--json", *args, root=root).stdout
        return {row["check"]: row for row in json.loads(output)}

    def test_finish_observations_can_invalidate_a_claimed_pass(self):
        for selected, code, expected in [(0, 0, "stale"), (3, 5, "stale"), (1, 0, "passed")]:
            run = self.start()
            output = self.run_script("finish", run, "--result", "passed", "--selected", str(selected),
                                     "--exit-code", str(code)).stdout
            self.assertIn(expected, output)
            self.assertEqual(self.report()["build"]["status"], expected)
        run = self.start()
        self.run_script("finish", run, "--result", "passed", "--selected", "-1", success=False)
        self.assertEqual(self.report()["build"]["status"], "running")

    def test_saved_edit_needs_changed_bytes_and_a_matching_contract(self):
        doc = self.root / "example.md"
        expected = hashlib.sha256(b"approved").hexdigest()
        doc.write_bytes(b"draft")
        for value, status in [(b"draft", "stale"), (b"wrong", "stale"), (b"approved", "passed")]:
            run = self.start("publish", "build.toml", "--output", "example.md", "--require-change",
                             "--expected-sha256", expected)
            doc.write_bytes(value)
            self.assertIn(status, self.finish(run))
            self.assertEqual(self.report()["publish"]["status"], status)

    def test_change_assertion_requires_a_declared_output(self):
        for extras in (["--require-change"], ["--expected-sha256", "0" * 64],
                       ["--output", "x", "--expected-sha256", "unknown"]):
            self.run_script("start", "--task", "demo", "--check", "edit", "--input", "build.toml",
                            *extras, success=False)
        self.assertFalse(self.records.exists())

    def test_interrupted_build_preserves_old_pass_and_reuses_unaffected_check(self):
        original = self.config.read_bytes()
        build = self.start("build", "build.toml", "--how", "touch check-must-not-run")
        self.assertIn("passed", self.finish(build))
        (self.root / "lint.toml").write_bytes(b"strict = true\n")
        lint = self.start("lint", "lint.toml")
        self.finish(lint)
        old_file = self.records / build / "start.json"
        old_evidence = old_file.read_bytes()
        self.config.write_bytes(b"mode = 'safe'\n")

        stale = self.report()["build"]
        self.assertEqual(stale["status"], "stale")
        self.assertIn("build.toml", stale["reason"])
        self.assertEqual(stale["last_pass"]["start"]["how"], "touch check-must-not-run")
        self.assertFalse((self.root / "check-must-not-run").exists())

        retry = self.start()
        self.assertEqual(self.report()["build"]["status"], "running")
        self.assertIn("interrupted", self.finish(retry, "interrupted"))
        report = self.report("--task", "task1")

        self.assertEqual(report["build"]["run_id"], retry)
        self.assertEqual(report["build"]["status"], "interrupted")
        self.assertTrue(report["build"]["needs_rerun"])
        self.assertIn("build.toml", report["build"]["reason"])
        old = report["build"]["last_pass"]["start"]
        self.assertEqual(old["run_id"], build)
        self.assertEqual(old["inputs"]["build.toml"]["sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(old_file.read_bytes(), old_evidence)
        self.assertEqual(report["lint"]["run_id"], lint)
        self.assertEqual(report["lint"]["status"], "passed")
        self.assertFalse(report["lint"]["needs_rerun"])
        self.assertEqual(self.report("--task", "another-task"), {})
        self.assertIn("build: interrupted (rerun)", self.run_script("report").stdout)

    def test_finish_order_cannot_replace_the_latest_start(self):
        earlier = self.start()
        later = self.start()
        self.finish(later, "interrupted")
        self.finish(earlier)
        row = self.report()["build"]
        self.assertEqual(row["run_id"], later)
        self.assertEqual(row["status"], "interrupted")
        self.assertEqual(row["last_pass"]["start"]["run_id"], earlier)

    def test_transfer_matches_file_bytes_and_requires_declared_environment(self):
        plain = self.start()
        labeled = self.start("test", "build.toml", "--environment", "python3.10")
        self.finish(plain)
        self.finish(labeled)
        new_root = self.root.with_name("relocated")
        shutil.copytree(self.root, new_root, copy_function=shutil.copyfile)

        rows = self.report(root=new_root)
        self.assertEqual(rows["build"]["status"], "passed")
        self.assertEqual(rows["test"]["status"], "stale")
        self.assertIn("current environment is unknown", rows["test"]["reason"].lower())
        rows = self.report("--environment", "python3.11", root=new_root)
        self.assertEqual(rows["test"]["status"], "stale")
        rows = self.report("--environment", "python3.10", root=new_root)
        self.assertEqual(rows["test"]["status"], "passed")
        self.assertEqual(rows["test"]["run_id"], labeled)

    def test_missing_and_changed_during_run_invalidate_claimed_pass(self):
        pending = self.start("missing", "future.txt")
        (self.root / "future.txt").write_bytes(b"created during the run\n")
        self.assertIn("stale", self.finish(pending))
        self.assertIn("missing", self.report()["missing"]["reason"])
        self.assertIsNone(self.report()["missing"]["last_pass"])

        changed = self.start()
        initial = self.config.stat().st_mtime_ns
        os.utime(self.config, ns=(initial, initial - 2_000_000_000))
        self.assertIn("stale", self.finish(changed))
        self.assertIn("build.toml", self.report()["build"]["reason"])

        new = self.start()
        self.finish(new)
        self.config.unlink()
        self.assertEqual(self.report()["build"]["status"], "stale")
        self.assertIn("missing", self.report()["build"]["reason"])
        self.assertEqual(self.report()["build"]["last_pass"]["start"]["run_id"], new)

    def test_refuses_paths_that_cannot_be_distinguished_portably(self):
        (self.root / "folder").mkdir()
        examples = [
            ("../outside.txt",), ("/build.toml",), ("C:/build.toml",), ("C:build.toml",),
            ("folder/../build.toml",), ("folder//build.toml",), ("./build.toml",),
            ("folder\\file",), ("folder/CON.txt",), ("CONIN$",), ("CONOUT$.ini",), ("folder/file. ",), ("folder",),
            ("build.toml", "build.toml"), ("build.toml", "BUILD.toml"),
            ("unknown/file", "UNKNOWN/other"),
            ("missing", "missing-other", "missing/child"),
            ("BUILD.toml",),
        ]
        for paths in examples:
            with self.subTest(paths=paths):
                inputs = [arg for path in paths for arg in ("--input", path)]
                self.run_script("start", "--task", "task1", "--check", "build", *inputs,
                                success=False)
        self.assertFalse(self.records.exists())

    def test_refuses_inputs_reached_through_links(self):
        outside = self.root.with_name("outside")
        outside.mkdir()
        other = outside / "private.txt"
        other.write_bytes(b"private external bytes\n")
        symlink_or_skip(self.root / "config-link", other)
        symlink_or_skip(self.root / "folder-link", outside, target_is_directory=True)
        for path in ("config-link", "folder-link/private.txt"):
            with self.subTest(path=path):
                self.run_script("start", "--task", "task1", "--check", "build",
                                "--input", path, success=False)
        self.assertFalse(self.records.exists())

        checked = self.start()
        self.finish(checked)
        self.config.unlink()
        symlink_or_skip(self.config, other)
        row = self.report()["build"]
        self.assertEqual(row["status"], "stale")
        self.assertIn("unreadable or unsafe", row["reason"])

    def test_case_mismatch_does_not_create_an_alternate_directory(self):
        (self.root / "Docs").mkdir()
        before = set(os.listdir(self.root))
        self.run_script("start", "--task", "task1", "--check", "build",
                        "--input", "build.toml", success=False)
        self.assertEqual(set(os.listdir(self.root)), before)
        self.assertEqual(list((self.root / "Docs").iterdir()), [])

    def test_simultaneous_starts_are_distinct_and_ordered(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            runs = list(pool.map(lambda _: self.start(), range(3)))
        self.assertEqual(len({run.split("-")[0] for run in runs}), 3)
        self.assertEqual(self.report()["build"]["run_id"], max(runs))

    def test_path_and_handle_timestamps_are_compared_with_the_same_api(self):
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import verification
        finally:
            sys.path.pop(0)
        real_stat = Path.lstat
        actual = self.config.stat()
        path_time = actual.st_ctime_ns + 1000000000

        def path_stat(path):
            result = real_stat(path)
            if path == self.config:
                from types import SimpleNamespace
                return SimpleNamespace(st_dev=result.st_dev, st_ino=result.st_ino,
                                       st_mode=result.st_mode, st_size=result.st_size,
                                       st_mtime_ns=result.st_mtime_ns, st_ctime_ns=path_time,
                                       st_file_attributes=getattr(result, "st_file_attributes", 0))
            return result

        with patch.object(os, "supports_dir_fd", set()), patch.object(Path, "lstat", path_stat):
            evidence = verification.read_input(self.root, self.config.name)
        self.assertEqual(evidence["sha256"], hashlib.sha256(self.config.read_bytes()).hexdigest())

    def test_refuses_linked_storage(self):
        outside = self.root.with_name("outside")
        outside.mkdir()
        symlink_or_skip(self.root / "docs", outside, target_is_directory=True)
        self.run_script("start", "--task", "task1", "--check", "build",
                        "--input", "build.toml", success=False)
        self.run_script("report", success=False)
        self.assertEqual(list(outside.iterdir()), [])

    def test_competing_finish_writers_leave_one_immutable_record(self):
        run_id = self.start()
        args = [sys.executable, "-B", str(SCRIPT), str(self.root),
                "finish", run_id, "--result", "passed"]

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(
                lambda _: run_cli(args, capture_output=True, encoding="utf-8", timeout=10),
                range(2),
            ))
        self.assertEqual(sorted(result.returncode for result in outcomes), [0, 2])
        result = self.records / run_id / "finish" / "record.json"
        recorded = result.read_bytes()
        self.run_script("finish", run_id, "--result", "failed", success=False)
        self.assertEqual(result.read_bytes(), recorded)
        self.assertEqual(self.report()["build"]["status"], "passed")
        self.assertEqual(len(list((self.records / run_id).iterdir())), 2)

    def test_malformed_evidence_is_never_reused(self):
        run_id = self.start()
        self.finish(run_id)
        finish_record = self.records / run_id / "finish" / "record.json"
        data = json.loads(finish_record.read_text(encoding="utf-8"))
        data["inputs"]["build.toml"]["sha256"] = "0" * 64
        finish_record.write_text(json.dumps(data), encoding="utf-8")
        error = self.run_script("report", success=False)
        self.assertIn("Invalid verification finish record", error.stderr)

    def test_invalid_inputs_on_another_task_do_not_block_focused_report(self):
        run = self.start()
        path = self.records / run / "start.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["inputs"] = {}
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.report("--task", "other"), {})
        self.run_script("report", "--task", "task1", success=False)
        self.run_script("report", success=False)

    def test_empty_report_is_read_only(self):
        self.assertEqual(self.report(), {})
        self.assertIn("No verification runs", self.run_script("report").stdout)
        self.assertFalse(self.records.exists())


if __name__ == "__main__":
    unittest.main()
