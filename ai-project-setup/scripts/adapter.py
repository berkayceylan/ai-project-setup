#!/usr/bin/env python3
"""Preview or create a single optional project instruction import."""

import argparse
from pathlib import Path
import re
import stat

ADAPTERS = {"claude-code": ("CLAUDE.md", "@AGENTS.md\n"),
            "gemini-cli": ("GEMINI.md", "@./AGENTS.md\n")}


def check_regular(path, *, directory=False):
    info = path.lstat()
    if (getattr(info, "st_reparse_tag", 0) or
            not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)):
        raise ValueError(f"expected a plain {'directory' if directory else 'file'} at {path.name}")


def apply(root, host, write):
    filename, content = ADAPTERS[host]
    check_regular(root, directory=True)
    source = root / "AGENTS.md"
    check_regular(source)
    instructions = source.read_text(encoding="utf-8")
    if not instructions.strip():
        raise ValueError("empty AGENTS.md")
    if re.search(r"@(?:\./)?" + re.escape(filename) + r"\b", instructions, re.I):
        raise ValueError("possible import cycle in AGENTS.md")
    target = root / filename
    try:
        check_regular(target)
    except FileNotFoundError:
        pass
    else:
        if target.read_text(encoding="utf-8") == content:
            return f"Already configured: {filename}"
        raise ValueError(f"{filename} already exists. Review the existing instructions manually.")
    if not write:
        return f"Would create {filename}\n{content.rstrip()}"
    # Exclusive creation also protects files or links added after the preview.
    with target.open("x", encoding="utf-8", newline="\n") as file:
        file.write(content)
    return f"Created {filename}. Recheck automatic loading in a fresh session."


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--host", choices=ADAPTERS, required=True)
    parser.add_argument("--write", action="store_true", help="create the selected import")
    args = parser.parse_args()
    try:
        print(apply(args.root, args.host, args.write))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
