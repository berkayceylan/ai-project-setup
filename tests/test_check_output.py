"""An existing log can be shortened without executing it or masking failure."""

from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli

SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup/scripts/check_output.py"


class CheckOutputTest(unittest.TestCase):
    def compact(self, data, status, *args):
        with tempfile.TemporaryDirectory() as td:
            result = run_cli([sys.executable, "-B", str(SCRIPT), "--command", "echo x > invented",
                              "--exit-code", str(status), *args], cwd=td,
                             input=data, capture_output=True, encoding="utf-8")
            self.assertEqual(list(Path(td).iterdir()), [])
            return result

    def test_real_quiet_run_and_noisy_failure_preserve_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "test_display.py"
            path.write_text("import unittest\nclass Display(unittest.TestCase):\n"
                            "    def test_refund(self):\n"
                            "        self.assertEqual('CAD -1.20', '-CAD 1.20')\n",
                            encoding="utf-8")
            for mode in ("-q", "-v"):
                check = run_cli([sys.executable, "-B", "-m", "unittest", mode], cwd=td,
                                capture_output=True, encoding="utf-8", timeout=15)
                self.assertEqual(check.returncode, 1)
                log = check.stdout + check.stderr
                self.assertIn("Ran 1 test", log)
                self.assertIn("AssertionError", log)
                if mode == "-v":
                    brief = self.compact("setup\n" * 1000 + log, check.returncode, "--selected", "1")
                    self.assertEqual(brief.returncode, 1)
                    self.assertIn("CAD -1.20", brief.stdout)
                    self.assertIn("selected 1", brief.stdout)

    def test_long_prefixed_error_keeps_diagnostic(self):
        data = "x" * 120 + " ERROR: key acceptance check failed\n" + "z" * 400
        result = self.compact(data, 1, "--limit", "96")
        self.assertIn("ERROR: key acceptance check", result.stdout)
        self.assertEqual(result.returncode, 1)

    def test_keep_diagnostic_and_detail_across_chunk_boundary(self):
        for token in ("ERROR", "AssertionError", "FAILED"):
            for offset in (1, len(token), len(token) + 1):
                with self.subTest(token=token, offset=offset):
                    data = "x" * (4095 - offset) + " " + token + ": key missing\n" + "z" * 8000
                    result = self.compact(data, 7, "--limit", "120")
                    self.assertIn(token + ": key missing", result.stdout)
                    self.assertEqual(result.returncode, 7)
                    self.assertIn(f"Excerpt of {len(data)}", result.stdout)

    def test_token_edges_do_not_create_false_diagnostics(self):
        for prefix in ("x" * 4096 + "ERROR", "x" * 4090 + " ERRORLESS"):
            result = self.compact(prefix + "\nFAIL: actual problem\n" + "z" * 6000, 1)
            self.assertIn("FAIL: actual problem", result.stdout)

    def test_failure_retains_first_assertion_tail_and_status(self):
        data = "verbose\nAssertionError expected Monday\n" + "x" * 100000 + "\n3 failed\n"
        r = self.compact(data, 7, "--limit", "160", "--selected", "11")
        self.assertEqual(r.returncode, 7)
        self.assertIn("selected 11", r.stdout)
        self.assertIn("expected Monday", r.stdout)
        self.assertIn("3 failed", r.stdout)
        self.assertLess(len(r.stdout), 350)

    def test_empty_selection_stays_unverified_without_changing_shell_status(self):
        r = self.compact("OK", 0, "--selected", "0")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Unverified", r.stdout)

    def test_unknown_count_and_invalid_status(self):
        r = self.compact("one two", 0)
        self.assertIn("selected unknown", r.stdout)
        self.assertIn("one two", r.stdout)
        for status, args in [(256, []), (0, ["--selected", "-1"]), (1, ["--limit", "10"])]:
            self.assertEqual(self.compact("", status, *args).returncode, 2)
