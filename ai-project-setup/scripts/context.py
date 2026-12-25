#!/usr/bin/env python3
"""Read a task-specific Markdown extract from standard project records."""

import argparse
from pathlib import Path
import re
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from settings import DEFAULTS, read_settings, selected_path
import task_records


ROUTES = {
    "resume": ("HANDOFF.md", "PROJECT.md"),
    "plan": ("PROJECT.md", "WORK.md"),
    "tools": ("TOOLS.md",),
    "delegate": ("WORK.md", "PROJECT.md"),
}
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
ARCHIVE = re.compile(
    r"\b(?:archiv(?:e|es|ed)|history|historical|changelog|change log)\b",
    re.IGNORECASE,
)


def read_record(root, name):
    """Read a fixed record after checking each path component."""
    path = root
    for component in ("docs", "ai", name):
        path /= component
        if linked(path):
            raise ValueError("symlink refused")
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root):
        raise ValueError("path leaves project root")
    if not resolved.is_file():
        raise ValueError("expected a regular file")
    return resolved.read_text(encoding="utf-8")


def markdown_blocks(text):
    """Keep contiguous Markdown intact and skip archive heading trees."""
    blocks = []
    pending = []
    block = []
    archive_level = None
    archived = 0
    fence = None

    for line in text.splitlines():
        if fence:
            if archive_level is None:
                block.append(line)
            end = FENCE.match(line)
            if end and end[1].startswith(fence) and not end[2].strip():
                fence = None
            continue
        heading = HEADING.match(line)
        if heading:
            if archive_level is not None and len(heading[1]) > archive_level:
                continue
            archive_level = None
            if block:
                blocks.append("\n".join(pending + block))
                pending, block = [], []
            if ARCHIVE.search(heading[2]):
                archive_level = len(heading[1])
                archived += 1
            else:
                pending.extend((line, ""))
            continue
        start = FENCE.match(line)
        if start:
            fence = start[1]
        if archive_level is not None:
            continue
        if line.strip():
            block.append(line)
        elif block:
            blocks.append("\n".join(pending + block))
            pending, block = [], []
    if pending or block:
        blocks.append("\n".join(pending + block).rstrip())
    return blocks, archived


def extract(root, task, budget):
    body = []
    notes = []
    remaining = budget
    records = list(ROUTES[task])
    for name in records:
        try:
            content = read_record(root, name)
        except FileNotFoundError:
            notes.append(f"`docs/ai/{name}` is missing.")
            if task == "resume" and name == "HANDOFF.md":
                records.insert(1, "WORK.md")
            continue
        except (OSError, UnicodeError):
            notes.append(f"`docs/ai/{name}` omitted (unable to read UTF-8 record).")
            continue
        except ValueError as error:
            notes.append(f"`docs/ai/{name}` omitted ({error}).")
            continue

        blocks, archived = markdown_blocks(content)
        if archived:
            notes.append(f"`docs/ai/{name}` omitted {archived} history/archive section(s).")
        if not content.strip():
            notes.append(f"`docs/ai/{name}` is empty.")
        selected = []
        for block in blocks:
            words = len(block.split())
            if words > remaining:
                status = "truncated" if selected else "omitted"
                notes.append(f"`docs/ai/{name}` {status} due to the word budget.")
                break
            selected.append(block)
            remaining -= words
        if selected:
            body.extend((f"<!-- Source: docs/ai/{name} -->", *selected))
    return body, notes, budget - remaining


def focused(root, query, budget):
    task_id = task_records.select(root, query)
    values, revision = task_records.load(root, task_id)
    name = f"docs/ai/tasks/{task_id}.md"
    body = [f"<!-- Source: {name} -->"]
    notes = [f"Task {task_id} · revision {revision}"]
    used = 0
    for key in ("title", "status", "scope", "constraints", "next", "acceptance", "decisions", "references"):
        line = f"- **{key.title()}** — {values[key]}"
        size = len(line.split())
        if used + size > budget:
            raise ValueError(f"task exceeds budget, read {name} in full or increase --budget")
        body.append(line)
        used += size
    return body, notes, used


def positive_words(value):
    count = int(value)
    if count <= 0:
        raise argparse.ArgumentTypeError("expected a positive word count")
    return count


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path, help="existing project directory")
    parser.add_argument("--task", choices=ROUTES, default="resume")
    parser.add_argument("--focus", help="resume a specific task by ID or unambiguous title fragment")
    parser.add_argument("--settings", type=Path, help="local preferences")
    parser.add_argument("--budget", type=positive_words, metavar="WORDS",
                        help="maximum whitespace-delimited words of record content (default: 600)")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error(f"project root is not an existing directory: {args.root}")
    if args.budget is None:
        try:
            values = read_settings(selected_path(args.settings))
            args.budget = values.get("context_words", DEFAULTS["context_words"])
        except (OSError, ValueError) as error:
            parser.error(str(error))
    if args.focus is not None and args.task not in ("resume", "delegate"):
        parser.error("--focus requires resume or delegate")
    try:
        if args.focus is not None:
            body, notes, used = focused(args.root.resolve(), args.focus, args.budget)
        else:
            body, notes, used = extract(args.root.resolve(), args.task, args.budget)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"# Project context ({args.task})\n\n"
          f"Record content: {used}/{args.budget} words.\n")
    for note in notes:
        print(f"- {note}")
    if body:
        print("\n" + "\n\n".join(body))


if __name__ == "__main__":
    main()
