#!/usr/bin/env python3
"""Preview or checkpoint a short, portable session handoff."""

import argparse
import hashlib
import os
from pathlib import Path
import stat
import tempfile
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked


LABELS = {
    "done": "Last completed", "pending": "Pending", "failed": "Failed attempts",
    "issues": "Known issues", "changed": "Changed paths", "next": "Next action",
    "verify": "Verification",
}
HEADER = "# Session handoff\n<!-- ai-project-setup:handoff-v1 -->\n\n"


def render(values):
    lines = []
    for key, label in LABELS.items():
        value = values[key].strip()
        if not value or len(value.splitlines()) != 1:
            raise ValueError(f"--{key} needs a nonempty single-line value")
        lines.append(f"- **{label}** — {value}\n")
    return HEADER + "".join(lines)


def parse(text):
    """Recognize only complete records owned by this writer."""
    text = text.replace("\r\n", "\n")
    lines = text.removeprefix(HEADER).splitlines()
    fields = {}
    for (key, label), line in zip(LABELS.items(), lines):
        fields[key] = line.removeprefix(f"- **{label}** — ")
    if len(fields) != len(LABELS) or render(fields) != text:
        raise ValueError("unrecognized handoff format, merge the existing notes manually")
    return fields


def checkpoint(root, text):
    directory = root / "docs" / "ai"
    target = directory / "HANDOFF.md"
    archive = directory / "archive"
    for path in (root, root / "docs", directory, target, archive):
        if linked(path):
            raise ValueError(f"refusing symlink at {path}")
    directory.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    if not target.exists():
        with target.open("xb") as file:
            file.write(data)
        return "Created handoff"
    with target.open("rb") as file:
        previous = file.read()
        mode = stat.S_IMODE(os.fstat(file.fileno()).st_mode) & 0o777
    if data == previous:
        return "Handoff unchanged"
    parse(previous.decode("utf-8"))
    archive.mkdir(exist_ok=True)
    snapshot = archive / ("handoff-" + hashlib.sha256(previous).hexdigest()[:16] + ".md")
    if linked(snapshot):
        raise ValueError("refusing symlink in archive")
    if snapshot.exists():
        if snapshot.read_bytes() != previous:
            raise ValueError("archive collision, leaving current handoff intact")
    else:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        descriptor = os.open(snapshot, flags, mode & 0o666)
        try:
            with os.fdopen(descriptor, "wb") as file:
                file.write(previous)
        except BaseException:
            snapshot.unlink(missing_ok=True)
            raise
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
        if (linked(target) or target.read_bytes() != previous
                or target.stat().st_mode & 0o777 != mode):
            raise ValueError("handoff changed during update, review before retrying")
        temporary.chmod(mode)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return f"Updated handoff, archived previous record in archive/{snapshot.name}"


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    for key, label in LABELS.items():
        parser.add_argument("--" + key, required=True, help=label)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error("expected a project directory")
    try:
        text = render(vars(args))
        print(checkpoint(args.root, text) if args.write else text, end="\n" if args.write else "")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
