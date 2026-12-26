#!/usr/bin/env python3
"""Recommend one worker from host-supplied evidence. No network, billing or dispatch."""

import argparse
import json
from pathlib import Path
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from capabilities import read_session
from settings import read_settings, selected_path, unique


def count(value):
    return type(value) is int and value >= 0


def names(items):
    return isinstance(items, list) and all(isinstance(s, str) and s.strip() for s in items)


def validate(request):
    if not isinstance(request, dict):
        raise ValueError("expected a task object")
    allowed = {"models", "mode", "risk", "agents", "lead", "pin", "trivial", "required",
               "allow_external", "excluded", "order", "budget", "failures", "max_retries",
               "author_family", "offline", "review_required", "shared_writes", "worker_required",
               "parallel", "active_workers", "pending_decision"}
    if request.keys() - allowed or not isinstance(request.get("models"), list):
        raise ValueError("provide a models list and supported task fields only")
    for key in ("order", "required", "excluded", "allow_external"):
        if not names(request.get(key, [])):
            raise ValueError(f"{key} must be a list of names")
    for key in ("lead", "pin", "author_family"):
        if key in request and not names([request[key]]):
            raise ValueError(f"invalid {key}")
    for key in ("budget", "failures", "max_retries"):
        if not count(request.get(key, 0)):
            raise ValueError(f"{key} must be a nonnegative integer")
    parallel = request.get("parallel", "auto")
    if parallel not in ("auto", "off") and not (count(parallel) and parallel > 0):
        raise ValueError("parallel must be auto, off or a positive integer")
    if not count(request.get("active_workers", 0)):
        raise ValueError("active_workers must be a nonnegative integer")
    if "pending_decision" in request:
        decision = request["pending_decision"]
        if (not isinstance(decision, dict) or decision.keys() - {"question", "options"}
                or not names([decision.get("question")]) or not names(decision.get("options", []))):
            raise ValueError("provide a pending question and any known options")
    for key in ("trivial", "offline", "review_required", "shared_writes", "worker_required"):
        if type(request.get(key, False)) is not bool:
            raise ValueError(f"{key} must be a boolean")
    seen = set()
    for model in request["models"]:
        if not isinstance(model, dict) or not names([model.get("id")]) or model["id"] in seen:
            raise ValueError("each model needs a unique nonempty id")
        seen.add(model["id"])
        if model.keys() - {"id", "tier", "available", "capabilities", "cost", "family",
                           "external", "remaining"}:
            raise ValueError("unknown model field")
        if not count(model.get("tier")) or model["tier"] not in (1, 2, 3):
            raise ValueError("model tier must be 1, 2 or 3")
        if type(model.get("available")) is not bool or type(model.get("external", False)) is not bool:
            raise ValueError("invalid availability or external flag")
        if not names(model.get("capabilities", [])) or not names([model.get("family", model["id"])]):
            raise ValueError("invalid capabilities or family")
        if not all(count(model.get(key, 0)) for key in ("cost", "remaining")):
            raise ValueError("cost and remaining must be nonnegative integers when known")


def choose(request, session=None):
    validate(request)
    mode = request.get("mode", "balanced")
    risk = request.get("risk", "medium")
    agents = request.get("agents", "adaptive")
    failed = request.get("failures", 0)
    order = request.get("order", [])
    pin = request.get("pin")
    mandatory = request.get("review_required", False)
    required = bool(pin or mandatory or request.get("worker_required"))
    if mode not in ("economy", "balanced", "quality", "custom") or risk not in ("low", "medium", "high"):
        raise ValueError("invalid mode or risk")
    if agents not in ("adaptive", "same", "off"):
        raise ValueError("invalid agents policy")
    if agents != "off" and mode == "custom" and (not order or len(order) != len(set(order))):
        raise ValueError("custom mode requires distinct model ids in order")

    def result(action, reason, model=None):
        return {"action": action, "reason": reason, "model": model and model["id"],
                "estimated_cents": model and model.get("cost"),
                "review": "independent" if mandatory or risk == "high" or failed else "checks"}

    if "pending_decision" in request:
        return {**result("blocked", "Ask the owner before dependent work or dispatch"),
                "pending_decision": request["pending_decision"]}
    if failed > request.get("max_retries", 1):
        return result("blocked", "Retry limit reached")
    if agents == "off" and required:
        return result("blocked", "Required worker conflicts with disabled delegation")
    if request.get("shared_writes"):
        return result("blocked" if required else "local",
                      "Serialize shared writes and assign any independent review separately as read-only")
    if agents == "off" or (request.get("trivial") and not required and risk != "high" and not failed):
        return result("local", "No delegation requested or needed")
    parallel = request.get("parallel", "auto")
    if parallel != "auto":
        limit = 1 if parallel == "off" else parallel
        if "active_workers" not in request:
            return result("blocked", "Confirm active worker count before dispatch")
        if request["active_workers"] >= limit:
            return result("blocked", "Worker limit reached, wait for a confirmed terminal state")
    if agents == "same" and not request.get("lead"):
        return result("blocked", "Missing lead model id")

    if session is not None:
        for control in ("workers", "model-selection"):
            if session[control] != "verified":
                return result("blocked" if required else "local", f"Unavailable in this session or plan: {control}")

    floor = min(3, (2 if risk == "high" else 1) + failed)
    eligible, rejected = [], {}
    for model in request["models"]:
        name = model["id"]
        if pin and pin != name:
            continue
        if not model["available"] or name in request.get("excluded", []) or model.get("remaining") == 0:
            rejected[name] = "unavailable or quota exhausted"
        elif agents == "same" and name != request["lead"]:
            rejected[name] = "same-model policy"
        elif model.get("external") and (agents != "adaptive" or request.get("offline") or
                                        (session is not None and session["external"] != "verified") or
                                        name not in request.get("allow_external", [])):
            rejected[name] = "external route unavailable"
        elif model["tier"] < floor or not set(request.get("required", [])) <= set(model.get("capabilities", [])):
            rejected[name] = "missing required capability or tier"
        elif "budget" in request and ("cost" not in model or model["cost"] > request["budget"]):
            rejected[name] = "unknown cost or over budget"
        elif mode == "custom" and name not in order:
            rejected[name] = "outside custom order"
        else:
            eligible.append(model)
    if not eligible:
        return {**result("blocked", "No eligible worker"), "excluded": rejected}

    def rank(model):
        tier = model["tier"]
        cost = model.get("cost", float("inf"))
        family = request.get("author_family")
        diversity = int(bool(family) and model.get("family", family) == family)
        if mode == "custom":
            return (order.index(model["id"]),)
        if mode == "quality":
            return (-tier, diversity, cost)
        if mode == "economy":
            return (cost, tier, diversity)
        target = min(3, {"low": 1, "medium": 2, "high": 3}[risk] + failed)
        return (max(0, target - tier), diversity, cost, tier)

    selected = min(eligible, key=rank)
    effort = "high" if failed or risk == "high" else ("low" if risk == "low" else "medium")
    if session is not None and session["effort"] != "verified":
        effort = None
    return {**result("delegate", mode, selected), "effort": effort, "excluded": rejected}


def review_status(event, task=None, revision=None):
    """Classify a host observation separately from a routing recommendation."""
    if not isinstance(event, dict) or event.keys() - {
            "state", "author", "worker", "result", "reconciled", "task", "revision"}:
        raise ValueError("expected a review observation")
    bound = task is not None or revision is not None
    if bound and not names([task, revision]):
        raise ValueError("supply both current task and revision")
    if not bound and ("task" in event or "revision" in event):
        raise ValueError("compare the review with --task and --revision")
    state = event.get("state")
    if state not in ("selected", "launched", "aborted", "returned"):
        raise ValueError("unknown review state")
    if type(event.get("reconciled", False)) is not bool:
        raise ValueError("reconciled must be a boolean")
    author, worker, result = (event.get(k) for k in ("author", "worker", "result"))
    independent = (state == "returned" and names([author, worker, result])
                   and author.strip().casefold() != worker.strip().casefold())
    status = {"state": state, "independent_result": independent,
              "complete": independent and event.get("reconciled", False)}
    if bound:
        status["current"] = event.get("task") == task and event.get("revision") == revision
        status["complete"] = status["complete"] and status["current"]
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("request", type=Path)
    parser.add_argument("--check-review", action="store_true", help="classify a host review observation")
    parser.add_argument("--task", help="current review assignment")
    parser.add_argument("--revision", help="current review input revision")
    parser.add_argument("--settings", type=Path, help="local preferences")
    parser.add_argument("--capabilities", type=Path, help="current session inventory from capabilities.py")
    args = parser.parse_args()
    try:
        request = json.loads(args.request.read_text(encoding="utf-8"), object_pairs_hook=unique)
        if args.check_review:
            if args.settings or args.capabilities:
                parser.error("--check-review uses only the observation")
            status = review_status(request, args.task, args.revision)
            print(json.dumps(status))
            return 0 if status["complete"] else 1
        if args.task is not None or args.revision is not None:
            parser.error("--task and --revision require --check-review")
        path = selected_path(args.settings)
        if path and isinstance(request, dict):
            prefs = read_settings(path)
            for key in ("mode", "agents", "max_retries", "order"):
                if key in prefs:
                    request.setdefault(key, prefs[key])
            saved = prefs.get("parallel", "auto")
            if saved != "auto":
                validate(request)
                requested = request.get("parallel", "auto")
                if "off" in (saved, requested):
                    request["parallel"] = "off"
                else:
                    request["parallel"] = saved if requested == "auto" else min(saved, requested)
            if prefs.get("tools") == "offline":
                request["offline"] = True
        session = read_session(args.capabilities) if args.capabilities else None
        print(json.dumps(choose(request, session)))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
