#!/usr/bin/env python3
"""Preview, apply or verify a reviewed UTF-8 file without shell interpolation."""

import argparse
import ntpath
from pathlib import Path, PureWindowsPath
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output, linked
from task_records import REVISION, check_directory, locked, read_record, revision, write_record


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


def check_text(candidate):
    if not candidate.decode("utf-8-sig").strip() or b"\0" in candidate:
        raise ValueError("refusing empty or binary input")


def apply(root, name, candidate, expected, digest):
    check_text(candidate)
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
        verify(path, digest)
    return "saved"


def verify(path, digest, previous=None):
    """Prove the saved revision. Optional change evidence uses the pre-edit revision."""
    current, data, _ = snapshot(path)
    if data is None or current != digest:
        raise ValueError("saved bytes differ, inspect the target before retrying")
    check_text(data)
    if current == previous:
        raise ValueError("target unchanged, cannot confirm a change")
    return current


def failure_state(root, name, previous, digest):
    """Recheck a failed operation without assuming a write did or did not land."""
    try:
        current, data, _ = snapshot(destination(root, name))
    except (OSError, ValueError):
        return "destination could not be verified"
    if data is None:
        return "destination absent" if previous in (None, "new") else "destination missing"
    if not data.decode("utf-8-sig").strip():
        return "destination empty"
    if current == previous:
        return "destination matches the pre-edit revision"
    if current == digest:
        return "destination matches reviewed bytes, inspect before retrying"
    return "unexpected destination content, preserve and inspect before retrying"


def staged(root, name, stage):
    target = destination(root, name)
    source = destination(root, stage)
    if linked(target):
        raise ValueError("refusing a linked target")
    digest, data, _ = snapshot(source)
    if data is None or (target.exists() and source.samefile(target)):
        raise ValueError("use a separate existing staged file")
    check_text(data)
    return digest, data


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("path", help="relative path with forward slashes")
    parser.add_argument("--expect", help="previous SHA-256 or new")
    parser.add_argument("--sha256", help="reviewed replacement SHA-256")
    parser.add_argument("--staged", help="separate reviewed file under the same root, instead of stdin")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true", help="check the saved digest without writing")
    args = parser.parse_args()
    if args.expect is not None and args.expect != "new" and not REVISION.fullmatch(args.expect):
        parser.error("--expect requires the previous SHA-256 or new")
    if args.verify and args.staged is not None:
        parser.error("--verify checks the destination only")
    if args.write or args.verify:
        if not REVISION.fullmatch(args.sha256 or "") or (args.write and not args.expect):
            parser.error("supply --sha256 and, for writes, --expect")
    elif args.expect is not None or args.sha256 is not None:
        parser.error("supply --write or --verify with revision arguments")
    try:
        target = destination(args.root, args.path)
        if args.verify:
            print("verified", verify(target, args.sha256, args.expect))
        elif not args.write:
            current = snapshot(target)[0]
            if args.staged is None:
                print(current)
            else:
                digest, _ = staged(args.root, args.path, args.staged)
                print(f"--expect {current} --sha256 {digest}")
        else:
            candidate = (sys.stdin.buffer.read() if args.staged is None else
                         staged(args.root, args.path, args.staged)[1])
            result = apply(args.root, args.path, candidate, args.expect, args.sha256)
            print(result, args.sha256)
    except (OSError, ValueError) as error:
        if args.write or args.verify:
            parser.error(f"{error}. {failure_state(args.root, args.path, args.expect, args.sha256)}")
        parser.error(str(error))


if __name__ == "__main__":
    main()
