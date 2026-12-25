#!/usr/bin/env python3
"""Locate candidate project records and rule references without executing the project."""

import argparse
import csv
from collections import deque
import json
import os
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked

SKIP = {"node_modules", "vendor", "__pycache__", "build", "dist", "target", "venv",
        "secrets", "credentials", "private", "backups"}
DOCUMENTS = {
    "instructions": {"agents", "claude", "gemini", "instructions", "rules", "contributing"},
    "project": {"readme", "overview", "project", "status", "roadmap", "brief"},
    "tasks": {"tasks", "work", "todo", "backlog", "queue", "progress"},
    "handoff": {"handoff", "next", "checkpoint"},
    "decisions": {"decisions", "decision-log", "adr"},
    "verification": {"review", "verification", "checks", "validation", "qa"},
}
SIGNALS = {
    "approval": r"\b(approv\w*|consent|permission|confirmation)\b",
    "read-only": r"\b(read[ -]?only|immutable|never (edit|write|modify))\b",
    "writes": r"\b(writ\w*|editable|modify|edit)\b",
    "language": r"\b(language|english)\b",
    "routing": r"\b(models?|sub-?agents?|routing|workers?)\b",
    "external": r"\b(external|browser|network|online|offline|services?|mcp)\b",
    "workflow": r"\b(workflow|pipeline|step|stage|queue)\b",
}
COLUMNS = {"id", "task_id", "slug", "key", "stage", "state", "status", "folder",
           "path", "task", "title", "priority", "updated", "review", "rank"}
LIMIT = 2000


def project_root(path):
    if linked(path) or not path.is_dir():
        raise ValueError("expected an existing, non-linked project directory")
    return path.resolve(strict=True)


def inspect_file(path, label):
    name = path.name.casefold()
    if name in {"settings.json", "config.json", "workflow.json", "project.json", "mcp.json"}:
        return {"role": "configuration", "path": label}
    if name.endswith(".csv"):
        with path.open("rb") as stream:
            header = stream.readline(8193)
        if len(header) > 8192:
            raise ValueError("oversized header")
        fields = next(csv.reader([header.decode("utf-8-sig")], strict=True))
        known = [field for field in fields if field.casefold() in COLUMNS]
        return {"role": "tasks" if {"stage", "state", "status"}.intersection(
            field.casefold() for field in known) else "table", "path": label, "columns": known}
    if not name.endswith(".md"):
        return None
    role = next((role for role, names in DOCUMENTS.items() if name[:-3] in names), None)
    if not role:
        return None
    record = {"role": role, "path": label}
    if role in {"instructions", "project"}:
        with path.open("rb") as stream:
            content = stream.read(65537)
        if len(content) > 65536:
            record["partial"] = True
        lines = content[:65536].decode("utf-8-sig", "replace").splitlines()
        record["signals"] = {}
        for key, pattern in SIGNALS.items():
            hits = [n for n, line in enumerate(lines, 1) if re.search(pattern, line, re.I)]
            if hits:
                record["signals"][key] = hits[:8]
    return record


def discover(root):
    root = project_root(root)
    pending = deque([(root, 0)])
    records, warnings = [], set()
    remaining = LIMIT
    while pending and remaining:
        directory, depth = pending.popleft()
        try:
            with os.scandir(directory) as children:
                for child in children:
                    remaining -= 1
                    path = Path(child.path)
                    name = path.name.casefold()
                    if not ((name.startswith(".") and name != ".claude") or name in SKIP):
                        try:
                            if linked(path):
                                warnings.add("Skipped linked entries.")
                            elif path.is_dir():
                                if depth < 4:
                                    pending.append((path, depth + 1))
                                else:
                                    warnings.add("Depth limit reached.")
                            elif path.is_file():
                                record = inspect_file(path, path.relative_to(root).as_posix())
                                if record:
                                    records.append(record)
                        except (OSError, ValueError, csv.Error, StopIteration):
                            warnings.add("Some entries could not be inspected.")
                    if not remaining:
                        warnings.add("Entry limit reached.")
                        break
        except OSError:
            warnings.add("Some directories could not be inspected.")
    return {"records": sorted(records, key=lambda record: record["path"]),
            "warnings": sorted(warnings), "review_required": True}


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    try:
        print(json.dumps(discover(parser.parse_args().root), indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
