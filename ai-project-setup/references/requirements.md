# Track changing acceptance criteria

Keep free-form task acceptance for simple work. When a request adds independent checks, split only those criteria into stable IDs. Use one ID per check, identical to the ID in [verification](verification.md). The [requirements helper](../scripts/requirements.py) keeps optional revision history in `docs/ai/requirements/TASK.md`. A task checkpoint is optional. Summarize scope and reference check IDs there. Keep detailed criteria here and preserve historical run snapshots.

```sh
req="$SKILL_DIR/scripts/requirements.py"
python3 "$req" . set --task linux-package --id launch --expect new \
  --text "Open the package on a clean installation." --target ubuntu
python3 "$SKILL_DIR/scripts/verification.py" . report --task linux-package
python3 "$req" . set --task linux-package --id launch --expect 1 --if-changed \
  --text "Open the package on a clean installation." --target fedora
python3 "$req" . list --task linux-package --history
```

For routine synchronization, `--if-changed` returns the existing revision without writing when the full text, target and state match. It still rejects stale revision numbers. Omit it for an intentional new revision. Unchanged requirements alone cannot establish that inputs, environment or evidence are still current.

An added criterion is pending until its first attempt. Let an existing build check stand when only a launch criterion was added. Use the same ID with `--expect` and the last observed revision to change a criterion. Supply the entire new text and the target, if applicable. Retire a criterion with `--retire` and record the reason in `--text`. Review a concurrent revision before retrying.

Every new attempt snapshots the matching active requirement. For targeted checks, confirm the actual host or runtime with `--environment` when starting. A previous version, missing record or unbound run cannot prove a new criterion. The last successful attempt remains available as historical evidence. Adding a separate requirement leaves unrelated checks alone. Updating only free-form prose cannot automatically change coverage.

Without Python, keep a numbered entry for each revision with ID, task, text, target and state. Match each result to the revision tested. Ask for clarification only when the changed scope affects what to verify.
