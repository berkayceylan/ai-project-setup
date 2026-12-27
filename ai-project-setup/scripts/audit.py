#!/usr/bin/env python3
"""Check the standard project layout and optional live evidence without writing files."""

import argparse
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from context import positive_words, read_record, strict_resume
from markdown_records import archive_lines, scan_lines
from handoff import parse
from profiles import inspect_project
from settings import unique


RECORDS = ("PROJECT.md", "WORK.md", "TOOLS.md", "HANDOFF.md")
POLICY = re.compile(
    r"^(?:[-*] )?(Owner conversation|Project language|Permitted external routes|"
    r"Browser preference|Git worktrees|Cost mode|Integration mode|Project profiles)"
    r"[ \t]*(?:—|:)[ \t]*(.+)$", re.I | re.M)
WORKER_POLICY = re.compile(
    r"^ {0,3}(?:#{1,6}[ \t]+|(?:[-*+]|[0-9]{1,9}[.)])[ \t]+)?"
    r"[*_]*(?P<ticks>`+)?(?P<label>subagents|parallel workers)"
    r"(?:(?(ticks)(?P=ticks))[*_]*[ \t]*(?:—|:)"
    r"|[ \t]*(?:—|:)(?(ticks)(?P=ticks)))[ \t]*(?P<value>.*)$",
    re.I,
)
LINK = re.compile(r"\]\((?:<([^>]+)>|([^\s)]+))(?:\s+[\"'][^\n]*?[\"'])?\)")
DATES = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def normalized(text):
    return text.strip(" *`").casefold()


def active_policy_lines(text):
    for line, in_archive, _ in archive_lines(scan_lines(text)):
        yield "" if in_archive else line.policy


def worker_declarations(prose):
    """Read both worker policy labels outside archived sections."""
    return worker_fields(active_policy_lines(prose))


def worker_fields(lines):
    for line in lines:
        if match := WORKER_POLICY.match(line):
            yield match["label"], match["value"].rstrip("# ").strip("_ ")


def probes(path):
    if not path:
        return []
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(data, list):
        raise ValueError("expected an array of tool observations")
    seen = set()
    for item in data:
        if not isinstance(item, dict) or set(item) != {"name", "status", "needed", "required"}:
            raise ValueError("each observation needs name, status, needed and required")
        if (not isinstance(item["name"], str) or not normalized(item["name"])
                or len(item["name"].splitlines()) != 1 or normalized(item["name"]) in seen
                or item["status"] not in ("verified", "blocked", "unverified")
                or type(item["needed"]) is not bool or type(item["required"]) is not bool
                or (item["required"] and not item["needed"])):
            raise ValueError("invalid or duplicate tool observation")
        seen.add(normalized(item["name"]))
    return data


HOSTS = ("codex", "claude-code", "gemini-cli", "antigravity", "opencode", "copilot", "other")


def instruction_check(root, host, autoload):
    # Report hints from this project only. Never resolve imports or inspect user settings.
    hints = {
        "codex": ("AGENTS.override.md",),
        "claude-code": ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md"),
        "gemini-cli": ("GEMINI.md",),
        "antigravity": ("GEMINI.md",),
        "copilot": (".github/copilot-instructions.md",),
    }
    present = []
    for name in hints.get(host, ()):
        path = root / name
        if linked(path.parent) or linked(path) or path.is_file():
            present.append(name)
    advice = {
        "codex": "Check override precedence, directory scope and instruction size limits.",
        "claude-code": "Check the version, parent instructions, imports and Project instructions setting.",
        "gemini-cli": "Check context.fileName or an import in GEMINI.md and inspect /memory show.",
        "antigravity": "Check both project instruction files for conflicting rules.",
        "opencode": "Check workspace scope and instruction settings.",
        "copilot": "Check the active harness and applied instructions.",
        "other": "Check the active host's project instruction settings.",
    }
    return {"host": host, "autoload": autoload, "check_paths": present, "advice": advice[host]}


def audit_memory(root, add, warn, environment, overrides):
    """Check optional memory without mutating it or running project commands."""
    import decisions
    import task_records
    import verification

    def links(path, text):
        for match in LINK.finditer(text):
            try:
                url = urlsplit(match[1] or match[2])
                if url.scheme == "file":
                    raise ValueError
                if url.scheme or url.netloc or not url.path:
                    continue
                target = (root / path).parent / unquote(url.path)
                resolved = target.resolve(strict=True)
                if not resolved.is_relative_to(root):
                    raise ValueError
            except (OSError, ValueError, RuntimeError):
                add("memory-link", path, "Missing or out-of-project reference.")

    topics = {}
    try:
        for record in decisions.list_decisions(root):
            path = f"docs/ai/decisions/{record['id']}.md"
            links(path, record["reference"])
            for task in record["tasks"]:
                if "topic" in record:
                    key = (task, record["topic"])
                    if key in topics and topics[key]["choice"] != record["choice"]:
                        add("decision-conflict", path,
                            f"Conflicting active topic {key[1]} for {task} and {topics[key]['id']}.")
                    topics[key] = record
    except (OSError, ValueError) as error:
        add("decision-integrity", "docs/ai/decisions", str(error))

    evidence = {}
    try:
        for row in verification.report(root, environment=environment, overrides=overrides):
            evidence.setdefault(row["task"], []).append(row)
            if row["status"] == "stale":
                warn("stale-evidence", "docs/ai/verification",
                     f"{row['task']}/{row['check']} — {row['reason']}")
    except (OSError, ValueError) as error:
        add("evidence-integrity", "docs/ai/verification", str(error))

    inventory = {}
    try:
        directory = task_records.task_directory(root)
        names = task_records.names_by_task(directory, inventory=inventory)
    except FileNotFoundError:
        return
    except (OSError, ValueError) as error:
        add("task-integrity", "docs/ai/tasks", str(error))
        return
    for task in names:
        path = f"docs/ai/tasks/{task}.md"
        try:
            values, _ = task_records.load(root, task, inventory=inventory)
        except (OSError, ValueError) as error:
            add("task-integrity", path, str(error))
            continue
        links(path, values["references"])
        links(path, values["decisions"])
        if values["status"] == "done":
            rows = evidence.get(task, [])
            missing = [row["check"] for row in rows if row["status"] != "passed"]
            if not rows or missing:
                warn("completion-evidence", path, "Review completion evidence for " +
                     (", ".join(missing) if missing else "this task with no recorded checks") + ".")


def assess(root, max_age, observations, host=None, autoload="unknown",
           memory=False, environment=None, overrides=None, resume_budget=None, expect_workers=None):
    findings, docs, policies, tools, linked_records = [], {}, {}, {}, set()
    worker_policy = {"subagents": set(), "parallel workers": set()}
    caps = set()

    def add(code, path, message, level="error"):
        findings.append(dict(level=level, code=code, path=path, message=message))

    def warn(code, path, message):
        add(code, path, message, "warning")

    for name in ("AGENTS.md", *RECORDS):
        relative = name if name == "AGENTS.md" else "docs/ai/" + name
        path = root / relative
        try:
            if name == "AGENTS.md":
                if linked(path) or not path.is_file():
                    raise ValueError
                text = path.read_text(encoding="utf-8")
            else:
                text = read_record(root, name)
            if not text.strip():
                raise ValueError
        except (OSError, ValueError):
            add("record", relative, "Missing, empty, unreadable or symlinked record.")
            continue
        docs[name] = text
        # The semantic pass handles other Markdown dialects and prose policies.
        lines = list(active_policy_lines(text))
        prose = "\n".join(lines)
        for label, value in (*POLICY.findall(prose), *worker_fields(lines)):
            key = label.casefold()
            val = normalized(value)
            if key in worker_policy:
                if key == "parallel workers" and name == "AGENTS.md":
                    caps.add(val)
                if not val:
                    continue
                worker_policy[key].add(val)
            if key in policies and policies[key] != val:
                add("conflict", relative, f"Conflicting active values for {label}.")
            policies[key] = val
        for match in LINK.finditer(prose):
            link = match[1] or match[2]
            try:
                url = urlsplit(link)
                if url.scheme == "file":
                    raise ValueError
                if url.scheme or url.netloc or not url.path:
                    continue
                dest = (path.parent / unquote(url.path)).resolve()
                if not dest.is_relative_to(root) or not dest.exists():
                    raise ValueError
                if name == "AGENTS.md":
                    linked_records.add(dest)
            except (OSError, RuntimeError, ValueError):
                add("link", relative, f"Missing or outside the project at line {prose.count(chr(10), 0, match.start()) + 1}.")

    for name in RECORDS:
        if name in docs and root / "docs" / "ai" / name not in linked_records:
            warn("routing", "AGENTS.md", f"Check how a new agent will find {name}.")
    workers_disabled = "off" in worker_policy["subagents"]
    if workers_disabled and worker_policy["parallel workers"] - {"off"}:
        add("parallel", "AGENTS.md", "Workers are disabled but parallel assignment is enabled.")
    if len(caps) > 1 or any(re.fullmatch(r"[+-]?[0-9]+", value) and
                           not re.fullmatch(r"[1-9][0-9]*", value) for value in caps):
        add("worker-cap", "AGENTS.md", "Use one positive parallel limit, auto or off. "
            "Record active workers separately from the authorized maximum.")
    elif expect_workers is not None and (caps != {str(expect_workers)} or workers_disabled):
        add("worker-cap", "AGENTS.md", f"Cannot confirm the requested parallel worker limit of {expect_workers}.")
    handoff = docs.get("HANDOFF.md", "")
    if handoff:
        if "ai-project-setup:handoff-v1" in handoff:
            try:
                fields = parse(handoff)
                if fields["done"] == "Initial project notes created.":
                    add("incomplete", "docs/ai/HANDOFF.md", "Checkpoint still describes initial setup.")
            except ValueError:
                add("handoff", "docs/ai/HANDOFF.md", "Incomplete or edited managed fields.")
        else:
            warn("custom", "docs/ai/HANDOFF.md", "Verify the custom handoff manually.")
    if "Setup is in progress." in docs.get("WORK.md", ""):
        add("incomplete", "docs/ai/WORK.md", "Setup is still marked in progress.")

    record = "docs/ai/TOOLS.md"

    # "Historical footage ingestion" can be live work. Only an explicit
    # Archive section retires capability rows from readiness checks.
    def tool_archive(label):
        return normalized(label.rstrip("# \t")) == "archive"

    rows = list(archive_lines(scan_lines(docs.get("TOOLS.md", "")), tool_archive))
    text = "\n".join("" if old else row.policy for row, old, _ in rows)
    today = date.today()

    def check_age(values, label):
        if not values:
            warn("freshness", record, f"{label} has no check date.")
            return
        try:
            dates = [date.fromisoformat(value) for value in values]
        except ValueError:
            warn("date", record, f"{label} has an invalid calendar date.")
            return
        if max(dates) > today or (today - max(dates)).days > max_age:
            warn("freshness", record, f"{label} is future-dated or older than the review window.")

    if "No checks recorded yet." in text:
        add("incomplete", record, "No tool checks recorded.")
    # Older records may declare one shared check date above the capability table.
    shared = []
    standard_table = False
    for number, line in enumerate(text.splitlines(), 1):
        if "|" not in line:
            standard_table = False
            if not tools:
                shared.extend(DATES.findall(line))
            continue
        raw = line.strip().strip("|").split("|")
        cells = [normalized(c) for c in raw]
        if cells[:3] == ["capability and purpose", "required or optional", "status"]:
            standard_table = True
            continue
        if (len(cells) < 3 or cells[1] not in ("required", "optional")
                or (standard_table and cells[1] == "optional" and not cells[2])):
            if standard_table and not all(re.fullmatch(r":?-+:?", c) for c in cells):
                label = raw[0].strip() or "unnamed capability"
                warn("tool-format", record, f"Unchecked row for {label} at line {number}. "
                     "Use Required or Optional, then a status. Put conditions in the evidence.")
            continue
        name, need, status = cells[:3]
        dates = DATES.findall(raw[3]) if len(raw) > 3 else []
        check_age(dates or (shared if len(set(shared)) == 1 else []),
                  f"{raw[0].strip()} (line {number})")
        if name in tools and tools[name] != (need, status):
            add("conflict", record, f"Multiple active results for {name}.")
        tools[name] = (need, status)
        if need == "required" and status != "verified":
            code = "blocked" if status == "blocked" else "unverified"
            label = raw[0].strip()
            detail = f"{label} — {status or 'unverified'}. See line {number} for evidence and next steps."
            add(code, record, detail)
        elif status in ("blocked", "unused", "deprecated"):
            warn("optional", record, f"Review optional capability: {name}.")

    if "TOOLS.md" in docs and not tools:
        if any(old and "|" in row.policy for row, old, _ in rows):
            warn("tool-format", record, "No active tool rows found outside the Archive section.")
        else:
            check_age(DATES.findall(text), "Tool evidence")

    for observation in observations:
        name = normalized(observation["name"])
        need, old = tools.get(name, ("optional", None))
        status = observation["status"]
        if not observation["needed"]:
            warn("unused", record, f"Review whether to retain {name}.")
        elif status != "verified" and (observation["required"] or need == "required"):
            add("connection", record, f"Live evidence cannot confirm required capability: {name}.")
        elif status != old:
            warn("drift", record, f"Update the recorded status for {name}.")
    if observations:
        observed = {normalized(row["name"]) for row in observations}
        for name in sorted(tools.keys() - observed):
            warn("coverage", record, f"Missing live observation for {name}.")

    if "project profiles" in policies:
        saved = {part.strip() for part in policies["project profiles"].split(",")}
        detected = inspect_project(root)
        for row in detected["profiles"]:
            if row["name"] not in saved:
                warn("stack", "docs/ai/PROJECT.md", f"Check newly detected profile {row['name']}.")
        for message in detected["warnings"]:
            warn("manifest", "docs/ai/PROJECT.md", message)

    if resume_budget is not None:
        try:
            strict_resume(root, resume_budget)
        except ValueError as error:
            warn("resume-budget", "docs/ai/HANDOFF.md", str(error))
    if memory:
        audit_memory(root, add, warn, environment, overrides)

    report = {"supplied_observations": len(observations), "findings": findings}
    if host:
        check = instruction_check(root, host, autoload)
        report["instructions"] = check
        if autoload != "verified":
            paths = ", ".join(check["check_paths"])
            message = "Host missed AGENTS.md." if autoload == "missed" else "Automatic loading is unverified."
            warn("autoload", "AGENTS.md", " ".join(filter(None, (
                message, f"Inspect {paths}." if paths else "", check["advice"],
                "Explicitly read AGENTS.md before resuming."))))
    blocked = any(row["level"] == "error" for row in findings)
    report["status"] = "blocked" if blocked else ("review" if findings else "pass")
    return report


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--max-age-days", type=int, default=30)
    parser.add_argument("--probes", type=Path)
    parser.add_argument("--host", choices=HOSTS, help="review project instruction discovery")
    parser.add_argument("--autoload", choices=("unknown", "missed", "verified"),
                        help="supply a fresh session observation for --host")
    parser.add_argument("--memory", action="store_true", help="inspect optional task and evidence records")
    parser.add_argument("--expect-workers", type=positive_words, help="verify the requested numeric worker limit")
    parser.add_argument("--resume-budget", type=positive_words, help="check a complete managed resume fits")
    parser.add_argument("--environment", help="fallback environment for memory checks")
    parser.add_argument("--check-environment", action="append", metavar="CHECK=LABEL")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.max_age_days < 0 or not args.root.is_dir():
        parser.error("provide a project directory and a nonnegative review window")
    if args.autoload and not args.host:
        parser.error("--autoload requires --host")
    if (args.check_environment or args.environment) and not args.memory:
        parser.error("environment labels require --memory")
    try:
        from verification import environments
        report = assess(args.root.resolve(), args.max_age_days, probes(args.probes),
                        args.host, args.autoload or "unknown", args.memory, args.environment,
                        environments(args.check_environment), args.resume_budget, args.expect_workers)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"# Project audit — {report['status']}")
        print(f"\nLive observations supplied by the host — {report['supplied_observations']}")
        if args.host:
            print(f"Instruction autoload ({args.host}) — {report['instructions']['autoload']}")
        for row in report["findings"]:
            print(f"- {row['level']} · {row['path']} · {row['message']}")
    return {"pass": 0, "review": 1, "blocked": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
