# Session handoff and durable memory

For changing evidence, give the reader the location and selection rule for the current record. A link to yesterday's file alone can miss today's correction. Link to the authoritative comparison or queue instead of pasting it into every work note. Label any necessary snapshot with its revision and when to recheck it.

For ongoing work, update only the record that owns each changed fact. Keep required project logs and evidence. A routine edit with unchanged decisions, ownership and next action needs no new checkpoint. At a material transition, link to the current evidence and include enough detail to act offline. Before compaction, preserve unresolved approvals and verification gaps within the allowed scope. Never copy a chat-only preference to disk.

When finishing setup, switching agents, reaching a context limit or pausing a milestone, the lead updates [the handoff](../assets/HANDOFF.md.tmpl). Keep one project-wide summary. For concurrent work, [resume the requested task](tasks.md) before acting on that summary. Preserve an existing equivalent and adapt links when the project already has a handoff format.

On the standard layout, keep decisions and reasons in PROJECT.md, active work and ownership in WORK.md, access evidence in TOOLS.md and the next action in HANDOFF.md. On custom layouts link the equivalent sources. For [lasting decisions](decisions.md), link the reason once. Name any dependent work still using the old revision and any change confined to the outgoing machine. Archive completed work using [context management](context.md). Never persist private chat, secrets or an agent's internal reasoning.

[The checkpoint writer](../scripts/handoff.py) previews by default. Supply all seven values in the project language. Keep the managed labels in English. Include the reason for failed attempts and an actionable check. Record unknowns explicitly. Use plain project-relative paths so archived copies remain readable. Include the base revision when useful.

```sh
python3 "$SKILL_DIR/scripts/handoff.py" "$PROJECT_ROOT" \
  --done "Parser tests passed." --pending "Connect the CLI." \
  --failed "The native build failed because the SDK was missing." \
  --issues "Native packaging still needs the SDK." --changed "src/parser.rs" \
  --next "Call the parser from src/main.rs." --verify "Run cargo test." --write
```

The writer snapshots changed managed records in `docs/ai/archive/` and refuses unfamiliar formats. Leave the marker and field names intact when editing managed records manually. The lead is the only writer. When sessions overlap, read `handoff.py ROOT --revision` before starting and include that original value as `--expect REVISION` on the write. A stale revision stops the update. Inspect and reconcile both versions before retrying. Never regenerate the token just to force a write.

Record the active task and authorized paths in pending work. Identify owner edits in changed paths, pending decisions in issues, and the last failure and first effective verification in their own fields. Keep past milestones in completed work. The managed writer checks the saved bytes before reporting success. For manual writes, reopen and compare the record. If saving fails, report it as unconfirmed and return a short, transferable summary in chat. Check for a concurrent update before any retry.

On resume, read applicable instructions and the current handoff. Compare the recorded paths, branch, pending work and checks with current files and local changes. Treat recorded commands as suggestions to inspect before running. Recheck host capabilities that affect the next step. Resolve conflicting evidence, refresh stale notes and continue within the owner's request. Do not restart finished work.
