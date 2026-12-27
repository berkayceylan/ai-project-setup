#!/usr/bin/env python3
"""Read and save optional, named project checkpoints."""

import argparse
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked


LABELS = {
    "title": "Title", "scope": "Scope", "constraints": "Constraints",
    "decisions": "Decisions", "acceptance": "Acceptance checks", "next": "Next action",
    "status": "Status", "references": "References",
}
STATUSES = ("active", "blocked", "done")
HEADER = "# Task checkpoint\n<!-- ai-project-setup:task-v1 -->\n\n"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DEVICES = re.compile(r"con|prn|aux|nul|(?:com|lpt)[1-9]")
REVISION = re.compile(r"[0-9a-f]{64}")
LOCK_WAIT = 5.0


def valid_id(value):
    return (isinstance(value, str) and len(value) <= 64
            and SLUG.fullmatch(value) is not None and DEVICES.fullmatch(value) is None)


def check_id(task_id):
    if not valid_id(task_id):
        raise ValueError(f"invalid task ID {task_id!r}, use a portable lowercase slug of 1–64 characters")


def check_directory(path):
    if linked(path):
        raise ValueError(f"refusing symlink or junction at {path}")
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"expected a directory at {path}")
    return info


def task_directory(root, create=False):
    check_directory(root)
    directory = root
    for component in ("docs", "ai", "tasks"):
        directory /= component
        try:
            check_directory(directory)
        except FileNotFoundError:
            if not create:
                raise
            directory.mkdir(exist_ok=True)
            check_directory(directory)
    return directory


@contextmanager
def locked(directory: Path, name: str):
    """Exclusively reserve .<name>.lock for a cooperating writer in an existing directory."""
    check_id(name)
    check_directory(directory)
    lock = directory / f".{name}.lock"
    deadline = time.monotonic() + LOCK_WAIT
    while True:
        try:
            lock.mkdir()
        except FileExistsError:
            try:
                check_directory(lock)
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                raise ValueError(f"write lock is busy at {lock}; retry after the writer finishes") from None
            time.sleep(0.05)
        else:
            break
    try:
        yield
    finally:
        lock.rmdir()


def directory_state(directory):
    info = check_directory(directory)
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def names_by_task(directory, *, inventory=None):
    """List portable task names, optionally reusing an inventory for one read operation."""
    if inventory is not None:
        before = directory_state(directory)
        cached = inventory.get(directory)
        if cached is not None and cached[0] == before:
            return cached[1]
    names = {}
    for path in directory.iterdir():
        normalized = path.name.rstrip(" .").casefold()
        if normalized.endswith(".md") and valid_id(normalized[:-3]):
            names.setdefault(normalized[:-3], []).append(path.name)
    if inventory is not None:
        if directory_state(directory) != before:
            raise ValueError(f"record directory changed during listing at {directory}, retry the read")
        inventory[directory] = before, names
    return names


def record_path(directory, task_id, names):
    filename = task_id + ".md"
    alternate_names = sorted(set(names.get(task_id, ())) - {filename})
    if alternate_names:
        raise ValueError(f"task filename collision for {filename}: {', '.join(alternate_names)}")
    return directory / filename


def render(values):
    if set(values) != LABELS.keys():
        raise ValueError("a checkpoint requires title, scope, constraints, decisions, acceptance, next, status and references")
    lines = []
    for key, label in LABELS.items():
        value = values[key]
        if (not isinstance(value, str) or not value.strip() or value.splitlines() != [value]
                or any(ord(char) < 32 or ord(char) == 127 for char in value)):
            raise ValueError(f"{key} needs a nonempty single-line value")
        lines.append(f"- **{label}** — {value}\n")
    if values["status"] not in STATUSES:
        raise ValueError("status must be active, blocked or done")
    return HEADER + "".join(lines)


def parse(data, path):
    try:
        text = data.decode("utf-8").replace("\r\n", "\n")
        lines = text.removeprefix(HEADER).splitlines()
        values = {key: line.removeprefix(f"- **{label}** — ")
                  for (key, label), line in zip(LABELS.items(), lines)}
        if render(values) == text:
            return values
    except ValueError:
        pass
    raise ValueError(f"unrecognized task checkpoint at {path}, preserve and merge the existing notes manually")


def read_record(path):
    if linked(path):
        raise ValueError(f"refusing symlink or junction at {path}")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(f"expected a regular task file at {path}")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(os.open(path, flags), "rb") as file:
        current = os.fstat(file.fileno())
        if not os.path.samestat(before, current):
            raise ValueError(f"task file changed during read at {path}, review before retrying")
        return file.read(), current


def revision(data):
    return hashlib.sha256(data).hexdigest()


def load(root: Path, task_id: str, *, inventory=None) -> tuple[dict[str, str], str]:
    """Return the fields and exact file revision of one existing task ID."""
    check_id(task_id)
    directory = task_directory(root)
    path = record_path(directory, task_id, names_by_task(directory, inventory=inventory))
    data, _ = read_record(path)
    return parse(data, path), revision(data)


def _records(root: Path):
    """Scan titles in ID order, keeping the parsed record available to a selector."""
    check_directory(root)
    try:
        directory = task_directory(root)
    except FileNotFoundError:
        return
    names = names_by_task(directory)
    for task_id in sorted(names):
        path = record_path(directory, task_id, names)
        data, _ = read_record(path)
        yield task_id, parse(data, path), data


def available(root: Path) -> dict[str, str]:
    """List task IDs and titles in ID order, without creating any files."""
    return {task_id: fields["title"] for task_id, fields, _ in _records(root)}


def resolve(root: Path, query: str) -> tuple[str, dict[str, str], str]:
    """Return one task, fields and revision from the same read. Retain no cross-call cache."""
    query = query.strip()
    if not query:
        raise ValueError("provide a task ID or part of a task title")
    if valid_id(query):
        try:
            fields, digest = load(root, query)
        except FileNotFoundError:
            pass
        else:
            return query, fields, digest
    needle = query.casefold()
    tasks, matches = {}, {}
    for task_id, fields, data in _records(root):
        title = tasks[task_id] = fields["title"]
        if needle in task_id or needle in title.casefold():
            if not matches:
                selected = task_id, fields, revision(data)
            matches[task_id] = title
    if len(matches) == 1:
        return selected
    choices = ", ".join(f"{task_id} ({title})" for task_id, title in (matches or tasks).items())
    if matches:
        raise ValueError(f"multiple tasks match {query!r}: {choices}")
    raise ValueError(f"no task matches {query!r}. Available tasks: {choices or 'none'}")


def select(root: Path, query: str) -> str:
    """Return only the ID for callers that do not need checkpoint content."""
    return resolve(root, query)[0]


def write_record(path, data, previous=None, info=None, *, verify_stage=False):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
        if verify_stage and read_record(temporary)[0] != data:
            raise ValueError("staged bytes differ, original file preserved")
        if previous is None:
            # Both operations publish the complete file without replacing an existing entry.
            if os.name == "nt":
                os.rename(temporary, path)
            else:
                os.link(temporary, path)
        else:
            mode = stat.S_IMODE(info.st_mode)
            temporary.chmod(mode)
            current, current_info = read_record(path)
            if (current != previous or not os.path.samestat(info, current_info)
                    or stat.S_IMODE(current_info.st_mode) != mode):
                raise ValueError(f"task file changed during update at {path}, review before retrying")
            os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def save(root: Path, task_id: str, values: dict[str, str], expected: str) -> str:
    """Save a checkpoint if expected is 'new' or the current exact file revision."""
    check_id(task_id)
    if not isinstance(expected, str) or (expected != "new" and not REVISION.fullmatch(expected)):
        raise ValueError("expect 'new' or a revision from the current task checkpoint")
    data = render(values).encode("utf-8")
    check_directory(root)
    try:
        directory = task_directory(root, create=expected == "new")
    except FileNotFoundError:
        raise ValueError(f"stale revision for missing task {task_id!r}") from None
    with locked(directory, "tasks"):
        path = record_path(directory, task_id, names_by_task(directory))
        try:
            previous, info = read_record(path)
        except FileNotFoundError:
            if expected != "new":
                raise ValueError(f"stale revision for missing task {task_id!r}") from None
            write_record(path, data)
            return revision(data)
        current = revision(previous)
        if expected != current:
            raise ValueError(f"stale revision for task {task_id!r}; read the current checkpoint before retrying")
        earlier = parse(previous, path)
        if earlier == values:
            return current
        if b"\r\n" in previous:
            data = data.replace(b"\n", b"\r\n")
        write_record(path, data, previous, info)
        return revision(data)


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path, help="existing project directory")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list existing task IDs and titles", allow_abbrev=False)
    show = commands.add_parser("show", help="read a task and its revision", allow_abbrev=False)
    show.add_argument("query", help="exact task ID or unique part of an ID or title")
    write = commands.add_parser("save", help="create or update a task", allow_abbrev=False)
    write.add_argument("--id", required=True, help="a lowercase task slug")
    write.add_argument("--expect", required=True, help="'new' or the revision returned by show")
    for key, label in LABELS.items():
        write.add_argument(f"--{key}", required=True, help=label, choices=STATUSES if key == "status" else None)
    args = parser.parse_args()
    try:
        if args.command == "list":
            for task_id, title in available(args.root).items():
                print(f"{task_id}\t{title}")
        elif args.command == "show":
            task_id, values, current = resolve(args.root, args.query)
            print(f"Task ID: {task_id}\nRevision: {current}\n\n{render(values)}", end="")
        else:
            values = {key: getattr(args, key) for key in LABELS}
            print(save(args.root, args.id, values, args.expect))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
