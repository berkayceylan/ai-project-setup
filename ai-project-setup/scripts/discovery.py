#!/usr/bin/env python3
"""Locate candidate project records and rule references without executing the project."""

import argparse
import csv
from collections import deque
from datetime import date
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
    "instructions": {"agents", "agents.override", "claude", "claude.local", "gemini", "codex", "opencode", "instructions", "rules", "contributing"},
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
LIMIT = 2_000
DEEP_LIMIT = 10_000
DEPTH = 4
DEEP_DEPTH = 8
ROOT_INSTRUCTIONS = (
    "AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md",
    "CODEX.md", "OPENCODE.md", "INSTRUCTIONS.md", "RULES.md", "CONTRIBUTING.md",
)


class EntryBudget:
    def __init__(self, deep=False):
        self.remaining = DEEP_LIMIT if deep else LIMIT
        self.partial = False

    def entries(self, directory):
        if not self.remaining:
            self.partial = True
            return
        with os.scandir(directory) as children:
            for child in children:
                if not self.remaining:
                    self.partial = True
                    break
                self.remaining -= 1
                yield child


def skipped(name, allow_claude=False):
    name = name.casefold()
    return name in SKIP or (name.startswith(".") and not (allow_claude and name == ".claude"))


def tree_entries(root, budget, depth_limit, warnings, allow_claude=False):
    pending = deque([(root, 0)])
    while pending and not budget.partial:
        directory, depth = pending.popleft()
        try:
            for child in budget.entries(directory):
                path = Path(child.path)
                if skipped(child.name, allow_claude):
                    continue
                try:
                    if linked(path):
                        warnings.add("Skipped linked entries.")
                    elif child.is_dir(follow_symlinks=False):
                        yield path, True
                        if depth < depth_limit:
                            pending.append((path, depth + 1))
                        else:
                            warnings.add("Depth limit reached.")
                    elif child.is_file(follow_symlinks=False):
                        yield path, False
                except OSError:
                    warnings.add("Some entries could not be inspected.")
        except OSError:
            warnings.add("Some directories could not be inspected.")


def project_root(path):
    if linked(path) or not path.is_dir():
        raise ValueError("expected an existing, non-linked project directory")
    return path.resolve(strict=True)


def inspect_file(path, label, deep=False):
    name = path.name.casefold()
    if name in {"settings.json", "config.json", "workflow.json", "project.json", "mcp.json"}:
        return {"role": "configuration", "path": label}
    if name.endswith(".csv"):
        header_bytes = (32 if deep else 8) * 1024
        with path.open("rb") as stream:
            header = stream.readline(header_bytes + 1)
        if len(header) > header_bytes:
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
        read_bytes = (256 if deep else 64) * 1024
        hint_limit = 32 if deep else 8
        with path.open("rb") as stream:
            content = stream.read(read_bytes + 1)
        if len(content) > read_bytes:
            record["partial"] = True
        lines = content[:read_bytes].decode("utf-8-sig", "replace").splitlines()
        record["signals"] = {}
        for key, pattern in SIGNALS.items():
            matches = [n for n, line in enumerate(lines, 1) if re.search(pattern, line, re.I)]
            if matches:
                record["signals"][key] = matches[:hint_limit]
            if len(matches) > hint_limit:
                record.setdefault("omitted_signals", {})[key] = len(matches) - hint_limit
    return record


def add_record(path, root, deep, records, warnings):
    try:
        record = inspect_file(path, path.relative_to(root).as_posix(), deep)
        if record:
            records.append(record)
    except (OSError, ValueError, csv.Error, StopIteration):
        warnings.add("Some entries could not be inspected.")


def discover(root, *, deep=False):
    root = project_root(root)
    records, warnings = [], set()
    budget = EntryBudget(deep)
    for path, is_dir in tree_entries(root, budget, DEEP_DEPTH if deep else DEPTH, warnings, allow_claude=True):
        if not is_dir:
            add_record(path, root, deep, records, warnings)
    if budget.partial:
        warnings.add("Entry limit reached.")
        # A fixed set of direct probes protects known root instructions in wide trees.
        found = {record["path"].casefold() for record in records if "/" not in record["path"]}
        for name in ROOT_INSTRUCTIONS:
            if name.casefold() in found:
                continue
            for filename in (name, name.lower()):
                path = root / filename
                try:
                    if linked(path):
                        warnings.add("Skipped linked entries.")
                    elif path.is_file():
                        add_record(path, root, deep, records, warnings)
                        break
                except OSError:
                    warnings.add("Some entries could not be inspected.")
    return {"records": sorted(records, key=lambda record: record["path"]),
            "warnings": sorted(warnings), "review_required": True}


def sources(root, directory, topic=None, *, deep=False):
    """List current local candidates without reading document bodies or inferring approval."""
    from record_map import portable_part

    root = project_root(root)
    path = root
    for part in directory.split("/"):
        portable_part(part)
        path /= part
        if skipped(part) or linked(path) or not path.is_dir():
            raise ValueError("use an accessible project-relative source directory without links")
    if not path.resolve(strict=True).is_relative_to(root):
        raise ValueError("source directory leaves the project")
    if topic is not None and not topic.strip():
        raise ValueError("supply a nonempty filename topic")
    matches, warnings = [], set()
    budget = EntryBudget(deep)
    for entry in budget.entries(path):
        name = entry.name
        if skipped(name) or (topic and topic.casefold() not in name.casefold()):
            continue
        candidate = path / name
        if linked(candidate):
            warnings.add("Skipped linked entries.")
            continue
        if candidate.suffix.lower() not in (".md", ".txt", ".csv", ".tsv") or not entry.is_file(follow_symlinks=False):
            continue
        dates = []
        for value in re.findall(r"(?<!\d)\d{4}-\d\d-\d\d(?!\d)", name):
            try:
                dates.append(date.fromisoformat(value).isoformat())
            except ValueError:
                warnings.add("Invalid date in a file name.")
        matches.append({"path": candidate.relative_to(root).as_posix(),
                        "filename_date": dates[0] if len(dates) == 1 else None})
    if budget.partial:
        warnings.add("Entry limit reached. Inspect the remaining directory before deciding.")
    matches.sort(key=lambda m: m["path"])
    matches.sort(key=lambda m: m["filename_date"] or "", reverse=True)
    action = ("Check the policy for the owner. Verify scope, revision and withdrawal. "
              "Cite the effective decision for the item or name the owner and pause if unresolved.")
    if topic:
        action = ("Filtered by filename only. If unresolved, retry without --topic in the same "
                  "permitted directory. " + action)
    if budget.partial or not matches:
        warnings.add("This listing cannot establish absence of a decision.")
    return {"candidates": matches, "warnings": sorted(warnings), "review_required": True,
            "next": action}


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--sources", metavar="DIRECTORY", help="list local source candidates in one directory")
    parser.add_argument("--topic", help="optional filename substring for --sources")
    parser.add_argument("--deep", action="store_true", help="raise bounded scan and read limits")
    args = parser.parse_args()
    if args.topic is not None and args.sources is None:
        parser.error("--topic requires --sources")
    try:
        report = (sources(args.root, args.sources, args.topic, deep=args.deep)
                  if args.sources is not None else discover(args.root, deep=args.deep))
        print(json.dumps(report, indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
