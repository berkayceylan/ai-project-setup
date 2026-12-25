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
TOPIC = {"topic": "Topic"}
SUPERSEDES = {"supersedes": "Supersedes"}
RETIREMENT_HEADER = "# Decision retirement\n<!-- ai-project-setup:decision-retirement-v1 -->\n\n"
HISTORY_LABELS = {
    "state": "State", "supersedes": "Supersedes", "superseded_by": "Superseded by",
    "retirement_reason": "Retirement reason",
}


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


def field_line(key, label, value):
    if (not isinstance(value, str) or not value.strip() or value.splitlines() != [value]
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise ValueError(f"{key} needs a nonempty single-line value")
    return f"- **{label}** — {value}\n"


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
    labels = LABELS
    if "topic" in values:
        check_id(values["topic"], "topic")
        labels = labels | TOPIC
    if "supersedes" in values:
        check_id(values["supersedes"], "decision")
        labels = labels | SUPERSEDES
    return HEADER + "".join(field_line(key, label, ", ".join(tasks) if key == "tasks" else values[key])
                            for key, label in labels.items())


def parse(data, path):
    try:
        text = data.decode("utf-8").replace("\r\n", "\n")
        lines = text.removeprefix(HEADER).splitlines()
        labels = LABELS
        if any(line.startswith("- **Topic** — ") for line in lines):
            labels = labels | TOPIC
        if any(line.startswith("- **Supersedes** — ") for line in lines):
            labels = labels | SUPERSEDES
        if len(lines) == len(labels):
            values = {key: line.removeprefix(f"- **{label}** — ")
                      for (key, label), line in zip(labels.items(), lines)}
            values["tasks"] = values["tasks"].split(", ")
            if render(values) == text:
                return values
    except ValueError:
        pass
    raise ValueError(f"unrecognized decision record at {path}, preserve and review the existing notes manually")


def read_decisions(directory, names, task, warnings, scan=None):
    records = {}
    candidates = scan.select('decisions', names, task) if scan else names
    for decision_id in sorted(candidates):
        path = record_path(directory, decision_id, names)
        data, _ = read_record(path)
        try:
            records[decision_id] = parse(data, path)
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
    return records


def read_retirement(path):
    data, _ = read_record(path)
    prefix = RETIREMENT_HEADER + "- **Reason** — "
    try:
        text = data.decode("utf-8").replace("\r\n", "\n")
        reason = text.removeprefix(prefix).removesuffix("\n")
        if RETIREMENT_HEADER + field_line("reason", "Reason", reason) == text:
            return reason
    except ValueError:
        pass
    raise ValueError(f"unrecognized decision retirement at {path}, preserve and review the existing notes manually")


def retirement_names(directory):
    try:
        check_directory(directory)
    except FileNotFoundError:
        return {}
    return names_by_task(directory)


def successor_links(records, selected):
    successors = {}
    for decision_id, record in records.items():
        predecessor = record.get("supersedes")
        if predecessor is None or (decision_id not in selected and predecessor not in selected):
            continue
        if predecessor not in records:
            raise ValueError(f"decision {decision_id!r} supersedes missing decision {predecessor!r}")
        if set(record["tasks"]) != set(records[predecessor]["tasks"]):
            raise ValueError(f"decision {decision_id!r} must have the same task IDs as {predecessor!r}")
        if predecessor in successors:
            raise ValueError(f"decision {predecessor!r} has multiple replacements")
        successors[predecessor] = decision_id

    pending = set(selected)
    for first in selected.keys() - successors.values():
        current = first
        while current is not None:
            pending.remove(current)
            current = successors.get(current)
    if pending:
        raise ValueError(f"decision {min(pending)!r} is in a supersession cycle")
    return successors


def decision_history(directory, task=None, warnings=None, scan=None):
    retirements = directory / "retirements"
    # A retirement cannot precede creation of its decision by a cooperating writer.
    retired_names = retirement_names(retirements)
    names = names_by_task(directory)
    records = read_decisions(directory, names, task, warnings, scan)
    selected = {decision_id: record for decision_id, record in records.items()
                if task is None or task in record["tasks"]}
    successors = successor_links(records, selected)
    for decision_id in sorted(retired_names):
        if decision_id not in names:
            raise ValueError(f"retirement refers to missing decision {decision_id!r}")
        if decision_id not in selected:
            continue
        if decision_id in successors:
            raise ValueError(f"retired decision {decision_id!r} also has a replacement")
        path = record_path(retirements, decision_id, retired_names)
        selected[decision_id].update(state="retired", retirement_reason=read_retirement(path))
    for decision_id, record in selected.items():
        if decision_id in successors:
            record.update(state="superseded", superseded_by=successors[decision_id])
        else:
            record.setdefault("state", "active")
    if scan:
        scan.stats["relevant"] += len(selected)
        scan.stats["inactive_decisions"] = sum(row["state"] != "active" for row in selected.values())
    return selected


def list_decisions(root: Path, task=None, warnings=None, *, history=False, scan=None) -> list[dict]:
    """Return decisions ordered by ID, optionally including lifecycle history."""
    if task is not None:
        check_id(task, "task")
    directory = decision_directory(root)
    if directory is None:
        return []
    records = decision_history(directory, task, warnings, scan)
    if history:
        return [{"id": decision_id, **record} for decision_id, record in records.items()]
    return [{"id": decision_id, **{key: record[key] for key in (LABELS | TOPIC) if key in record}}
            for decision_id, record in records.items() if record["state"] == "active"]


def require_active(records, decision_id):
    record = records.get(decision_id)
    if record is None:
        raise ValueError(f"decision {decision_id!r} does not exist")
    if record["state"] != "active":
        raise ValueError(f"decision {decision_id!r} is already {record['state']}")
    return record


def add_decision(root, decision_id, values, *, supersedes=None):
    check_id(decision_id, "decision")
    if supersedes is None:
        supersedes = values.get("supersedes")
    if supersedes is not None:
        check_id(supersedes, "decision")
        if decision_id == supersedes:
            raise ValueError(f"decision {decision_id!r} cannot supersede itself")
        values = {**values, "supersedes": supersedes}
    data = render(values).encode("utf-8")
    directory = decision_directory(root, create=supersedes is None)
    if directory is None:
        raise ValueError(f"decision {supersedes!r} does not exist")
    with locked(directory, "decisions"):
        path = record_path(directory, decision_id, names_by_task(directory))
        if linked(path):
            raise ValueError(f"refusing symlink or junction at {path}")
        if supersedes is not None:
            previous = require_active(decision_history(directory), supersedes)
            if "topic" in previous:
                if values.get("topic", previous["topic"]) != previous["topic"]:
                    raise ValueError("A replacement must preserve its decision topic.")
                data = render({**values, "topic": previous["topic"]}).encode("utf-8")
            if set(values["tasks"]) != set(previous["tasks"]):
                raise ValueError(f"decision {decision_id!r} must have the same task IDs as {supersedes!r}")
        try:
            write_record(path, data)
        except FileExistsError:
            raise ValueError(f"decision {decision_id!r} already exists at {path}") from None
    return path.relative_to(root)


def retire_decision(root, decision_id, reason):
    check_id(decision_id, "decision")
    data = (RETIREMENT_HEADER + field_line("reason", "Reason", reason)).encode("utf-8")
    directory = decision_directory(root)
    if directory is None:
        raise ValueError(f"decision {decision_id!r} does not exist")
    with locked(directory, "decisions"):
        require_active(decision_history(directory), decision_id)
        retirements = directory / "retirements"
        retirements.mkdir(exist_ok=True)
        check_directory(retirements)
        path = record_path(retirements, decision_id, names_by_task(retirements))
        write_record(path, data)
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
    add.add_argument("--topic", help="optional mutually exclusive choice shared by a task")
    add.add_argument("--supersedes", help="replace an active decision with the same task IDs")
    retire = commands.add_parser("retire", help="retire an active decision", allow_abbrev=False)
    retire.add_argument("id", help="the active decision slug")
    retire.add_argument("--reason", required=True, help="why the decision no longer applies")
    listing = commands.add_parser("list", help="read existing decision records", allow_abbrev=False)
    listing.add_argument("--task", help="filter by exact task ID")
    listing.add_argument("--history", action="store_true", help="include superseded and retired decisions")
    args = parser.parse_args()
    try:
        if args.command == "add":
            values = {key: getattr(args, key) for key in LABELS if key != "tasks"}
            values["tasks"] = args.task
            if args.topic:
                values["topic"] = args.topic
            print(add_decision(args.root, args.id, values, supersedes=args.supersedes).as_posix())
        elif args.command == "retire":
            print(retire_decision(args.root, args.id, args.reason).as_posix())
        else:
            labels = LABELS | TOPIC | (HISTORY_LABELS if args.history else {})
            for decision in list_decisions(args.root, task=args.task, history=args.history):
                print(f"## {decision['id']}")
                for key, label in labels.items():
                    if key not in decision:
                        continue
                    value = ", ".join(decision[key]) if key == "tasks" else decision[key]
                    if key == "scope" and value == "local":
                        value = "local (recheck before applying)"
                    print(f"- **{label}** — {value}")
                print()
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
