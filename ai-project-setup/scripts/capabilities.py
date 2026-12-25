#!/usr/bin/env python3
"""Inventory session capabilities without launching tools, reading credentials or writing files."""

import argparse
import json
from pathlib import Path
import shutil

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


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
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
    print(json.dumps(inventory(args.root, observations), indent=2))


if __name__ == "__main__":
    main()
