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

## Short check output

Choose output before the check. For example, when the project permits it, `python3 -m unittest -q` gives the count and failures directly. Preserve mandatory flags. For an unavoidable noisy check, capture both streams privately in one run and retain its original exit status. Inspect the relevant failure or unexpected skip before expanding to the entire log. Never pipe away the actual result.

Prefer a native concise summary for ordinary checks. When a large log already exists, [check_output.py](../scripts/check_output.py) reads stdin and returns the portable shell exit code (0–255) supplied by the caller. Capture the status immediately after the check. For example, with an approved local log and an observed test count, use the following command.

```sh
python3 -B "$SKILL_DIR/scripts/check_output.py" --command "unit suite" \
  --exit-code "$status" --selected "$count" < "$log"
```

Use a non-sensitive label. Omit the count if unknown. The reader writes no files and runs no commands. It keeps a short tail and tries to retain the first error. Review the original whenever an assertion, skip, count or dependency is unclear. An exit of zero with zero selected tests is unverified. Keep the original result available locally, never store raw output in shared records and respect explicit rerun requests.

## Verify the request

Check the authorized path, saved content and scoped diff before claiming an edit. Say when the requested state was already present. Respect read-only scope. Pick an input that distinguishes the requested behavior from a plausible wrong implementation. For a stream format, exercise multiple records and an empty selection. Compare the observed output with the active acceptance revision, usage examples, release entry and related current records. Flag contradictions outside the writable scope. Preserve historical notes.

For an existing tracked verification, add `--require-change` to `start` with one or more `--output` paths to require changed bytes in every output. For one exact artifact, `--expected-sha256 HEX` binds it to a digest known beforehand from an independent source. A regenerated identical build can omit `--require-change`. On `finish`, supply observed `--exit-code N` and `--selected N` when available. A claimed pass with a nonzero exit, zero selected tests or unmet output contract becomes stale. The CLI exit from recording a result only confirms the evidence was recorded. Inspect its status. An unreported test count remains unknown. Review assertions and skips independently.

For a small patch, use the actual command result and the scoped diff of the saved change. Compare against pre-existing user edits as well as the intended outcome. Include staged and untracked paths where relevant. Open the missing range if the diff lacks needed context. Keep full replacement and artifact checks intact. List only commands actually run and distinguish remaining checks from observed passes.

## Safe text edits

Prefer a literal patch against the current text. Never embed document content in a shell command, expand Markdown as code or redirect a generator over the original. If a patch is unavailable, review the complete replacement in a separate authorized file, preserving encoding, newlines and unrelated changes. Verify its contents and obtain its SHA-256 independently before sending bytes. A digest only proves identity.

Shell redirection can truncate a target before a heredoc, producer or filter fails. Keep the original available until the saved change is verified. For related files, prepare and check all replacements before the first swap. Each swap covers only one file.

On failure, stop the sequence. Check **every** destination against its pre-edit state, including dirty and untracked content. Distinguish unchanged, intended, missing, empty, partial and unknown results. Restore only your own damage from an exact, authorized pre-edit copy after checking for intervening edits. Never discard newer work or assume a Git revision includes the owner's edits. Recheck restored bytes. If recovery is uncertain, report the paths, retain the available evidence and pause dependent work.

For a full rewrite of an ordinary UTF-8 file, prefer [safe_edit.py](../scripts/safe_edit.py) when available. Resolve it from the installed skill. If the project allows a separate staged file, review that exact file and the original, including any unsaved owner work. Use the same project-relative staged path for preview and write. The preview prints two revision arguments. Pin the revisions you reviewed. If either file changes, review the new diff before obtaining new revisions.

```sh
python3 -B "$SKILL_DIR/scripts/safe_edit.py" . README.md --staged review.txt
python3 -B "$SKILL_DIR/scripts/safe_edit.py" . README.md --staged review.txt \
  --expect "$original" --sha256 "$reviewed" --write
```

The staged file remains untouched. Cleanup follows the approved scope. If a staged file under the root is inappropriate, the original preview and literal stdin interface also work. Both write paths verify the temporary file, recheck the original and verify the saved bytes before reporting a save.

```sh
python3 -B "$SKILL_DIR/scripts/safe_edit.py" . README.md
python3 -B "$SKILL_DIR/scripts/safe_edit.py" . README.md \
  --expect "$original" --sha256 "$reviewed" --write < "$staged_file"
```

After any editor or worker performs a sensitive update, compare the saved result with independently reviewed content. Use `safe_edit.py ROOT PATH --verify --sha256 HASH` for a read-only check. Add `--expect PREVIOUS` to require a real change from an observed earlier digest (or `new` for an observed absence). An unchanged target can satisfy a request that was already complete. Never claim it was edited. Reopen the relevant sections, account for other changed paths and check the requested behavior. Without the helper perform the same checks directly.

Use only authorized destinations and inputs. Do not prepare the stage by overwriting the target or using an expanding here-document. Inspect a failed save before retrying. Never infer success from the shell status alone. Use a single writer in a trusted, stable directory. The lock coordinates this helper only. A concurrent external writer can race replacement. Linked paths, empty replacements and binary files are unsupported. Replacement preserves permission bits on ordinary files where supported, but can change ownership, ACLs and extended attributes. Use a metadata-aware editor for special files. Keep managed checkpoints on their own writers.
