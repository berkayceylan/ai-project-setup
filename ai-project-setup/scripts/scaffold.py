#!/usr/bin/env python3
"""Preview or create the project orientation files."""

import argparse
import os
from pathlib import Path
from string import Template
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from profiles import NON_CODE, PROFILES, workflow
from settings import read_settings, resolve, selected_path
from task_records import read_record


DESTINATIONS = (
    Path("AGENTS.md"),
    Path("docs/ai/PROJECT.md"),
    Path("docs/ai/WORK.md"),
    Path("docs/ai/HANDOFF.md"),
    Path("docs/ai/TOOLS.md"),
)


def single_line(value):
    """Accept a nonempty value occupying a single line."""
    if not value.strip() or value.splitlines() != [value]:
        raise argparse.ArgumentTypeError("expected nonempty single-line text")
    return value.strip()


def parallel_limit(value):
    if value in ("auto", "off"):
        return value
    if not value.isascii() or not value.isdecimal() or not value.strip("0"):
        raise argparse.ArgumentTypeError("expected auto, off, or a positive integer")
    return value


def choice(value):
    key, separator, text = value.partition("=")
    if not separator or not key.strip() or not text.strip():
        raise argparse.ArgumentTypeError("expected KEY=VALUE with a nonempty key and value")
    return single_line(key), single_line(text)


def preflight(root):
    for relative in DESTINATIONS:
        target = root / relative
        for parent in reversed(relative.parents):
            directory = root / parent
            if linked(directory):
                raise ValueError(f"symlink in destination path: {directory}")
            if directory.exists() and not directory.is_dir():
                raise ValueError(f"destination parent is not a directory: {directory}")
        if linked(target):
            raise ValueError(f"symlink in destination path: {target}")
        if target.exists():
            raise ValueError(f"destination already exists: {target}")


def create_documents(root, rendered):
    """Roll back only unchanged files created by this invocation on a write failure."""
    created = []
    for directory in {path.parent for path in rendered}:
        (root / directory).mkdir(parents=True, exist_ok=True)
    preflight(root)
    try:
        # Publish the entry point last so readers see its targets first.
        for relative in sorted(rendered, key=lambda p: p == Path("AGENTS.md")):
            target = root / relative
            data = rendered[relative].encode("utf-8")
            with target.open("xb") as file:
                identity = os.fstat(file.fileno())
                created.append((target, identity, data))
                file.write(data)
            saved, current = read_record(target)
            if not os.path.samestat(identity, current) or saved != data:
                raise OSError(f"saved content differs, inspect before retrying: {relative}")
    except (OSError, ValueError, KeyboardInterrupt):
        for target, original, data in reversed(created):
            try:
                if not os.path.samestat(target.lstat(), original):
                    continue
                saved, current = read_record(target)
                if os.path.samestat(current, original) and saved == data:
                    target.unlink()
            except (OSError, ValueError):
                # A concurrent change or cleanup failure needs manual reconciliation.
                continue
        raise


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path, help="existing project directory")
    parser.add_argument("--goal", required=True, type=single_line)
    parser.add_argument("--settings", type=Path, help="local JSON defaults")
    parser.add_argument("--chat", type=single_line)
    parser.add_argument("--project-language", type=single_line)
    parser.add_argument("--agents", choices=("adaptive", "same", "off"))
    parser.add_argument("--parallel", type=parallel_limit, metavar="auto|off|N")
    parser.add_argument("--external", type=single_line, help="allowed route in adaptive mode")
    parser.add_argument("--browser", type=single_line)
    parser.add_argument("--tools", choices=("setup", "audit", "offline"),
                        help="record the mode for the agent, without changing any tools")
    parser.add_argument("--mode", choices=("economy", "balanced", "quality", "custom"))
    parser.add_argument("--max-retries", type=int)
    parser.add_argument("--worktrees", choices=("auto", "off", "required"))
    parser.add_argument("--profile", action="append", choices=PROFILES, default=[])
    parser.add_argument("--choice", action="append", type=choice, default=[], metavar="KEY=VALUE")
    parser.add_argument("--write", action="store_true", help="create files instead of previewing")
    args = parser.parse_args()

    if not args.root.is_dir():
        parser.error(f"project root is not an existing directory: {args.root}")
    choices = {}
    for key, value in args.choice:
        if key in choices:
            parser.error(f"duplicate choice: {key}")
        choices[key] = value

    field_names = ("goal", "chat", "project_language", "agents", "parallel", "external", "browser", "tools", "worktrees",
                   "mode", "max_retries")
    overrides = {name: getattr(args, name) for name in field_names if getattr(args, name) is not None}
    try:
        fields = resolve(read_settings(selected_path(args.settings)), overrides, shared=True)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    fields["order_note"] = ""
    if fields["mode"] == "custom" and fields["agents"] != "off":
        if not fields["order"]:
            parser.error("custom mode requires an ordered list of worker IDs in --settings")
        fields["order_note"] = (
            "\n- Model order — Use the owner's local settings file. "
            "If unavailable, resolve the order with the owner before dispatch."
        )
    if fields["max_retries"] < 0:
        parser.error("--max-retries must be nonnegative")
    fields["profiles"] = ", ".join(dict.fromkeys(args.profile)) or "general"
    fields["choices"] = "\n".join(f"- {key} — {value}" for key, value in choices.items())
    if not choices:
        fields["choices"] = "No additional constraints."

    assets = Path(__file__).resolve().parents[1] / "assets"
    try:
        if args.write:
            preflight(args.root)
        if fields["agents"] == "off":
            fields["delegation"] = "Subagents — off\n\nWork directly without delegation or parallel workers."
        else:
            workers = (assets / "DELEGATION.md.tmpl").read_text(encoding="utf-8")
            fields["delegation"] = Template(workers).substitute(fields).strip()
        rendered = {
            relative: Template((assets / f"{relative.name}.tmpl").read_text(encoding="utf-8"))
            .substitute(fields)
            for relative in DESTINATIONS
        }
        guidance = [workflow(name) for name in dict.fromkeys(args.profile) if name in NON_CODE]
        if guidance:
            rendered[Path("docs/ai/PROJECT.md")] += "\n## Workflow checks\n\n" + "".join(
                f"- **{item['name']}** — Locate the {item['source']}. {item['check']} {item['gate']}\n"
                for item in guidance
            )
        if args.write:
            create_documents(args.root, rendered)
            for relative in rendered:
                print(f"Created {relative.as_posix()}")
        else:
            for relative, content in rendered.items():
                print(f"--- {relative.as_posix()} ---")
                print(content, end="\n" if content.endswith("\n") else "\n\n")
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
