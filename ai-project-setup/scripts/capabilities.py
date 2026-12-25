#!/usr/bin/env python3
"""Inventory session capabilities without launching tools, reading credentials or writing files."""

import argparse
import json
from pathlib import Path
import shutil
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from settings import read_settings, resolve, selected_path, unique

FEATURES = (
    "workers", "model-selection", "effort", "parallel", "external", "quota", "pricing",
    "worktrees", "browser", "search", "mcp", "skills", "plugins", "project-write",
)
STATES = ("detected", "verified", "blocked")


def inventory(root, observations):
    # A CLI on PATH says nothing about a particular session's tool permissions.
    features = dict.fromkeys(FEATURES, "unknown")
    if set(observations) - features.keys() or any(v not in STATES for v in observations.values()):
        raise ValueError("invalid capability observation")
    features.update(observations)
    return {
        "local": {
            "python": "verified",
            "git": "detected" if shutil.which("git") else "not-on-path",
            "repository_marker": (root / ".git").exists(),
        },
        "session": features,
    }


def read_session(path):
    report = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    session = report.get("session") if isinstance(report, dict) else None
    if (not isinstance(session, dict) or set(session) != set(FEATURES)
            or any(v not in (*STATES, "unknown") for v in session.values())):
        raise ValueError("expected a complete session from capabilities.py")
    # A saved plan may narrow observed controls. It can never grant new ones.
    if "plan" in report:
        limits = report["plan"]
        if (not isinstance(limits, dict) or limits.get("workers") not in ("lead-only", "route")
                or type(limits.get("external_candidate")) is not bool):
            raise ValueError("invalid session plan")
        if limits["workers"] == "lead-only":
            session["workers"] = "blocked"
        if not limits["external_candidate"]:
            session["external"] = "blocked"
    return session


def plan(session, policy):
    """Intersect observed controls with the requested policy for this session only."""
    def available(name):
        return session[name] == "verified"

    workers = (policy["agents"] != "off" and available("workers")
               and available("model-selection"))
    parallel = workers and available("parallel") and policy["parallel"] not in ("off", 1)
    writable = available("project-write")
    isolation = policy["worktrees"]
    online = policy["tools"] != "offline"
    if not writable:
        writes = "preview"
    elif parallel and isolation != "off" and available("worktrees"):
        writes = "isolated"
    elif parallel and isolation == "required":
        writes = "blocked-parallel"
    elif parallel and isolation == "off":
        writes = "disjoint"
    else:
        writes = "serial"
    return {
        "workers": "route" if workers else "lead-only",
        "effort": "select" if workers and available("effort") else "host-default",
        "parallel_reads": policy["parallel"] if parallel else "off",
        "writes": writes,
        "external_candidate": bool(workers and online and policy["external"] != "none"
                                   and available("external")),
        "research": "online" if online and available("search") else "local-only",
        "browser": ("skip" if policy["browser"] == "none" else
                    "check-target" if available("browser") else "unverified"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--plan", action="store_true", help="suggest a session plan within local preferences")
    parser.add_argument("--settings", type=Path, help="resolved choices for --plan")
    for state in STATES:
        parser.add_argument("--" + state, action="append", choices=FEATURES, default=[],
                            help=f"mark one session feature {state} (repeatable)")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error("provide a project directory")
    observations = {}
    for state in STATES:
        for feature in getattr(args, state):
            if feature in observations:
                parser.error(f"duplicate observation for {feature}")
            observations[feature] = state
    if args.settings and not args.plan:
        parser.error("--settings requires --plan")
    report = inventory(args.root, observations)
    if args.plan:
        try:
            policy = resolve(read_settings(selected_path(args.settings)), {})
            report["plan"] = plan(report["session"], policy)
        except (OSError, ValueError) as error:
            parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
