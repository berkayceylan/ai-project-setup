#!/usr/bin/env python3
"""Condense an existing check log from stdin. Never run the supplied command."""

import argparse
from collections import deque
import re
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output

DIAGNOSTIC = re.compile(r"\b(?:FAIL(?:ED|URE)?|ERROR|AssertionError)\b", re.I)
OVERLAP = len("AssertionError") + 1


def summarize(stream, limit):
    """Bound memory even for a single long line. Preserve the first diagnostic and tail."""
    tail = deque(maxlen=limit)
    total = 0
    diagnostic = ""
    prefix = ""
    collecting = False
    allowance = limit // 3
    while True:
        line = stream.readline(4096)
        total += len(line)
        tail.extend(line)
        if collecting:
            diagnostic += line[:allowance - len(diagnostic)]
        elif not diagnostic:
            # Keep one preceding character to test the left word boundary.
            # A token ending at a chunk edge needs the next character or EOF.
            region = prefix + line
            match = DIAGNOSTIC.search(region, int(bool(prefix)))
            if match and (not line or match.end() < len(region)):
                diagnostic = region[match.start():match.start() + allowance]
            prefix = "" if line.endswith("\n") else region[-OVERLAP:]
        collecting = bool(diagnostic) and len(diagnostic) < allowance and not diagnostic.endswith("\n")
        if not line:
            break
    diagnostic = diagnostic.strip()
    text = "".join(tail)
    if total > limit and diagnostic and diagnostic not in text:
        text = diagnostic + "\n…\n" + text[-(limit - len(diagnostic) - 3):]
    return total, text


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--command", required=True, help="non-sensitive command label, never executed")
    parser.add_argument("--exit-code", type=int, required=True, help="observed shell status (0 to 255)")
    parser.add_argument("--selected", type=int, help="observed number of selected tests")
    parser.add_argument("--limit", type=int, help="excerpt characters, minimum 96")
    args = parser.parse_args()
    if not 0 <= args.exit_code <= 255 or (args.selected is not None and args.selected < 0):
        parser.error("invalid exit code or selected count")
    if args.limit is not None and args.limit < 96:
        parser.error("excerpt limit must be at least 96")
    if not args.command.strip() or len(args.command.splitlines()) != 1:
        parser.error("use a single-line command label")
    limit = args.limit or (1600 if args.exit_code else 320)
    total, text = summarize(sys.stdin, limit)
    print(f"{args.command} | exit {args.exit_code} | selected "
          f"{args.selected if args.selected is not None else 'unknown'}")
    if args.selected == 0:
        print("Unverified. No tests selected. Check the filter.")
    if total > limit:
        print(f"Excerpt of {total} characters. Inspect omitted output before relying on it.")
    if text:
        print(text.rstrip())
    return args.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
