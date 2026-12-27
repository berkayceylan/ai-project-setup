#!/usr/bin/env python3
"""Save and read optional requirement revisions for a named task."""

import argparse
from pathlib import Path
import re
import stat
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from task_records import check_directory, check_id, locked, names_by_task, read_record, record_path, write_record


HEADER = "# Requirement history\n<!-- ai-project-setup:requirements-v1 -->\n\n"
# Check IDs and targets use the same label syntax as verification evidence.
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
ENTRY = re.compile(r"## (" + LABEL.pattern + r") @ ([1-9][0-9]*)")
EXPECT = re.compile(r"[1-9][0-9]*")
LABELS = {"state": "- **State** — ", "text": "- **Text** — ", "target": "- **Target** — "}


def requirement_directory(root, create=False):
    check_directory(root)
    directory = root
    for component in ("docs", "ai", "requirements"):
        directory /= component
        try:
            check_directory(directory)
        except FileNotFoundError:
            if not create:
                return None
            directory.mkdir(exist_ok=True)
            check_directory(directory)
    return directory


def render(entry):
    check, revision = entry["id"], entry["revision"]
    state, description, target = entry["state"], entry["text"], entry["target"]
    for field, value in (("requirement ID", check), ("target", target)):
        if not isinstance(value, str) or not LABEL.fullmatch(value):
            if field == "target" and value is None:
                continue
            raise ValueError(f"{field} must be a short label using letters, digits, '.', '_' or '-'")
    if state not in ("active", "retired"):
        raise ValueError("state must be active or retired")
    if (not isinstance(description, str) or not description.strip()
            or description.splitlines() != [description]
            or any(ord(char) < 32 or ord(char) == 127 for char in description)):
        raise ValueError("text needs a nonempty single-line value")
    fields = [f"{prefix}{entry[key]}" for key, prefix in LABELS.items() if entry[key] is not None]
    return f"## {check} @ {revision}\n" + "\n".join(fields)


def parse(data, path, task):
    entries = []
    revisions = {}
    try:
        text = data.decode("utf-8").replace("\r\n", "\n")
        if not text.startswith(HEADER) or not text.endswith("\n"):
            raise ValueError("missing header or closing newline")
        for block in text[len(HEADER):-1].split("\n\n"):
            heading, *fields = block.split("\n")
            match = ENTRY.fullmatch(heading)
            if not match or len(fields) not in (2, 3):
                raise ValueError("invalid requirement section")
            check, number = match.groups()
            revision = int(number)
            entry = {"id": check, "revision": revision, "target": None, "task": task}
            entry.update({key: value.removeprefix(prefix)
                          for (key, prefix), value in zip(LABELS.items(), fields)})
            if render(entry) != block or revision != revisions.get(check, 0) + 1:
                raise ValueError("noncanonical or out-of-sequence requirement section")
            entries.append(entry)
            revisions[check] = revision
    except ValueError as error:
        raise ValueError(f"unrecognized requirement history at {path}, preserve and review the existing notes manually") from error
    return entries


def load(path, task):
    try:
        previous, info = read_record(path)
    except FileNotFoundError:
        return [], None, None
    return parse(previous, path, task), previous, info


def tasks(root, *, inventory=None) -> list[str]:
    """Return the IDs of all tasks with a safely located requirements file."""
    directory = requirement_directory(Path(root))
    if directory is None:
        return []
    names = names_by_task(directory, inventory=inventory)
    for task in names:
        path = record_path(directory, task, names)
        if linked(path):
            raise ValueError(f"refusing symlink or junction at {path}")
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError(f"expected a regular requirements file at {path}")
    return sorted(names)


def history(root, task, *, inventory=None):
    """Return all revisions for one task in append order."""
    check_id(task)
    directory = requirement_directory(Path(root))
    if directory is None:
        return []
    path = record_path(directory, task, names_by_task(directory, inventory=inventory))
    entries, _, _ = load(path, task)
    return entries


def latest(entries):
    return {entry["id"]: entry for entry in entries}


def current(root, task, *, inventory=None):
    """Return the latest revision of each requirement, including retired ones."""
    return dict(sorted(latest(history(root, task, inventory=inventory)).items()))


def save(root, task, check, expected, text, target=None, retire=False, *, if_changed=False):
    """Append a requirement revision if the expected current revision matches."""
    check_id(task)
    if not isinstance(expected, str) or (expected != "new" and not EXPECT.fullmatch(expected)):
        raise ValueError("expect 'new' or a positive revision number")
    earlier = 0 if expected == "new" else int(expected)
    entry = {"task": task, "id": check, "revision": earlier + 1, "text": text,
             "target": target, "state": "retired" if retire else "active"}
    block = (render(entry) + "\n").encode("utf-8")
    stale = f"stale revision for {task!r} / {check!r}; read the current requirements before retrying"
    directory = requirement_directory(Path(root), create=expected == "new")
    if directory is None:
        raise ValueError(stale)
    with locked(directory, "requirements"):
        path = record_path(directory, task, names_by_task(directory))
        entries, previous, info = load(path, task)
        current_entry = latest(entries).get(check, {})
        revision = current_entry.get("revision", 0)
        if earlier != revision:
            raise ValueError(stale)
        if if_changed and current_entry == dict(entry, revision=revision):
            return revision
        if previous is None:
            data = HEADER.encode("utf-8") + block
        else:
            suffix = b"\n" + block
            if b"\r\n" in previous:
                suffix = suffix.replace(b"\n", b"\r\n")
            data = previous + suffix
        write_record(path, data, previous, info)
    return entry["revision"]


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path, help="existing project directory")
    commands = parser.add_subparsers(dest="command", required=True)
    update = commands.add_parser("set", help="append a requirement revision", allow_abbrev=False)
    update.add_argument("--task", required=True, help="a lowercase task slug")
    update.add_argument("--id", required=True, help="the matching verification check ID")
    update.add_argument("--expect", required=True, help="'new' or the current revision number")
    update.add_argument("--text", required=True, help="single-line requirement text")
    update.add_argument("--target", help="optional non-secret target label")
    update.add_argument("--retire", action="store_true", help="record this revision as retired")
    update.add_argument("--if-changed", action="store_true",
                        help="reuse the expected revision for identical text, target and state")
    listing = commands.add_parser("list", help="list saved requirements", allow_abbrev=False)
    listing.add_argument("--task", required=True, help="a lowercase task slug")
    listing.add_argument("--history", action="store_true", help="show earlier revisions too")
    args = parser.parse_args()
    try:
        if args.command == "set":
            print(save(args.root, args.task, args.id, args.expect, args.text, args.target, args.retire,
                       if_changed=args.if_changed))
        else:
            entries = history(args.root, args.task) if args.history else current(args.root, args.task).values()
            for entry in entries:
                print(render(entry), end="\n\n")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
