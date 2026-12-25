#!/usr/bin/env python3
"""Preview or create isolated Git worktrees for agent tasks."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

# A project-local installation must not dirty its own working tree.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from portable import configure_output


SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def git(root, env, *arguments):
    result = subprocess.run(
        ["git", *arguments], cwd=root, env=env, capture_output=True,
    )
    if result.returncode:
        detail = os.fsdecode(result.stderr).strip()
        raise ValueError(f"git {arguments[0]} failed: {detail or result.returncode}")
    return os.fsdecode(result.stdout)


def repository(root):
    root = root.resolve(strict=True)
    # Git hooks and aliases can leave repository selection variables in the environment.
    local_variables = git(root, None, "rev-parse", "--local-env-vars").splitlines()
    env = os.environ.copy()
    for name in local_variables:
        env.pop(name, None)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    top_level = git(root, env, "rev-parse", "--show-toplevel").removesuffix("\n")
    if Path(top_level).resolve() != root:
        raise ValueError(f"expected the repository root at {top_level}")
    try:
        head = git(root, env, "rev-parse", "--verify", "HEAD^{commit}").strip()
    except ValueError as error:
        raise ValueError(f"expected an existing HEAD commit: {error}") from error
    return root, env, head


def plan_worktrees(root, env, tasks):
    ignore_case = git(
        root, env, "config", "--type=bool", "--default=false", "core.ignoreCase",
    ).strip()
    normalize_ref = str.casefold if ignore_case == "true" else str
    branch_refs = git(root, env, "for-each-ref", "--format=%(refname)", "refs/heads")
    refs = {normalize_ref(ref) for ref in branch_refs.splitlines()}
    registered = set()
    for field in git(root, env, "worktree", "list", "--porcelain", "-z").split("\0"):
        if field.startswith("worktree "):
            registered.add(Path(field.removeprefix("worktree ")).resolve())
        if field.startswith("branch "):
            refs.add(normalize_ref(field.removeprefix("branch ")))

    plan = []
    for task in tasks:
        branch = f"agent/{task}"
        ref = f"refs/heads/{branch}"
        if any(existing == ref or existing.startswith(ref + "/")
               or ref.startswith(existing + "/") for existing in refs):
            raise ValueError(f"branch collision for {branch}")
        path = root.with_name(f"{root.name}-agent-{task}")
        if path in registered:
            raise ValueError(f"worktree path is already registered: {path}")
        try:
            path.lstat()
        except FileNotFoundError:
            pass
        else:
            raise ValueError(f"worktree path already exists: {path}")
        plan.append((branch, path))
    return plan


def main():
    configure_output()
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", type=Path, help="exact root of the source Git worktree")
    parser.add_argument("--task", action="append", required=True, metavar="SLUG")
    parser.add_argument("--write", action="store_true", help="create the planned worktrees")
    args = parser.parse_args()
    for task in args.task:
        if SLUG.fullmatch(task) is None:
            parser.error(f"invalid task slug {task!r}, use lowercase letters and digits separated by single hyphens")
    if len(set(args.task)) != len(args.task):
        parser.error("duplicate task slug")

    try:
        root, env, head = repository(args.root)
        plan = plan_worktrees(root, env, args.task)
        if args.write and git(root, env, "status", "--porcelain=v1", "-z",
                              "--untracked-files=all", "--ignore-submodules=none"):
            raise ValueError("source working tree is dirty, including untracked files")
    except (OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    except KeyboardInterrupt:
        parser.exit(130, "Worktree planning interrupted.\n")

    print(f"Frozen HEAD: {head}", flush=True)
    for branch, path in plan:
        print(f"{branch}\t{path}", flush=True)
    if not args.write:
        return

    for branch, path in plan:
        try:
            # Reserve the path so Git cannot adopt an empty directory created after preflight.
            path.mkdir()
            git(root, env, "worktree", "add", "-b", branch, "--", str(path), head)
        except (OSError, ValueError, KeyboardInterrupt) as error:
            detail = "interrupted" if isinstance(error, KeyboardInterrupt) else str(error)
            parser.exit(130 if isinstance(error, KeyboardInterrupt) else 1,
                        f"Creation stopped at {branch} ({path}): {detail}. "
                        "Inspect existing worktrees, branches and destination directories before retrying.\n")
        print(f"Created {branch} at {path}", flush=True)


if __name__ == "__main__":
    main()
