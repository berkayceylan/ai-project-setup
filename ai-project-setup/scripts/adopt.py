#!/usr/bin/env python3
"""Assess an existing workspace offline without writing files or invoking project tools."""

import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from discovery import discover
from portable import configure_output
from record_map import mapped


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
            "context": context, "changes": [],
            "next": "Review scoped rules and unresolved roles before proposing any changes."}


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--mode", choices=("assess",), default="assess")
    parser.add_argument("--map", type=Path, help="explicit private record aliases")
    parser.add_argument("--focus", help="select one mapped CSV task")
    args = parser.parse_args()
    try:
        report = assess(args.root, args.map, args.focus)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
