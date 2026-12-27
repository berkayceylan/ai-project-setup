# Parallel tasks and Git isolation

Use this module only when there is useful independent work and workers are allowed. The lead owns the plan, integration and progress records. For one small task work directly. Parallelism off means sequential execution. A worker cap includes reviewers running at the same time.

## Plan

Before dispatch, ensure the worker can verify the applicable exceptions, approval boundaries, input revision and acceptance check. Use a [focused brief](context.md#hand-off-a-named-assignment) if one exists. Provide permitted source excerpts for a limited reader. Keep inaccessible work with the lead. On changed instructions or inputs, refresh only the affected assignments and recheck returned evidence.

Define shared contracts first. Record a named owner or unassigned status, inputs, write boundaries, prerequisites and an acceptance check in WORK.md. For complex plans put a JSON array in a temporary file and run [the planner](../scripts/parallel.py).

```json
[
  {"id":"viewer","writes":["src/viewer"],"after":[],"check":"Open a sample model"},
  {"id":"metadata","writes":["src/metadata"],"after":[],"check":"Parse a fixture"},
  {"id":"integration","writes":["src/main.ts"],"after":["viewer","metadata"],"check":"Run the combined suite"}
]
```

```sh
python3 "$SKILL_DIR/scripts/parallel.py" "$PLAN" --limit 2
```

Use literal project-relative files or directories with forward slashes and no trailing slash. Avoid Windows device names, reserved characters and components ending in a space or period. The planner rejects these on every platform to prevent path collisions. Empty writes mean read-only. The planner serializes overlapping scopes and respects dependencies and the supplied cap. It cannot infer symlink aliases, shared databases, generated files, ports, resource contention or undeclared dependencies. Check those manually. Run only the first ready batch. Release dependent work only after its prerequisites pass and are integrated.

## Isolate

Use `auto` for substantial independent edits in a clean Git project. Use `off` for disjoint edits in a shared tree or serial work. With `required`, report blocked parallel writes if isolation is unavailable. Keep read-only work independent. Obtain authorization for creating sibling directories and local branches when needed.

```sh
python3 "$SKILL_DIR/scripts/worktrees.py" "$PROJECT_ROOT" --task viewer --task metadata
```

Review the [worktree preview](../scripts/worktrees.py), then add `--write` for the approved batch. Give each worker its own working directory and base revision. Only tracked files at that revision are included. Never stash, discard or commit someone else's edits to make the check pass. After a partial failure inspect `git worktree list` and preserve existing work.

## Integrate

Workers return their diff, checks, base and optional authorized local commit. Check the actual edited paths and scope before integrating. Review each change against the common base, then apply approved commits or patches in dependency order. For an authorized clean integration branch, one option is `git merge --no-ff --no-edit agent/viewer`. Inspect conflicts with the responsible worker and rerun combined tests. Do not mark the batch complete on a failed check.

After integration, verify each worktree is clean and its changes retained. Remove only task-owned worktrees when authorized using `git worktree remove PATH`. Keep unmerged branches and dirty trees. Never force cleanup. Record remaining branches or unresolved conflicts in the handoff.
