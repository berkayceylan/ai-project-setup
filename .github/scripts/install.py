#!/usr/bin/env python3
"""Verify distribution channels against the tested standalone skill ZIP."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from urllib.request import urlopen
import zipfile


SKILL = "ai-project-setup"
REPO = f"berkayceylan/{SKILL}"
RELEASE_URL = f"https://github.com/{REPO}/releases/latest/download/{SKILL}.zip"
NPX_PACKAGE = "skills@1.12.2"
PROJECT_INSTALL = Path(".agents", "skills", SKILL)
SMOKE_GOAL = "Verify the installed skill."
TRANSFER_CHUNK = 1024 * 1024
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def command(args, cwd, env, timeout=120):
    result = subprocess.run(
        args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        encoding="utf-8", errors="replace", timeout=timeout,
    )
    if result.returncode:
        output = " ".join(ANSI.sub("", result.stdout).split())
        token = env.get("GH_TOKEN")
        if token:
            output = output.replace(token, "[redacted]")
        raise ValueError(f"{Path(args[0]).name} exited {result.returncode}: {output[-600:]}")
    return result.stdout


def isolated_environment(root):
    home = root / "home"
    scratch = root / "tmp"
    home.mkdir()
    scratch.mkdir()
    return {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(home),
        "TMPDIR": str(scratch),
        "CI": "1",
        "NO_COLOR": "1",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GH_PROMPT_DISABLED": "1",
        "DISABLE_TELEMETRY": "1",
        "CODEX_HOME": str(home / ".codex"),
    }


def extract_skill(archive, target):
    with zipfile.ZipFile(archive) as source:
        names = set()
        for info in source.infolist():
            path = info.filename.rstrip("/")
            parts = path.split("/")
            kind = stat.S_IFMT(info.external_attr >> 16)
            if (
                parts[0] != SKILL or any(part in {"", ".", ".."} for part in parts)
                or "\\" in path or path in names
                or kind not in {0, stat.S_IFDIR if info.is_dir() else stat.S_IFREG}
            ):
                raise ValueError(f"unexpected ZIP entry {info.filename!r}")
            names.add(path)
        if f"{SKILL}/SKILL.md" not in names:
            raise ValueError("ZIP has no skill entry point")
        source.extractall(target)
    return target / SKILL


def files_in(root):
    if not root.is_dir():
        raise ValueError(f"missing installed directory {root.name}")
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def skill_header(data):
    newline = b"\r\n" if data.startswith(b"---\r\n") else b"\n"
    marker = b"---" + newline
    opening, delimiter, body = data.partition(newline + marker)
    if not opening.startswith(marker) or not delimiter:
        raise ValueError("SKILL.md has invalid front matter delimiters")

    fields = {}
    section = None
    for line in opening[len(marker):].decode("utf-8").splitlines():
        if not line.strip():
            continue
        key, separator, value = line.strip().partition(":")
        if not separator:
            raise ValueError(f"unsupported SKILL.md front matter line {line!r}")
        if line.startswith(" "):
            if section != "metadata":
                raise ValueError("unsupported nested SKILL.md front matter")
            key = f"metadata.{key}"
        else:
            section = key
            if key == "metadata" and not value.strip():
                continue
        if key in fields:
            raise ValueError(f"duplicate SKILL.md front matter field {key!r}")
        value = value.strip()
        if value.startswith('"'):
            value = json.loads(value)
        elif value.startswith("'") and value.endswith("'"):
            value = value[1:-1].replace("''", "'")
        fields[key] = value
    return fields, body


def verify_gh_header(expected, actual):
    expected_fields, expected_body = skill_header(expected)
    actual_fields, actual_body = skill_header(actual)
    for key in actual_fields.keys() - expected_fields.keys():
        if key == "metadata.local-path" or key.startswith("metadata.github-"):
            del actual_fields[key]
    return actual_fields == expected_fields and actual_body in {
        expected_body, expected_body.removeprefix(b"\n"),
    }


def verify_files(expected, installed, gh=False):
    actual = files_in(installed)
    differences = [
        *(f"missing {name}" for name in sorted(expected.keys() - actual.keys())),
        *(f"extra {name}" for name in sorted(actual.keys() - expected.keys())),
    ]
    for name in sorted(actual.keys() & expected.keys()):
        if actual[name] == expected[name]:
            continue
        if gh and name == "SKILL.md" and verify_gh_header(expected[name], actual[name]):
            continue
        differences.append(f"changed {name}")
    if differences:
        raise ValueError(", ".join(differences))


def smoke_test(installed, project, env):
    project.mkdir()
    python = [sys.executable, "-B", "-S"]
    scripts = installed / "scripts"
    command(
        [*python, scripts / "scaffold.py", project, "--goal", SMOKE_GOAL,
         "--tools", "offline", "--write"], project, env, timeout=30,
    )
    output = command(
        [*python, scripts / "context.py", project, "--task", "resume"],
        project, env, timeout=30,
    )
    if SMOKE_GOAL not in output or "docs/ai/HANDOFF.md" not in output:
        raise ValueError("context did not include the scaffolded project and handoff")


def file_sha256(path):
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(TRANSFER_CHUNK), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def download_verified(candidate, destination):
    size = candidate.stat().st_size
    expected = file_sha256(candidate)
    checksum = hashlib.sha256()
    remaining = size
    with urlopen(RELEASE_URL, timeout=45) as response, destination.open("wb") as archive:
        while remaining:
            chunk = response.read(min(remaining, TRANSFER_CHUNK))
            if not chunk:
                raise ValueError(f"latest GitHub ZIP is smaller than the {size}-byte tested ZIP")
            archive.write(chunk)
            checksum.update(chunk)
            remaining -= len(chunk)
        if response.read(1):
            raise ValueError(f"latest GitHub ZIP is larger than the {size}-byte tested ZIP")
        if checksum.hexdigest() != expected:
            raise ValueError("latest GitHub ZIP digest differs from the tested ZIP")


def verify_channel(channel, root, source, tested_zip, installer, expected, public):
    if channel == "codex" and not public:
        print("codex deferred: the upstream installer requires a GitHub repository", file=sys.stderr)
        return "deferred"

    root.mkdir()
    env = isolated_environment(root)
    project = root / "project"
    project.mkdir()
    installed = project / PROJECT_INSTALL
    if channel == "zip":
        archive = tested_zip
        if public:
            archive = root / f"{SKILL}.zip"
            download_verified(tested_zip, archive)
        installed = extract_skill(archive, project)
    elif channel == "npx":
        command(
            ["npx", "-y", NPX_PACKAGE, "add", REPO if public else source,
             "--skill", SKILL, "-a", "codex", "-y"], project, env,
        )
    elif channel == "gh":
        command(["git", "init", "--quiet"], project, env, timeout=15)
        args = ["gh", "skill", "install", REPO if public else source, SKILL,
                "--agent", "codex", "--scope", "project"]
        if public:
            token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
            if not token:
                raise ValueError("public GitHub CLI verification requires GH_TOKEN")
            env = dict(env, GH_TOKEN=token)
        else:
            args.append("--from-local")
        command(args, project, env)
        env.pop("GH_TOKEN", None)
    elif channel == "codex":
        command(
            [sys.executable, "-B", installer, "--repo", REPO, "--path", SKILL,
             "--method", "git"], project, env,
        )
        installed = Path(env["CODEX_HOME"], "skills", SKILL)

    verify_files(expected, installed, gh=channel == "gh")
    smoke_test(installed, root / "smoke", env)
    return "pass"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("local", "public"))
    parser.add_argument("--zip", required=True, type=Path)
    parser.add_argument("--installer", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    source = Path.cwd()
    archive = args.zip.resolve()
    installer = args.installer.resolve()
    report = {}
    channels = ("zip", "npx", "gh", "codex")

    with tempfile.TemporaryDirectory(prefix="skill-install-") as directory:
        root = Path(directory).resolve()
        try:
            expected = files_in(extract_skill(archive, root / "expected"))
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            report = dict.fromkeys(channels, f"failed: invalid tested ZIP: {exc}")
        else:
            for channel in channels:
                try:
                    report[channel] = verify_channel(
                        channel, root / channel, source, archive, installer, expected,
                        public=args.mode == "public",
                    )
                except (OSError, ValueError, subprocess.TimeoutExpired, zipfile.BadZipFile) as exc:
                    report[channel] = f"failed: {exc}"

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for channel, status in report.items():
        print(f"{channel}: {status}")
    return int(any(status.startswith("failed:") for status in report.values()))


if __name__ == "__main__":
    sys.exit(main())
