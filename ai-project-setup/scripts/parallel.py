#!/usr/bin/env python3
"""Plan disjoint worker batches from a small JSON task graph. Never dispatch workers."""

import argparse
import json
from pathlib import Path
import re
import unicodedata


def scope(path):
    if not isinstance(path, str) or any(c in path for c in "\\:*?[]"):
        raise ValueError("use literal repository-relative paths")
    parts = unicodedata.normalize("NFC", path).casefold().split("/")
    for part in parts:
        # Windows normalizes trailing spaces and periods, including in intermediate names.
        stem = part.split(".", 1)[0].rstrip(" ")
        if (not part or part == ".git" or part.endswith((" ", "."))
                or any(ord(c) < 32 or c in '<>"|' for c in part)
                or re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[1-9¹²³]", stem)):
            raise ValueError("invalid or non-portable task path")
    return tuple(parts)


def overlaps(left, right):
    for a in left:
        for b in right:
            size = min(len(a), len(b))
            if a[:size] == b[:size]:
                return True
    return False


def schedule(tasks, limit=None):
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("expected a nonempty JSON array of tasks")
    if limit is not None and limit < 1:
        raise ValueError("worker limit must be positive")
    dependencies, scopes = {}, {}
    for task in tasks:
        if not isinstance(task, dict) or set(task) != {"id", "writes", "after", "check"}:
            raise ValueError("each task needs id, writes, after and check")
        name, writes, after, check = (task[k] for k in ("id", "writes", "after", "check"))
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError("use lowercase task slugs")
        if name in dependencies or not isinstance(check, str) or not check.strip():
            raise ValueError("duplicate task or missing check")
        if not isinstance(after, list) or not all(isinstance(item, str) for item in after):
            raise ValueError("expected a list of prerequisite task IDs")
        if not isinstance(writes, list):
            raise ValueError("expected a list of write paths")
        dependencies[name] = set(after)
        scopes[name] = [scope(path) for path in writes]
    if any(needed - dependencies.keys() for needed in dependencies.values()):
        raise ValueError("unknown prerequisite")
    batches, finished = [], set()
    while len(finished) < len(tasks):
        batch, occupied = [], []
        for name, needed in dependencies.items():
            if name in finished or not needed <= finished or overlaps(scopes[name], occupied):
                continue
            batch.append(name)
            occupied.extend(scopes[name])
            if len(batch) == limit:
                break
        if not batch:
            raise ValueError("dependency cycle")
        batches.append(batch)
        finished.update(batch)
    return batches


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    try:
        tasks = json.loads(args.plan.read_text(encoding="utf-8"))
        print(json.dumps({"batches": schedule(tasks, args.limit)}))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
