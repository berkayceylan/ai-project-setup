#!/usr/bin/env python3
"""Preview or commit one reviewed UTF-8 file from literal stdin."""

import argparse
import ntpath
from pathlib import Path, PureWindowsPath
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from task_records import check_directory, locked, read_record, revision, write_record


def reserved(part):
    if any(ord(c) < 32 or c in '<>"|?*' for c in part):
        return True
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(part)
    return PureWindowsPath(part).is_reserved()


def destination(root, name):
    """Only existing, unlinked directories beneath the selected project."""
    check_directory(root)
    win = PureWindowsPath(name)
    if (not name or win.anchor or "\\" in name or ":" in name or
            any(part in {"", ".", ".."} or part.rstrip(" .") != part
                or part.casefold() == ".git" or reserved(part)
                for part in name.split("/"))):
        raise ValueError("use a portable project-relative file path")
    path = root
    for part in name.split("/")[:-1]:
        path /= part
        check_directory(path)
    return path / name.split("/")[-1]


def snapshot(path):
    if linked(path):
        raise ValueError("refusing a linked target")
    try:
        data, info = read_record(path)
    except FileNotFoundError:
        return "new", None, None
    if info.st_nlink != 1:
        raise ValueError("refusing a multiply linked target")
    data.decode("utf-8")
    if b"\0" in data:
        raise ValueError("refusing binary content")
    return revision(data), data, info


def apply(root, name, candidate, expected, digest):
    if not candidate.decode("utf-8-sig").strip() or b"\0" in candidate:
        raise ValueError("refusing empty or binary input")
    if revision(candidate) != digest:
        raise ValueError("input differs from the reviewed content")
    path = destination(root, name)
    with locked(path.parent, "safe-edit"):
        current, previous, info = snapshot(path)
        if current != expected:
            raise ValueError("target changed, review before retrying")
        if candidate == previous:
            return "unchanged"
        write_record(path, candidate, previous, info, verify_stage=True)
        if snapshot(path)[1] != candidate:
            raise ValueError("saved bytes differ, inspect the target before retrying")
    return "saved"


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("path", help="relative path with forward slashes")
    parser.add_argument("--expect", help="previous SHA-256 or new")
    parser.add_argument("--sha256", help="reviewed replacement SHA-256")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.write != bool(args.expect and args.sha256) or (
            not args.write and (args.expect is not None or args.sha256 is not None)):
        parser.error("supply --write, --expect and --sha256 together")
    try:
        if not args.write:
            print(snapshot(destination(args.root, args.path))[0])
        else:
            result = apply(args.root, args.path, sys.stdin.buffer.read(), args.expect, args.sha256)
            print(result, args.sha256)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
