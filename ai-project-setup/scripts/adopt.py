#!/usr/bin/env python3
"""Assess an existing workspace offline without writing files or invoking project tools."""

import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from conflicts import check_policy
from discovery import discover
from portable import configure_output
from profiles import NON_CODE, workflow
from record_map import mapped


def rule_review(inventory):
    candidates = []
    for item in inventory["records"]:
        if item["role"] != "instructions":
            continue
        path = Path(item["path"])
        vendor = path.stem.lower() in {"claude", "claude.local", "gemini", "codex", "opencode"}
        candidates.append({"path": item["path"], "scope": None if vendor else path.parent.as_posix(),
                           "vendor": vendor,
                           "partial": item.get("partial", False)})
    return {"candidates": candidates, "authority": "unverified",
            "compare": ["approval", "external", "language", "routing", "writes"],
            "next": "Inspect applicable rules and inventory warnings. Confirm scope and authority with the owner."}


def assess(root, source=None, focus=None):
    if focus is not None and source is None:
        raise ValueError("--focus requires --map")
    inventory = discover(root)
    context = mapped(root, source, focus) if source is not None else {"records": {}}
    roles = {}
    for role in ("instructions", "project", "tasks", "handoff", "decisions", "verification", "tools"):
        if role in context["records"]:
            status = "mapped"
            if role == "verification" and "*" in context["records"][role] and focus is None:
                status = "needs-focus"
        elif any(item["role"] == role for item in inventory["records"]):
            status = "candidate"
        else:
            status = "unconfirmed"
        roles[role] = status
    return {"mode": "assess", "read_only": True, "inventory": inventory, "roles": roles,
            "context": context, "changes": [], "rule_review": rule_review(inventory),
            "next": "Review scoped rules and unresolved roles before proposing any changes."}


# A module lists alternative source roles in order of preference.
MODULES = {
    "handoff": (("handoff", "tasks"), "Summarize status, next step and approval gates in chat."),
    "decisions": (("decisions",), "Locate the active decision, its reason and review trigger."),
    "verification": (("verification",), "Review evidence, date and open checks before claiming a pass."),
    "delegation": (("instructions",), "Draft a scope and routing brief. Do not dispatch workers."),
    "tools": (("tools",), "List recorded capabilities and flag claims needing fresh evidence."),
}


def plan(report, modules):
    plan = []
    context = report["context"]
    task = context.get("task", {})
    for name in dict.fromkeys(modules):
        roles, action = MODULES[name]
        role = next((r for r in roles if report["roles"][r] == "mapped"), None)
        step = {"module": name, "action": action}
        if role:
            path = context["records"][role]
            if role == "verification":
                path = task.get("verification", path)
            step.update(state="reuse-source", source=path)
            if role == "verification":
                step["evidence"] = "unverified"
            if task and name in ("handoff", "verification"):
                step.update(task=task["id"], status=task["status"])
        elif any(report["roles"][r] == "needs-focus" for r in roles):
            step.update(state="needs-focus", action="Select a task before reviewing its evidence.")
        else:
            candidates = [row["path"] for row in report["inventory"]["records"] if row["role"] in roles]
            if candidates:
                step.update(state="confirm", candidates=candidates, action="Confirm the source and map it privately.")
            else:
                step.update(state="gap", action="Keep this in chat or propose an owner-approved record.")
        plan.append(step)
    report.update(mode="existing", plan=plan,
                  next="Verify scoped permissions and resolve gaps before adopting the selected steps.")


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--mode", choices=("assess", "existing"), default="assess")
    parser.add_argument("--map", type=Path, help="explicit private record aliases")
    parser.add_argument("--focus", help="select one mapped CSV task")
    parser.add_argument("--enable", action="append", choices=MODULES, help="opt into a module in existing mode")
    parser.add_argument("--policy", type=Path, help="external current rules and proposed changes")
    parser.add_argument("--profile", choices=NON_CODE, action="append", help="add non-code review criteria")
    args = parser.parse_args()
    if args.mode == "existing" and not args.enable:
        parser.error("choose at least one capability with --enable")
    if args.enable and args.mode != "existing":
        parser.error("--enable requires --mode existing")
    try:
        report = assess(args.root, args.map, args.focus)
        report["mode"] = args.mode
        if args.profile:
            report["profiles"] = [workflow(name) for name in dict.fromkeys(args.profile)]
        report["policy"] = check_policy(args.root, args.policy)
        state = report["policy"]["state"]
        if state in ("blocked", "review"):
            report["next"] = "Stop and resolve conflicting or unknown constraints with the owner."
        elif args.mode == "existing":
            plan(report, args.enable)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    return {"blocked": 2, "review": 1}.get(state, 0)


if __name__ == "__main__":
    sys.exit(main())
