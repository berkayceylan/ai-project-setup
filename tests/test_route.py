import json
from pathlib import Path
import sys
import tempfile
import unittest

from cli_support import run_cli

SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup/scripts/route.py"


def model(name, tier, **fields):
    return {"id": name, "tier": tier, "available": True, "capabilities": ["code"]} | fields


class RoutingTests(unittest.TestCase):
    def route(self, models, action, selected=None, review=None, **options):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "routing.json"
            path.write_text(json.dumps({"models": models} | options), encoding="utf-8")
            result = run_cli(
                [sys.executable, str(SCRIPT), str(path)], text=True, capture_output=True
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        decision = json.loads(result.stdout)
        self.assertEqual(decision["action"], action)
        self.assertEqual(decision["model"], selected)
        if review is not None:
            self.assertEqual(decision["review"], review)

    def test_mandatory_review_survives_cost_shortcuts_and_quota(self):
        workers = [model("small", 1)]
        self.route(workers, "delegate", "small", "independent", trivial=True, review_required=True)
        self.route(workers, "blocked", agents="off", review_required=True)
        self.route([model("small", 1, remaining=0)], "blocked", review_required=True)
        self.route(workers, "blocked", review_required=True, failures=2, max_retries=1)

    def test_shared_writes_require_serialization_or_a_new_brief(self):
        workers = [model("small", 1)]
        self.route(workers, "local", shared_writes=True)
        self.route(workers, "blocked", shared_writes=True, pin="small")
        self.route(workers, "blocked", shared_writes=True, review_required=True)

    def test_only_a_distinct_return_and_lead_check_complete_review(self):
        event = dict(state="returned", author="a", worker="b", result="Checked exact boundary.", reconciled=True)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "event.json"
            for change in ({"state": "selected"}, {"state": "launched"}, {"state": "aborted"},
                           {"worker": " A "}, {"result": " "}, {"reconciled": False}, {}):
                path.write_text(json.dumps(event | change), encoding="utf-8")
                result = run_cli([sys.executable, str(SCRIPT), str(path), "--check-review"],
                                 text=True, capture_output=True)
                self.assertEqual(result.returncode, int(bool(change)), result.stderr)
                status = json.loads(result.stdout)
                self.assertEqual(status["complete"], not change)
                self.assertEqual(status["independent_result"], not change or "reconciled" in change)

    def test_capped_workers_need_real_capacity_before_launch(self):
        workers = [model("small", 1)]
        for opts in (dict(parallel=2), dict(parallel=2, active_workers=2),
                     dict(parallel="off", active_workers=1), dict(parallel=1, active_workers=3)):
            self.route(workers, "blocked", review_required=True, **opts)
        self.route(workers, "delegate", "small", parallel=2, active_workers=1)
        self.route(workers, "delegate", "small", parallel="off", active_workers=0)
        self.route(workers, "local", parallel=2, trivial=True)

    def test_required_implementation_cannot_silently_run_locally(self):
        workers = [model("small", 1)]
        self.route(workers, "delegate", "small", worker_required=True, trivial=True)
        for opts in (dict(agents="off"), dict(shared_writes=True)):
            self.route(workers, "blocked", worker_required=True, **opts)

    def test_observed_assignment_and_current_inputs_must_match(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "event.json"
            event = dict(state="returned", author="a", worker="b", result="Checked.", reconciled=True)
            for extra, code in (({}, 1), (dict(task="deploy", revision="r2"), 1),
                                (dict(task="export", revision="r1"), 1), (dict(task="export", revision="r2"), 0)):
                data.write_text(json.dumps(event | extra), encoding="utf-8")
                cmd = [sys.executable, str(SCRIPT), str(data), "--check-review"]
                result = run_cli(cmd + ["--task", "export", "--revision", "r2"], text=True, capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(json.loads(result.stdout)["current"], code == 0)
            self.assertEqual(run_cli(cmd, capture_output=True).returncode, 2)

    def test_pending_decision_blocks_dependent_local_or_worker_changes(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / "request.json"
            decision = {"question": "Which format?", "options": ["HTML", "CSV"]}
            for trivial in (True, False):
                data.write_text(json.dumps(dict(models=[model("x", 1)], trivial=trivial,
                                                pending_decision=decision)), encoding="utf-8")
                result = run_cli([sys.executable, str(SCRIPT), str(data)], text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                output = json.loads(result.stdout)
                self.assertEqual(output["action"], "blocked")
                self.assertEqual(output["pending_decision"], decision)
                self.assertIsNone(output["model"])

    def test_invalid_capacity_and_decision_are_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "routing.json"
            for fields in (dict(active_workers=True), dict(active_workers=-1), dict(parallel=0),
                           dict(parallel=True), dict(pending_decision={"question": " "}),
                           dict(pending_decision={"question": "Choose", "options": "a"})):
                path.write_text(json.dumps(dict(models=[], **fields)), encoding="utf-8")
                result = run_cli([sys.executable, str(SCRIPT), str(path)], capture_output=True)
                self.assertEqual(result.returncode, 2, fields)

    def test_policy_modes_rank_suitable_models(self):
        models = [model("small", 1, cost=1), model("medium", 2, cost=4),
                  model("large", 3, cost=8)]
        for mode, expected in (("economy", "small"), ("balanced", "medium"),
                               ("quality", "large")):
            with self.subTest(mode=mode):
                self.route(models, "delegate", expected, mode=mode)
        self.route(models, "delegate", "large", mode="custom",
                   order=["missing", "large", "small"])

    def test_economy_uses_cost_instead_of_tier(self):
        models = [model("small", 1, cost=4), model("medium", 2, cost=2)]
        self.route(models, "delegate", "medium", mode="economy")

    def test_high_risk_enforces_a_floor_and_independent_review(self):
        models = [model("small", 1, cost=1), model("medium", 2, cost=4)]
        self.route(models, "delegate", "medium", "independent", mode="economy", risk="high")

    def test_failure_raises_the_floor_and_retry_limit_blocks(self):
        models = [model("small", 1, cost=1), model("medium", 2, cost=4)]
        self.route(models, "delegate", "medium", mode="economy", risk="low",
                   failures=1, max_retries=2)
        self.route(models, "blocked", failures=2, max_retries=1)

    def test_ineligible_models_never_outrank_eligible_model(self):
        required = ["code", "vision"]
        eligible = model("eligible", 2, cost=5, capabilities=required)
        filters = {
            "offline": {"available": False},
            "capability": {"capabilities": ["code"]},
            "external": {"external": True},
            "quota": {"remaining": 0},
            "excluded": {},
            "over_budget": {"cost": 6},
            "unknown_cost": {},
        }
        for name, fields in filters.items():
            with self.subTest(candidate=name):
                candidate = model(name, 3, cost=5, capabilities=required) | fields
                if name == "unknown_cost":
                    del candidate["cost"]
                self.route([candidate, eligible],
                           "delegate", "eligible", mode="quality",
                           required=required, excluded=["excluded"], budget=5)

    def test_authorized_external_model_can_be_selected(self):
        models = [model("external", 3, external=True), model("local", 2)]
        self.route(models, "delegate", "external", mode="quality", allow_external=["external"])

    def test_pin_must_be_eligible(self):
        models = [model("medium", 2), model("large", 3, available=False)]
        self.route(models, "delegate", "medium", pin="medium")
        self.route(models, "blocked", pin="large")
        self.route(models, "blocked", pin="missing")

    def test_conflicting_pin_is_reported_instead_of_local_substitution(self):
        models = [model("worker", 2)]
        self.route(models, "blocked", pin="worker", agents="off")
        self.route(models, "blocked", pin="worker", mode="custom", order=["other"])

    def test_no_external_dispatch_when_offline(self):
        self.route([model("remote", 3, external=True)], "blocked", offline=True,
                   allow_external=["remote"])

    def test_reviewer_preference_and_unknown_cost_under_cap(self):
        models = [model("first", 2, family="a"), model("second", 2, family="b")]
        self.route(models, "delegate", "second", author_family="a")
        self.route(models, "blocked", budget=10)

    def test_request_cannot_widen_a_saved_worker_limit(self):
        with tempfile.TemporaryDirectory() as root:
            settings, task = (Path(root) / name for name in ("config.json", "task.json"))
            for saved, requested in [(1, "auto"), (1, 3), (3, 1), ("off", 2), (3, "off")]:
                settings.write_text(json.dumps({"parallel": saved}), encoding="utf-8")
                task.write_text(json.dumps(dict(models=[model("x", 1)], review_required=True,
                                                parallel=requested, active_workers=1)), encoding="utf-8")
                result = run_cli([sys.executable, str(SCRIPT), str(task), "--settings", str(settings)],
                                 text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["action"], "blocked")

    def test_settings_control_order_and_retry_cap(self):
        with tempfile.TemporaryDirectory() as root:
            settings, task = (Path(root) / name for name in ("config.json", "task.json"))
            settings.write_text(
                json.dumps({"mode": "custom", "order": ["b", "a"], "max_retries": 0}),
                encoding="utf-8",
            )
            for failures, expected in ((0, "b"), (1, None)):
                task.write_text(
                    json.dumps({"models": [model("a", 3), model("b", 2)], "failures": failures}),
                    encoding="utf-8",
                )
                result = run_cli([sys.executable, str(SCRIPT), str(task), "--settings", str(settings)],
                                        capture_output=True, text=True, check=True)
                self.assertEqual(json.loads(result.stdout)["model"], expected)

    def test_same_agents_use_lead_model(self):
        models = [model("lead", 2), model("large", 3)]
        self.route(models, "delegate", "lead", agents="same", lead="lead", mode="quality")

    def test_disabled_agents_and_trivial_work_stay_local(self):
        models = [model("worker", 2)]
        self.route(models, "local", agents="off")
        self.route(models, "local", agents="off", mode="custom")
        self.route(models, "local", trivial=True)
