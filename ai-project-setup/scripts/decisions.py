#!/usr/bin/env python3
"""Add and list optional, append-only project decision records."""

import argparse
from pathlib import Path
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from task_records import check_directory, locked, names_by_task, read_record, record_path, valid_id, write_record


HEADER = "# Decision record\n<!-- ai-project-setup:decision-v1 -->\n\n"
LABELS = {
    "tasks": "Tasks", "choice": "Choice", "why": "Why", "scope": "Scope",
    "revisit": "Revisit", "reference": "Reference",
}
SCOPES = ("project", "local")


def check_id(value, kind):
    if not valid_id(value):
        raise ValueError(f"invalid {kind} ID {value!r}, use a portable lowercase slug of 1–64 characters")


def decision_directory(root, create=False):
    check_directory(root)
    directory = root
    for component in ("docs", "ai", "decisions"):
        directory /= component
        try:
            check_directory(directory)
        except FileNotFoundError:
            if not create:
                return None
            directory.mkdir(exist_ok=True)
            check_directory(directory)
    return directory


def render(values):
    tasks = values["tasks"]
    if not tasks:
        raise ValueError("a decision requires at least one task ID")
    for task in tasks:
        check_id(task, "task")
    if len(set(tasks)) != len(tasks):
        raise ValueError("task IDs must be unique within a decision")
    if values["scope"] not in SCOPES:
        raise ValueError("scope must be project or local")
    lines = []
    for key, label in LABELS.items():
        value = ", ".join(tasks) if key == "tasks" else values[key]
        if (not value.strip() or value.splitlines() != [value]
                or any(ord(char) < 32 or ord(char) == 127 for char in value)):
            raise ValueError(f"{key} needs a nonempty single-line value")
        lines.append(f"- **{label}** — {value}\n")
    return HEADER + "".join(lines)


def parse(data, path):
    try:
        text = data.decode("utf-8").replace("\r\n", "\n")
        lines = text.removeprefix(HEADER).splitlines()
        if len(lines) == len(LABELS):
            values = {key: line.removeprefix(f"- **{label}** — ")
                      for (key, label), line in zip(LABELS.items(), lines)}
            values["tasks"] = values["tasks"].split(", ")
            if render(values) == text:
                return values
    except ValueError:
        pass
    raise ValueError(f"unrecognized decision record at {path}, preserve and review the existing notes manually")


def list_decisions(root: Path, task=None, warnings=None) -> list[dict]:
    """Return decisions ordered by ID, optionally filtered by an exact task ID."""
    if task is not None:
        check_id(task, "task")
    directory = decision_directory(root)
    if directory is None:
        return []
    names = names_by_task(directory)
    decisions = []
    for decision_id in sorted(names):
        path = record_path(directory, decision_id, names)
        data, _ = read_record(path)
        try:
            values = parse(data, path)
        except ValueError:
            # A damaged body can still have an unambiguous routing header.
            prefix = (HEADER + "- **Tasks** — ").encode()
            raw = data.replace(b"\r\n", b"\n")
            tasks = raw[len(prefix):].split(b"\n", 1)[0].decode("utf-8", "replace").split(", ")
            if task is None or task in tasks:
                raise
            if raw.startswith(prefix) and all(valid_id(item) for item in tasks):
                continue
            if warnings is None:
                raise
            warnings.append(f"Unscoped damaged decision {path.name}. Inspect before acting.")
            continue
        if task is None or task in values["tasks"]:
            decisions.append({"id": decision_id, **values})
    return decisions


def add_decision(root, decision_id, values):
    check_id(decision_id, "decision")
    data = render(values).encode("utf-8")
    directory = decision_directory(root, create=True)
    with locked(directory, "decisions"):
        path = record_path(directory, decision_id, names_by_task(directory))
        if linked(path):
            raise ValueError(f"refusing symlink or junction at {path}")
        try:
            write_record(path, data)
        except FileExistsError:
            raise ValueError(f"decision {decision_id!r} already exists at {path}") from None
    return path.relative_to(root)


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path, help="existing project directory")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="save a new decision ID", allow_abbrev=False,
                              description="Save a new decision record. Keep secrets out of all fields.")
    add.add_argument("--id", required=True, help="a lowercase decision slug")
    add.add_argument("--task", action="append", required=True, help="a lowercase task slug (repeat as needed)")
    for key, label in LABELS.items():
        if key != "tasks":
            add.add_argument(f"--{key}", required=True, help=label, choices=SCOPES if key == "scope" else None)
    listing = commands.add_parser("list", help="read existing decision records", allow_abbrev=False)
    listing.add_argument("--task", help="filter by exact task ID")
    args = parser.parse_args()
    try:
        if args.command == "add":
            values = {key: getattr(args, key) for key in LABELS if key != "tasks"}
            values["tasks"] = args.task
            print(add_decision(args.root, args.id, values).as_posix())
        else:
            for decision in list_decisions(args.root, task=args.task):
                print(f"## {decision['id']}")
                for key, label in LABELS.items():
                    value = ", ".join(decision[key]) if key == "tasks" else decision[key]
                    if key == "scope" and value == "local":
                        value = "local (recheck before applying)"
                    print(f"- **{label}** — {value}")
                print()
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
