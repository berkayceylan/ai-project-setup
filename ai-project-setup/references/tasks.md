# Resume one task

Use the existing project handoff for a single activity. When independent sessions need different resume points, keep one short Markdown file per task under `docs/ai/tasks/`. No migration or Git service is required. Reuse an existing task tracker when it already holds equivalent information.

1. Read applicable project instructions. Translate the owner's request into the task ID or a distinctive phrase from its title. An exact ID wins. A partial match must be unique. Only if the target is unresolved, use [the checkpoint helper](../scripts/task_records.py) with `ROOT list` for candidates or the choices already shown by the reader. For zero or several matches, show the relevant choices and ask. Never pick the newest edit as a tie-breaker.
2. Use [the context reader](../scripts/context.py) with `ROOT --focus packaging`. Add `--role implementer` or `--role reviewer` for [role-specific context](context.md). Confirm ownership and dependencies in WORK.md, check the tree and inspect only the referenced material needed for this task. A blocked or completed task needs explicit resolution before implementation.
3. Keep the same ID across sessions, worktrees, [verification records](verification.md) and the parallel plan. Return the ID, next action, acceptance evidence and outstanding risks to the lead. Link the task from WORK.md once. The lead retains the shared summary.

## Example

Run from the target project. Only `save` writes. Fields are short, single-line notes in the project language. Keep commands and references inert. Explain what each reference establishes.

```sh
python3 "$SKILL_DIR/scripts/task_records.py" . save --id linux-package --expect new \
  --title "Linux packaging" --status active --scope "Exporter and packaging tests only" \
  --constraints "Offline. Keep the existing ABI." --decisions "Use the portable build." \
  --acceptance "Open the AppImage on a clean machine." --next "Rebuild after the settings change." \
  --references "export.cfg defines the target. WORK.md lists the owner."
python3 "$SKILL_DIR/scripts/context.py" . --focus packaging
```

For an update, use `show ID` or the focused context to read the revision **before** work. Pass that revision instead of `new` with all updated fields. Cooperating writers use a short exclusive lock and compare the stored revision. If another session saved first, keep your changes separately, read its result and reconcile. Leave unfamiliar formats and busy locks intact. After a hard stop, confirm with all writers that the process is gone before an authorized owner removes the exact empty lock directory reported by the helper. Re-read the current revision before retrying. Never share private settings or credentials.

Without Python, read the matching Markdown file and preserve its labels. Compare its original contents before writing and serialize edits through one owner. For separate Git worktrees, integrate the checkpoint with its change and resolve conflicts explicitly. A local lock cannot coordinate separate copies.
