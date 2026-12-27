#!/usr/bin/env python3
"""Read a task-specific Markdown extract from standard project records."""

import argparse
import json
from pathlib import Path
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from markdown_records import (
    ARCHIVE, FENCE, HEADING, INLINE_TOKEN, LIST_ITEM, archive_heading, archive_lines,
    inline_prose, scan_lines,
)
from portable import configure_output, linked
from settings import DEFAULTS, read_settings, selected_path
import decisions
import task_records
import verification


ROUTES = {
    "rules": (),
    "resume": ("HANDOFF.md", "PROJECT.md"),
    "plan": ("PROJECT.md", "WORK.md"),
    "tools": ("TOOLS.md",),
    "delegate": ("WORK.md", "PROJECT.md"),
    "release": ("WORK.md",),
}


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
    return selected_blocks(scan_lines(text))


def selected_blocks(lines):
    blocks = []
    pending = []
    block = []
    archived = 0

    for line, in_archive, starts_archive in archive_lines(lines):
        if line.heading and (not in_archive or starts_archive):
            if block:
                blocks.append("\n".join(pending + block))
                pending, block = [], []
            if starts_archive:
                archived += 1
            else:
                pending.extend((line.text, ""))
        elif not in_archive:
            if line.example or line.text.strip():
                block.append(line.text)
            elif block:
                blocks.append("\n".join(pending + block))
                pending, block = [], []
    if pending or block:
        blocks.append("\n".join(pending + block).rstrip())
    return blocks, archived


def project_sections(root):
    """Include the map's workflow gates in focused task and rehearsal views."""
    shared, other = project_lines(root, workflow=True)
    return [line.text for line in shared], None if other is None else join_lines(other)


def project_lines(root, *, workflow=False):
    try:
        content = read_record(root, "PROJECT.md")
    except FileNotFoundError:
        return [], None
    titles = {"shared constraints", "project choices"}
    if workflow:
        titles.add("workflow checks")
    return section_lines(scan_lines(content), titles)


def strip_comments(text, comment):
    """Keep code verbatim and preserve line boundaries across hidden comments."""
    visible, _, comment = inline_prose(text, comment)
    return visible, comment


def visible_lines(content):
    """Ignore comments in prose and preserve literal comment markers inside code."""
    for line in scan_lines(content):
        yield line.text, line.example


def active_sections(content, titles):
    """Select complete level-two sections outside archives and examples."""
    shared, regular = section_lines(scan_lines(content), titles)
    return [line.text for line in shared], join_lines(regular)


def section_lines(lines, titles):
    regular, shared = [], []
    protect = False
    for line, in_archive, _ in archive_lines(lines):
        if line.heading and len(line.heading[1]) <= 2:
            protect = (len(line.heading[1]) == 2 and not in_archive and
                       line.heading[2].casefold().rstrip("# ").strip() in titles)
        (shared if protect and not in_archive else regular).append(line)
    return shared, regular


def join_lines(lines):
    return "\n".join(line.text for line in lines)


def has_policy(lines):
    return any(line.policy.strip() and not line.heading for line in lines)


def reserve(shared, budget):
    text = "\n".join(shared).strip()
    remaining = budget - len(text.split())
    if remaining < 0:
        raise ValueError("shared constraints exceed --budget, read docs/ai/PROJECT.md or increase --budget")
    body = ["<!-- Source: docs/ai/PROJECT.md -->", text] if text else []
    return body, remaining


def policy_prose(text):
    """Mask commented and literal examples while retaining source line numbers."""
    return "\n".join(line.policy for line in scan_lines(text))


def strict_resume(root, budget):
    """Return only protected policy and an intact, recognized checkpoint."""
    from handoff import parse

    try:
        shared, other = project_lines(root)
        if not any(line.text.strip() for line in shared + (other or [])):
            raise ValueError
    except (OSError, ValueError):
        raise ValueError("inspect docs/ai/PROJECT.md for missing or unreadable policy before resuming") from None
    if not has_policy(shared):
        raise ValueError("inspect docs/ai/PROJECT.md for project choices or shared constraints before resuming")
    body, remaining = reserve([line.text for line in shared], budget)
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


def extract(root, task, budget, *, complete_release=False):
    notes = []
    records = list(ROUTES[task])
    try:
        shared, project = project_lines(root, workflow=task == "rules")
    except (OSError, ValueError) as error:
        notes.append(f"Cannot read shared constraints ({error}). Inspect PROJECT.md before acting.")
        shared, project = [], None
        records = [name for name in records if name != "PROJECT.md"]
    if task == "rules":
        if not has_policy(shared):
            raise ValueError("no readable standard policy sections, inspect docs/ai/PROJECT.md directly")
        notes.append("Standard sections only. Check applicable instructions and any separate approval sources.")
    body, remaining = reserve([line.text for line in shared], budget)
    if task == "release":
        if not has_policy(shared):
            if complete_release:
                raise ValueError("review missing shared policy in PROJECT.md before preparing a release")
            notes.append("Inspect missing project policy in PROJECT.md before preparing a release.")
        notes.append("Verify coverage against the previous release, current behavior and saved notes.")
    for name in records:
        try:
            if name == "PROJECT.md":
                if project is None:
                    raise FileNotFoundError
                lines = project
                if shared and not any(line.text.strip() for line in lines):
                    continue
            else:
                lines = list(scan_lines(read_record(root, name)))
        except FileNotFoundError:
            if complete_release:
                raise ValueError("missing WORK.md, check the authorized change history") from None
            notes.append(f"`docs/ai/{name}` is missing.")
            if task == "resume" and name == "HANDOFF.md":
                records.insert(1, "WORK.md")
            continue
        except (OSError, UnicodeError):
            if complete_release:
                raise ValueError("cannot read WORK.md, inspect the change history") from None
            notes.append(f"`docs/ai/{name}` omitted (unable to read UTF-8 record).")
            continue
        except ValueError as error:
            if complete_release:
                raise
            notes.append(f"`docs/ai/{name}` omitted ({error}).")
            continue

        if task == "release":
            lines, _ = section_lines(lines, {"unreleased", "unreleased changes"})
            if not has_policy(lines):
                if complete_release:
                    raise ValueError("no active unreleased entries in WORK.md, inspect the change history")
                notes.append("No active unreleased entries in WORK.md. Inspect the authorized change history.")
                continue
        blocks, archived = selected_blocks(lines)
        if complete_release:
            required = budget - remaining + sum(len(block.split()) for block in blocks)
            if required > budget:
                raise ValueError(f"release entries and policy need {required} words, "
                                 "read both sources or raise --expand-to")
        if archived:
            notes.append(f"`docs/ai/{name}` omitted {archived} history/archive section(s).")
        if not any(line.text.strip() for line in lines):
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


def focused(root, query, budget, role=None, environment=None, overrides=None, scan=None,
            *, initial_budget=None):
    task_id, values, revision = task_records.resolve(root, query)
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
        if not has_policy(scan_lines("\n".join(shared))):
            notes.append("No standard project policy found. Confirm the applicable rules with the lead.")
        notes.append("Confirm scoped instructions and approvals. Cite the applicable decision or name the unresolved owner. "
                     "Report missing evidence to the lead before dependent work.")
        if values["status"] != "active":
            notes.append("Implementation paused. Resolve task status with the lead before editing.")
    for key in fields:
        line = f"- **{key.title()}** — {values[key]}"
        size = len(line.split())
        optional_overflow = (key == "references" and initial_budget is not None
                             and budget - remaining + size > initial_budget)
        if size > remaining or optional_overflow:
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
    parser.add_argument("--expand-to", type=positive_words, metavar="WORDS",
                        help="allow mandatory material to exceed the initial budget up to this ceiling")
    parser.add_argument("--map", type=Path, help="external record aliases, print JSON paths and task metadata")
    args = parser.parse_args()
    if args.strict and (args.task != "resume" or args.focus is not None or args.map is not None):
        parser.error("--strict requires a standard resume without --focus or --map")
    if args.map is not None:
        if (args.task != "resume" or any(value is not None for value in
                (args.settings, args.budget, args.expand_to, args.index, args.environment,
                 args.check_environment, args.role))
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
    ceiling = args.expand_to or args.budget
    if ceiling < args.budget:
        parser.error("--expand-to must be at least the initial --budget")
    if args.expand_to and not (args.strict or args.focus is not None or args.task in ("rules", "release")):
        parser.error("--expand-to requires --strict, --focus, --task rules or --task release")
    try:
        if args.focus is not None:
            scan = None
            if args.cost or args.index:
                from memory_index import Scan
                scan = Scan(args.root.resolve(), args.index)
            body, notes, used = focused(args.root.resolve(), args.focus, ceiling, args.role,
                                       args.environment, verification.environments(args.check_environment),
                                       scan, initial_budget=args.budget)
        else:
            if args.strict:
                body, notes, used = strict_resume(args.root.resolve(), ceiling)
            else:
                body, notes, used = extract(args.root.resolve(), args.task, ceiling,
                                            complete_release=args.expand_to is not None)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    effective = max(used, args.budget)
    if effective > args.budget:
        notes.append(f"Expanded from {args.budget} to {effective} words for required evidence (limit {ceiling}).")
    brief = (f"# Project context ({args.task})\n\n"
             f"Record content: {used}/{effective} words.\n\n")
    brief += "".join(f"- {note}\n" for note in notes)
    if body:
        brief += "\n" + "\n\n".join(body) + "\n"
    if args.cost:
        stats = dict(scan.stats) if args.focus is not None else {}
        if args.expand_to:
            stats.update(initial_budget=args.budget, ceiling=ceiling)
        print(json.dumps(dict(stats, words=used, budget=effective, notes=len(notes),
                              brief_words=len(brief.split()), brief_bytes=len(brief.encode("utf-8")))),
              file=sys.stderr)
    sys.stdout.write(brief)


if __name__ == "__main__":
    main()
