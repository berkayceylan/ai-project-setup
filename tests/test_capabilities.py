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

    def make_plan(self, settings, *features):
        prefs = self.root / "choices.json"
        prefs.write_text(json.dumps(settings), encoding="utf-8")
        args = [arg for feature in features for arg in ("--verified", feature)]
        result = self.invoke("--plan", "--settings", str(prefs), *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(prefs.read_text(encoding="utf-8")), settings)
        return json.loads(result.stdout)["plan"]

    def test_plans_preserve_strict_choices(self):
        controls = ("workers", "model-selection", "project-write", "parallel", "external", "search")
        policy = {"worktrees": "required", "parallel": 2, "tools": "offline", "external": "local-secret"}
        plan = self.make_plan(policy, *controls)
        self.assertEqual(plan["parallel_reads"], 2)
        self.assertEqual(plan["writes"], "blocked-parallel")
        self.assertFalse(plan["external_candidate"])
        self.assertEqual(plan["research"], "local-only")
        self.assertNotIn("local-secret", str(plan))
        self.assertEqual(self.make_plan(policy, *controls, "worktrees")["writes"], "isolated")
        self.assertEqual(self.make_plan({"worktrees": "off"}, *controls)["writes"], "disjoint")
        self.assertEqual(self.make_plan({"parallel": 1}, *controls)["writes"], "serial")
        self.assertEqual(self.make_plan({}, *controls)["writes"], "serial")

    def test_disabled_and_unavailable_features(self):
        plan = self.make_plan({"agents": "off", "browser": "none"}, "workers", "model-selection",
                              "parallel", "browser", "external", "worktrees")
        self.assertEqual(plan["workers"], "lead-only")
        self.assertEqual(plan["parallel_reads"], "off")
        self.assertEqual(plan["writes"], "preview")
        self.assertEqual(plan["browser"], "skip")
        self.assertEqual(self.make_plan({}, "workers")["workers"], "lead-only")

    def test_router_honors_real_inventory_format(self):
        task = self.root / "task.json"
        inventory = self.root / "inventory.json"
        request = {"models": [{"id": "remote", "tier": 3, "available": True, "external": True},
                              {"id": "worker", "tier": 2, "available": True}],
                   "mode": "quality", "allow_external": ["remote"]}

        def route(**fields):
            task.write_text(json.dumps(request | fields), encoding="utf-8")
            return run_cli([sys.executable, "-B", str(SCRIPT.with_name("route.py")), str(task),
                            "--capabilities", str(inventory)], capture_output=True, text=True, timeout=10)

        inventory.write_text("{}", encoding="utf-8")
        self.assertEqual(route().returncode, 2)
        inventory.write_text(self.invoke("--detected", "workers").stdout, encoding="utf-8")
        self.assertEqual(json.loads(route().stdout)["action"], "local")
        self.assertEqual(json.loads(route(pin="worker").stdout)["action"], "blocked")
        controls = ("--verified", "workers", "--verified", "model-selection")
        inventory.write_text(self.invoke(*controls).stdout, encoding="utf-8")
        result = json.loads(route().stdout)
        self.assertEqual(result["model"], "worker")
        self.assertIsNone(result["effort"])
        self.assertEqual(json.loads(route(pin="remote").stdout)["action"], "blocked")
        inventory.write_text(self.invoke(*controls, "--verified", "external", "--verified", "effort").stdout,
                             encoding="utf-8")
        self.assertEqual(json.loads(route().stdout)["model"], "remote")
        self.assertEqual(json.loads(route(offline=True).stdout)["model"], "worker")
        self.assertEqual(json.loads(route(budget=0).stdout)["action"], "blocked")

    def test_inventory_cannot_bypass_an_offline_or_lead_only_plan(self):
        prefs = self.root / "choices.json"
        task = self.root / "task.json"
        inventory = self.root / "inventory.json"
        task.write_text(json.dumps({"models": [{"id": "remote", "tier": 2, "available": True,
                                                "external": True}], "pin": "remote",
                                    "allow_external": ["remote"]}), encoding="utf-8")
        for policy, expected in (({"external": "remote", "tools": "offline"}, "blocked"),
                                 ({"agents": "off"}, "blocked"),
                                 ({"external": "remote"}, "delegate")):
            with self.subTest(policy=policy):
                prefs.write_text(json.dumps(policy), encoding="utf-8")
                result = self.invoke("--plan", "--settings", str(prefs), "--verified", "workers",
                                     "--verified", "model-selection", "--verified", "external")
                self.assertEqual(result.returncode, 0, result.stderr)
                inventory.write_text(result.stdout, encoding="utf-8")
                route = run_cli([sys.executable, "-B", str(SCRIPT.with_name("route.py")), str(task),
                                 "--capabilities", str(inventory)], text=True, capture_output=True)
                self.assertEqual(route.returncode, 0, route.stderr)
                self.assertEqual(json.loads(route.stdout)["action"], expected)
