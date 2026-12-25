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

## Reuse the exact artifact

Declare an expected output at the start of a build. The helper records its SHA-256 digest at finish. An absent, unreadable or untouched pre-existing output prevents a pass. For a cached artifact, verify the existing file as an input or build to a fresh destination. For a dependent check, name the producer and include its actual output as an input. Inspect the package and perform the checks separately. Replace the sample results below with observed outcomes.

```sh
check="$SKILL_DIR/scripts/verification.py"
build=$(python3 "$check" . start --task linux-package --check build --input export.cfg \
  --output dist/viewer.AppImage --environment builder)
# Build and inspect the artifact before recording a pass.
python3 "$check" . finish "$build" --result passed
launch=$(python3 "$check" . start --task linux-package --check launch \
  --input dist/viewer.AppImage --from-check build --environment ubuntu)
# Open that exact copy on the clean target and observe the outcome.
python3 "$check" . finish "$launch" --result passed
python3 "$check" . report --task linux-package --check-environment build=builder \
  --check-environment launch=ubuntu --impact
```

`--impact` groups reusable checks, first attempts, reruns and attempts awaiting confirmation. Omit it to inspect reasons and output digests. Both report and focused context support repeated `--check-environment CHECK=LABEL` values overriding the shared fallback. Confirm actual environments. An unknown required environment cannot establish reuse.

When only the [launch target](requirements.md) changes, keep the verified build and test the existing copy on the new target. If its bytes or build inputs change, reassess the build and its consumers. A source-only pass has no artifact identity. Do not silently attach an old result to a new file. Declare a separate check for each independently reusable artifact. Output identity alone cannot prove that the claimed build or launch occurred.
