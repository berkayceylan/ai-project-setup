#!/usr/bin/env python3
"""Suggest stack-specific guides and local probes without executing project code."""

import argparse
import json
from pathlib import Path
import re
import shutil
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from discovery import DEEP_DEPTH, EntryBudget, project_root, skipped, tree_entries
from portable import linked


# Each entry is a public search phrase and a list of candidate executables.
PROFILES = {
    "rust-desktop": ("Rust desktop GUI packaging", ("cargo", "rustc", "rustfmt")),
    "game-development": ("game engine scene tests and export", ("godot", "godot4", "blender")),
    "video-production": ("video rendering and FFmpeg", ("ffmpeg", "ffprobe", "blender")),
    "web-development": ("web browser automation and rendering", ("node", "npm", "firefox", "chromium")),
    "mobile-development": ("mobile simulator UI testing", ("adb", "xcrun", "flutter")),
    "machine-learning": ("machine learning experiment tracking", ("python3", "jupyter")),
}

# These profiles need no executable probes. Marker filenames are hints only.
NON_CODE = {
    "research": ("references.bib", "source register",
                 "Trace each claim to its source and flag uncertain findings.",
                 "Confirm sharing rights before circulating source material."),
    "document-management": ("document-register.csv", "document register",
                            "Verify the current revision, owner and effective date.",
                            "Obtain sign-off before replacing an approved copy."),
    "personal-knowledge": ("knowledge-map.md", "note index",
                           "Follow source links and check for conflicting or outdated notes.",
                           "Keep private notes local unless sharing is authorized."),
    "career-management": ("applications.csv", "opportunity queue",
                          "Check the selected status and review against verified facts.",
                          "Wait for explicit approval before contacting anyone or submitting."),
    "content-production": ("editorial-calendar.csv", "editorial calendar",
                           "Check the draft against the brief, sources and usage rights.",
                           "Confirm editorial approval before publication."),
    "business-operations": ("operations-register.csv", "operations register",
                            "Reconcile the case ID, assignee, deadline and completion evidence.",
                            "Confirm the authorized approver before any external commitment."),
}
PROFILES.update({name: (name.replace("-", " ") + " " + data[1], ()) for name, data in NON_CODE.items()})


def workflow(name):
    _, source, check, gate = NON_CODE[name]
    return {"name": name, "source": source, "check": check, "gate": gate}


MARKERS = {
    **{data[0]: name for name, data in NON_CODE.items()},
    "project.godot": "game-development", "tauri.conf.json": "rust-desktop",
    "AndroidManifest.xml": "mobile-development", "index.html": "web-development",
    "ProjectSettings.asset": "game-development",
}
PACKAGES = {
    "rust-desktop": ("tauri", "iced", "eframe", "slint", "wry", "gtk4"),
    "game-development": ("bevy", "phaser", "godot", "pygame"),
    "video-production": ("remotion", "moviepy", "ffmpeg-python", "fluent-ffmpeg", "ffmpeg-next"),
    "web-development": ("three", "vue", "react-dom", "vite", "next", "svelte", "angular", "astro"),
    "mobile-development": ("flutter", "react-native", "expo"),
    "machine-learning": ("torch", "tensorflow", "scikit-learn", "transformers", "jax", "keras"),
}


def candidates(root):
    # Bounded by common project roots. Do not traverse vendor trees or the whole repository.
    yield root
    for base in ("app/src/main", "android/app/src/main"):
        path = root
        for part in base.split("/"):
            path = path / part
            if linked(path) or not path.is_dir():
                break
        else:
            yield path
    for name in ("src-tauri", "web", "frontend", "backend", "mobile", "app", "android",
                 "ios", "game", "ProjectSettings", "apps", "packages"):
        path = root / name
        if not linked(path) and path.is_dir():
            yield path
            if name in ("apps", "packages"):
                for child in sorted(path.iterdir()):
                    if not skipped(child.name) and not linked(child) and child.is_dir():
                        yield child


class ManifestTooLarge(ValueError):
    pass


def dependencies(path, byte_limit=512_000):
    with path.open("rb") as stream:
        data = stream.read(byte_limit + 1)
    if len(data) > byte_limit:
        raise ManifestTooLarge(f"manifest exceeds {byte_limit:,} bytes")
    content = data.decode("utf-8")
    if path.name == "package.json":
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("expected a package object")
        groups = [data.get(key, {}) for key in ("dependencies", "devDependencies", "peerDependencies")]
        if not all(isinstance(group, dict) for group in groups):
            raise ValueError("invalid dependency group")
        return set().union(*groups)
    content = re.sub(r"(?m)#.*$", "", content)
    return set(re.findall(r"[\w-]+", content.lower()))


def common_entries(root):
    for directory in candidates(root):
        for path in directory.iterdir():
            if skipped(path.name) or linked(path):
                continue
            if path.is_dir():
                yield path, True
            elif path.is_file():
                yield path, False


def detect(root, evidence, warnings, deep=False):
    budget = EntryBudget(deep)
    scan_warnings = set()
    entries = (tree_entries(root, budget, DEEP_DEPTH, scan_warnings) if deep
               else common_entries(root))
    byte_limit = 2_048_000 if deep else 512_000
    for path, is_dir in entries:
        label = path.relative_to(root).as_posix()
        if is_dir:
            if path.suffix in (".xcodeproj", ".xcworkspace"):
                evidence["mobile-development"].append(label)
            continue
        if path.name in MARKERS:
            evidence[MARKERS[path.name]].append(label)
        if path.suffix == ".blend":
            evidence["video-production"].append(label)
        if path.suffix == ".uproject":
            evidence["game-development"].append(label)
        if path.name not in ("package.json", "Cargo.toml", "requirements.txt",
                             "pyproject.toml", "pubspec.yaml"):
            continue
        try:
            packages = dependencies(path, byte_limit)
        except ManifestTooLarge as error:
            warnings.append(f"Could not inspect {label}: {error}. Check the manifest manually.")
            continue
        except (OSError, ValueError, RecursionError):
            warnings.append(f"Could not inspect {label}. Check the manifest manually.")
            continue
        for profile, signals in PACKAGES.items():
            matches = sorted(packages.intersection(signals))
            if matches:
                evidence[profile].append(f"{label} ({', '.join(matches)})")
    if budget.partial:
        scan_warnings.add("Entry limit reached.")
    warnings.extend(sorted(scan_warnings))


def inspect_project(root, selected=(), only=False, *, deep=False):
    evidence = {key: [] for key in PROFILES}
    warnings = []
    if not only:
        detect(project_root(root), evidence, warnings, deep)
    for name in dict.fromkeys(selected):
        evidence[name].append("explicit selection")
    profiles = []
    for name, sources in evidence.items():
        if not sources:
            continue
        phrase, tools = PROFILES[name]
        profiles.append({
            "name": name,
            "evidence": sorted(sources),
            "guide": "references/profiles/non-code.md" if name in NON_CODE else f"references/profiles/{name}.md",
            **({"workflow": workflow(name)} if name in NON_CODE else {}),
            "tools": {tool: "detected" if shutil.which(tool) else "missing" for tool in tools},
            "queries": [f"{phrase} {kind}" for kind in ("MCP server", "agent skill", "plugin")],
        })
    return {"profiles": profiles, "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path)
    parser.add_argument("--profile", action="append", choices=PROFILES, default=[])
    parser.add_argument("--only", action="store_true", help="skip automatic detection")
    parser.add_argument("--deep", action="store_true", help="scan more directories and larger manifests")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error("expected a project directory")
    if args.only and args.deep:
        parser.error("--deep requires automatic detection")
    try:
        print(json.dumps(inspect_project(args.root, args.profile, args.only, deep=args.deep), indent=2))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
