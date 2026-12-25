#!/usr/bin/env python3
"""Create or validate a private preferences file before project setup."""

import argparse
import json
import os
from pathlib import Path
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output


DEFAULTS = {
    "project_language": "English",
    "mode": "balanced", "max_retries": 1, "order": [],
    "chat": "Match the owner's language", "agents": "adaptive", "parallel": "auto",
    "external": "none", "browser": "auto", "tools": "setup", "context_words": 600, "worktrees": "auto",
}

OPTIONS = {
    "mode": ("economy", "balanced", "quality", "custom"),
    "agents": ("adaptive", "same", "off"),
    "worktrees": ("auto", "off", "required"),
    "tools": ("setup", "audit", "offline"),
}

# Applied during this session without copying personal routes into a shared project.
LOCAL = {
    "chat": "Use the owner's local preference or match their language",
    "browser": "Use the owner's local preference or auto",
    "external": "Only routes explicitly authorized in the current session, otherwise none",
}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key in settings")
        result[key] = value
    return result


def selected_path(explicit=None):
    """Use a named path or a user-controlled absolute environment path, never a project search."""
    if explicit is not None:
        return Path(explicit).expanduser()
    value = os.environ.get("AI_PROJECT_SETTINGS")
    if not value:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ValueError("AI_PROJECT_SETTINGS needs an absolute path")
    return path


def read_settings(path):
    if not path:
        return {}
    values = json.loads(Path(path).expanduser().read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(values, dict) or values.keys() - DEFAULTS.keys():
        raise ValueError("expected an object with supported preference keys only")
    for key, value in values.items():
        if key == "order":
            valid = (isinstance(value, list) and all(isinstance(item, str) and item.strip()
                     and item.splitlines() == [item] for item in value) and len(set(value)) == len(value))
        elif key == "max_retries":
            valid = type(value) is int and value >= 0
        elif key == "context_words":
            valid = type(value) is int and value > 0
        elif key == "parallel":
            valid = value in ("auto", "off") or (type(value) is int and value > 0)
        elif key in OPTIONS:
            valid = value in OPTIONS[key]
        else:
            valid = isinstance(value, str) and value.strip() and value.splitlines() == [value]
        if not valid:
            raise ValueError(f"invalid preference for {key}")
    return values


def resolve(personal, overrides, *, shared=False):
    values = {**DEFAULTS, **personal, **overrides}
    if shared:
        for key in (LOCAL.keys() & personal.keys()) - overrides.keys():
            if values[key] not in ("none", DEFAULTS[key]):
                values[key] = LOCAL[key]
    if values["agents"] != "adaptive":
        if overrides.get("external", "none") != "none":
            raise ValueError("only adaptive agents can use an external route")
        values["external"] = "none"
    if values["agents"] == "off":
        values["parallel"] = "off"
        values["worktrees"] = "off"
    return values


def initialize(path, preset):
    filename = "settings.tr-firefox-neon.json" if preset else "settings.example.json"
    values = read_settings(Path(__file__).resolve().parents[1] / "assets" / filename)
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Exclusive creation protects existing choices, including dangling links.
    with open(path, "x", encoding="utf-8",
              opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
        json.dump(values, file, ensure_ascii=False, indent=2)
        file.write("\n")


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--init", type=Path, help="create a new local JSON file without replacing one")
    source.add_argument("--settings", type=Path, help="use this file instead of AI_PROJECT_SETTINGS")
    parser.add_argument("--preset", choices=("tr-firefox-neon",), help="optional example for --init")
    parser.add_argument("--check", action="store_true", help="validate without printing private values")
    args = parser.parse_args()
    if args.preset and not args.init:
        parser.error("--preset requires --init")
    if args.check and args.init:
        parser.error("--check cannot be combined with --init")
    try:
        if args.init:
            initialize(args.init, args.preset)
            print("Created local preferences. Review them before setup.")
            return
        path = selected_path(args.settings)
        if args.check and not path:
            parser.error("select a settings file with --settings or AI_PROJECT_SETTINGS")
        values = read_settings(path)
        if args.check:
            if (values.get("mode") == "custom" and values.get("agents") != "off"
                    and not values.get("order")):
                parser.error("custom mode requires a nonempty order")
            print("Settings are valid.")
        else:
            print(json.dumps(values, ensure_ascii=False))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
