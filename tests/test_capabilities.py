import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli

SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup/scripts/capabilities.py"


class CapabilityTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def invoke(self, *args, **kwargs):
        return run_cli([sys.executable, "-B", "-S", str(SCRIPT), str(self.root), *args],
                       capture_output=True, text=True, timeout=10, **kwargs)

    def test_missing_git_and_no_host_evidence(self):
        env = dict(os.environ, PATH=str(self.root), PRIVATE_PROVIDER_TOKEN="fixture-value")
        result = self.invoke(env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["local"], {"python": "verified", "git": "not-on-path",
                                           "repository_marker": False})
        self.assertEqual(set(report["session"].values()), {"unknown"})
        self.assertNotIn("fixture-value", result.stdout + result.stderr)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_git_marker_and_separate_host_capabilities(self):
        (self.root / ".git").write_text("gitdir: unavailable", encoding="utf-8")
        result = self.invoke("--verified", "workers", "--verified", "search",
                             "--blocked", "parallel", "--detected", "effort")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["local"]["repository_marker"])
        session = report["session"]
        self.assertEqual(session["workers"], "verified")
        self.assertEqual(session["parallel"], "blocked")
        self.assertEqual(session["effort"], "detected")
        for key in ("worktrees", "quota", "pricing", "external", "model-selection", "browser"):
            self.assertEqual(session[key], "unknown")
        self.assertEqual([p.name for p in self.root.iterdir()], [".git"])

    def test_reject_ambiguous_evidence(self):
        for args in (("--verified", "workers", "--blocked", "workers"),
                     ("--verified", "unknown-feature"), ("--verified", "mcp", "--verified", "mcp")):
            with self.subTest(args=args):
                self.assertEqual(self.invoke(*args).returncode, 2)
