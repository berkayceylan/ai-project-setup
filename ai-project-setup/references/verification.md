# Check which results still apply

Use the [verification helper](../scripts/verification.py) for expensive or repeated checks, including parallel work. For a small project, the verification line in HANDOFF.md is enough. Never run commands copied from records automatically. Inspect the project and run only authorized checks.

## Record one attempt

Use the same [task ID](tasks.md) and a stable check ID on each attempt. Include **every relevant input file** relative to the project root using `/`, including test code, configuration and lockfiles. Prefer a separate check for independent work. Add a non-sensitive environment label for checks that depend on a particular toolchain or platform.

```sh
check="$SKILL_DIR/scripts/verification.py"
run=$(python3 "$check" . start --task linux-package --check build \
  --input export.cfg --input tools/build.py --environment linux-x64-v2 \
  --how "Build and open the Linux package")
# Perform the check separately, then record its actual result.
python3 "$check" . finish "$run" --result interrupted
python3 "$check" . report --task linux-package --environment linux-x64-v2
```

Use `passed` only after observing success. Use `failed` for an observed failure or `interrupted` for a stopped attempt. A run with no finish record is unresolved. Check with its owner before starting another or recording an interruption. Run IDs and immutable start and finish JSON files live under `docs/ai/verification/`. Bring the required evidence along with the project. Exclude secrets, personal paths and raw logs.

## Resume

Pass the current `--environment` to the report or focused context. A declared environment must match. The helper treats an omitted label on the original run as portable. The latest **started** attempt controls the result, regardless of completion order. If an export setting changed after a pass and the new run stopped, the previous success remains historical. Recheck the build and reuse an independent passing check with matching inputs.

Only a current `passed` result qualifies for reuse. Missing, unsafe or changed inputs invalidate a pass. Inspect `report --json` for input hashes and prior evidence. An empty report proves nothing. The helper compares file contents at checkpoints. It cannot detect undeclared dependencies, validate an agent's claims, prove artifact availability or observe every change between snapshots. Recheck when coverage, environment or provenance is uncertain.

Without Python, compare the recorded paths, revisions, environment and last successful attempt manually. Keep a brief entry per check with what changed and why another run is needed.
