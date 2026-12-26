#!/usr/bin/env python3
"""Read a task-specific Markdown extract from standard project records."""

import argparse
import json
from pathlib import Path
import re
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from settings import DEFAULTS, read_settings, selected_path
import decisions
import task_records
import verification


ROUTES = {
    "resume": ("HANDOFF.md", "PROJECT.md"),
    "plan": ("PROJECT.md", "WORK.md"),
    "tools": ("TOOLS.md",),
    "delegate": ("WORK.md", "PROJECT.md"),
    "release": ("WORK.md",),
}
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
# Match complete backtick runs of equal length before considering an HTML opener.
INLINE_TOKEN = re.compile(r"\\.|(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)|<!--", re.DOTALL)
LIST_ITEM = re.compile(r"^ {0,3}(?:[-*+]|\d+[.)])\s+")
# A feature can mention history or an archive in its title.
ARCHIVE = re.compile(
    r"(?:(?:previous|past|old)\s+)?(?:(?:project|release|revision|version)\s+)?"
    r"(?:(?:archived|historical)\b|(?:archives?|history|change\s*log)"
    r"(?=$|\s*(?:[:(—–-]|v?\d)|\s+(?:of|notes|entries|records)\b))",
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


def archive_heading(label):
    return ARCHIVE.match(label.rstrip("# \t").strip(" *_`\t"))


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
            if archive_heading(heading[2]):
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


def project_sections(root):
    """Reserve shared policy before spending words on optional records."""
    try:
        content = read_record(root, "PROJECT.md")
    except FileNotFoundError:
        return [], None
    return active_sections(content, {"shared constraints", "project choices"})


def inline_blocks(content):
    """Allow wrapped code spans within prose, without pairing ticks across Markdown blocks."""
    if "<!--" not in content or "`" not in content:
        yield from content.splitlines()
        return
    paragraph = []
    for line in content.splitlines():
        separate = not line.strip() or HEADING.match(line) or FENCE.match(line)
        if paragraph and (separate or LIST_ITEM.match(line)):
            yield "\n".join(paragraph)
            paragraph.clear()
        if separate:
            yield line
        else:
            paragraph.append(line)
    if paragraph:
        yield "\n".join(paragraph)


def strip_comments(text, comment):
    """Keep code verbatim and preserve line boundaries across hidden comments."""
    parts = []
    pos = 0
    while True:
        if comment:
            end = text.find("-->", pos)
            parts.append("\n" * text.count("\n", pos, end if end >= 0 else len(text)))
            if end < 0:
                return "".join(parts), True
            pos = end + 3
        opener = next((m for m in INLINE_TOKEN.finditer(text, pos) if m[0] == "<!--"), None)
        if opener is None:
            return "".join(parts) + text[pos:], False
        parts.append(text[pos:opener.start()])
        pos = opener.end()
        comment = True


def visible_lines(content):
    """Ignore comments in prose and preserve literal comment markers inside code."""
    fence = None
    comment = False
    for block in inline_blocks(content):
        if comment or ("<!--" in block and not fence and not FENCE.match(block)):
            block, comment = strip_comments(block, comment)
        marker = FENCE.match(block)
        example = bool(fence or marker)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = None
        elif marker:
            fence = marker[1]
        for line in block.split("\n"):
            yield line, example


def active_sections(content, titles):
    """Select complete level-two sections outside archives and examples."""
    regular, shared = [], []
    archive = None
    protect = False
    for line, example in visible_lines(content):
        if not example and HEADING.match(line):
            marks, label = HEADING.match(line).groups()
            level = len(marks)
            if archive is None or level <= archive:
                archive = level if archive_heading(label) else None
            if level <= 2:
                protect = (level == 2 and archive is None and
                           label.casefold().rstrip("# ").strip() in titles)
        (shared if protect and archive is None else regular).append(line)
    return shared, "\n".join(regular)


def reserve(shared, budget):
    text = "\n".join(shared).strip()
    remaining = budget - len(text.split())
    if remaining < 0:
        raise ValueError("shared constraints exceed --budget, read docs/ai/PROJECT.md or increase --budget")
    body = ["<!-- Source: docs/ai/PROJECT.md -->", text] if text else []
    return body, remaining


def policy_prose(text):
    """Omit commented and fenced examples from affirmative policy checks."""
    return "\n".join(line for line, example in visible_lines(text) if not example)


def strict_resume(root, budget):
    """Return only protected policy and an intact, recognized checkpoint."""
    from handoff import parse

    try:
        shared, other = project_sections(root)
        if not any(line.strip() for line in shared + (other or "").splitlines()):
            raise ValueError
    except (OSError, ValueError):
        raise ValueError("inspect docs/ai/PROJECT.md for missing or unreadable policy before resuming") from None
    visible = policy_prose("\n".join(shared))
    if not any(line.strip() and not HEADING.match(line) for line in visible.splitlines()):
        raise ValueError("inspect docs/ai/PROJECT.md for project choices or shared constraints before resuming")
    body, remaining = reserve(shared, budget)
    try:
        text = read_record(root, "HANDOFF.md")
        parse(text)
    except (OSError, ValueError):
        raise ValueError("read docs/ai/HANDOFF.md manually or resolve the missing checkpoint") from None
    size = len(text.split())
    if size > remaining:
        raise ValueError(f"docs/ai/HANDOFF.md and policy need {budget - remaining + size} words, "
                         "increase --budget or read both records directly")
    body.extend(("<!-- Source: docs/ai/HANDOFF.md -->", text.rstrip()))
    return body, ["Check current files and open relevant work or decision records before acting."], budget - remaining + size


def extract(root, task, budget):
    notes = []
    records = list(ROUTES[task])
    try:
        shared, project = project_sections(root)
    except (OSError, ValueError) as error:
        notes.append(f"Cannot read shared constraints ({error}). Inspect PROJECT.md before acting.")
        shared, project = [], None
        records = [name for name in records if name != "PROJECT.md"]
    body, remaining = reserve(shared, budget)
    if task == "release":
        visible = policy_prose("\n".join(shared))
        if not any(line.strip() and not HEADING.match(line) for line in visible.splitlines()):
            notes.append("Inspect missing project policy in PROJECT.md before preparing a release.")
        notes.append("Verify coverage against the previous release, current behavior and saved notes.")
    for name in records:
        try:
            if name == "PROJECT.md":
                if project is None:
                    raise FileNotFoundError
                content = project
                if shared and not content.strip():
                    continue
            else:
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

        if task == "release":
            lines, _ = active_sections(content, {"unreleased", "unreleased changes"})
            content = "\n".join(lines)
            visible = policy_prose(content)
            if not any(line.strip() and not HEADING.match(line) for line in visible.splitlines()):
                notes.append("No active unreleased entries in WORK.md. Inspect the authorized change history.")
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


ROLES = {
    "implementer": ("decisions", "next", "acceptance", "references"),
    "reviewer": ("acceptance", "references"),
}


def decision_lines(root, task_id, notes, scan):
    for record in decisions.list_decisions(root, task_id, warnings=notes, scan=scan):
        scope = "local, recheck before applying" if record["scope"] == "local" else "project"
        yield (f"- {record['id']} ({scope}) — {record['choice']} "
               f"Why: {record['why']} Revisit: {record['revisit']} Reference: {record['reference']}")


def verification_lines(root, task_id, environment, overrides, scan):
    for row in verification.report(root, task_id, environment, overrides, scan=scan):
        previous = row["last_pass"]
        line = f"- {row['check']} — {row['status']} ({verification.action(row)}). {row['reason']}"
        if row["requirement"]:
            entry = row["requirement"]
            line += f" Requirement {verification.describe(entry)}: {entry['text']}"
        if previous and row["needs_rerun"]:
            line += f" Last pass: {previous['start']['run_id']}."
        if row["outputs"]:
            line += " Outputs: " + ", ".join(row["outputs"])
        if row.get("from_check"):
            line += f" Uses: {row['from_check']}."
        if row["how"]:
            line += f" Check: {row['how']}"
        yield line


def focused(root, query, budget, role=None, environment=None, overrides=None, scan=None):
    task_id = task_records.select(root, query)
    values, revision = task_records.load(root, task_id)
    name = f"docs/ai/tasks/{task_id}.md"
    shared, _ = project_sections(root)
    body, remaining = reserve(shared, budget)
    notes = [f"Task {task_id} · revision {revision}"]
    for source, lines in (("decisions", list(decision_lines(root, task_id, notes, scan))),
                          ("verification", list(verification_lines(root, task_id, environment, overrides, scan)))):
        if lines:
            remaining -= sum(len(line.split()) for line in lines)
            body.extend([f"<!-- Source: docs/ai/{source}/ -->", *lines])
    body.append(f"<!-- Source: {name} -->")
    fields = ("title", "status", "scope", "constraints") + ROLES[role or "implementer"]
    if role:
        notes.append(f"Role: {role}" + (" (read-only)" if role == "reviewer" else ""))
    for key in fields:
        line = f"- **{key.title()}** — {values[key]}"
        size = len(line.split())
        if size > remaining:
            if key == "references":
                notes.append(f"References omitted due to budget. Read {name} before acting.")
                continue
            raise ValueError(f"required task context exceeds budget, read {name}, PROJECT.md and supporting evidence or increase --budget")
        body.append(line)
        remaining -= size
    return body, notes, budget - remaining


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
    parser.add_argument("--strict", action="store_true", help="require a complete managed resume and shared policy")
    parser.add_argument("--focus", help="resume a specific task by ID or unambiguous title fragment")
    parser.add_argument("--environment", help="current verification environment label for --focus")
    parser.add_argument("--check-environment", action="append", metavar="CHECK=LABEL")
    parser.add_argument("--cost", action="store_true", help="report brief size and focused read counts as JSON on stderr")
    parser.add_argument("--index", type=Path, help="explicit local lookup outside the project")
    parser.add_argument("--role", choices=ROLES, help="select a focused implementation or review brief")
    parser.add_argument("--settings", type=Path, help="local preferences")
    parser.add_argument("--budget", type=positive_words, metavar="WORDS",
                        help="maximum whitespace-delimited words of record content (default: 600)")
    parser.add_argument("--map", type=Path, help="external record aliases, print JSON paths and task metadata")
    args = parser.parse_args()
    if args.strict and (args.task != "resume" or args.focus is not None or args.map is not None):
        parser.error("--strict requires a standard resume without --focus or --map")
    if args.map is not None:
        if (args.task != "resume" or any(value is not None for value in
                (args.settings, args.budget, args.index, args.environment, args.check_environment, args.role))
                or args.cost):
            parser.error("--map accepts only the project root and optional --focus")
        from record_map import mapped
        try:
            print(json.dumps(mapped(args.root, args.map, args.focus), indent=2))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        return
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
    if (args.check_environment or args.environment is not None) and args.focus is None:
        parser.error("--environment requires --focus")
    if args.index and args.focus is None:
        parser.error("--index requires --focus")
    if args.task == "release" and args.focus is not None:
        parser.error("--task release cannot be combined with --focus")
    if args.role and args.focus is None:
        parser.error("--role requires --focus")
    try:
        if args.focus is not None:
            scan = None
            if args.cost or args.index:
                from memory_index import Scan
                scan = Scan(args.root.resolve(), args.index)
            body, notes, used = focused(args.root.resolve(), args.focus, args.budget, args.role,
                                       args.environment, verification.environments(args.check_environment), scan)
        else:
            if args.strict:
                body, notes, used = strict_resume(args.root.resolve(), args.budget)
            else:
                body, notes, used = extract(args.root.resolve(), args.task, args.budget)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    brief = (f"# Project context ({args.task})\n\n"
             f"Record content: {used}/{args.budget} words.\n\n")
    brief += "".join(f"- {note}\n" for note in notes)
    if body:
        brief += "\n" + "\n\n".join(body) + "\n"
    if args.cost:
        stats = scan.stats if args.focus is not None else {}
        print(json.dumps(dict(stats, words=used, budget=args.budget, notes=len(notes),
                              brief_words=len(brief.split()), brief_bytes=len(brief.encode("utf-8")))),
              file=sys.stderr)
    sys.stdout.write(brief)


if __name__ == "__main__":
    main()
