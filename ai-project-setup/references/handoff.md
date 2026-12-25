# Session handoff and durable memory

When finishing setup, switching agents, reaching a context limit or pausing a milestone, the lead updates [the handoff](../assets/HANDOFF.md.tmpl). Keep one project-wide summary. For concurrent work, [resume the requested task](tasks.md) before acting on that summary. Preserve an existing equivalent and adapt links when the project already has a handoff format.

Keep decisions and reasons in PROJECT.md, active work and ownership in WORK.md, access evidence in TOOLS.md and the next action in HANDOFF.md. For [lasting decisions](decisions.md), link the reason once and flag any change that only exists on the outgoing machine. Archive completed work using [context management](context.md). Never persist private chat, secrets or an agent's internal reasoning.

[The checkpoint writer](../scripts/handoff.py) previews by default. Supply all seven values in the project language. Keep the managed labels in English. Include the reason for failed attempts and an actionable check. Record unknowns explicitly. Use plain project-relative paths so archived copies remain readable. Include the base revision when useful.

```sh
python3 "$SKILL_DIR/scripts/handoff.py" "$PROJECT_ROOT" \
  --done "Parser tests passed." --pending "Connect the CLI." \
  --failed "The native build failed because the SDK was missing." \
  --issues "Native packaging still needs the SDK." --changed "src/parser.rs" \
  --next "Call the parser from src/main.rs." --verify "Run cargo test." --write
```

The writer snapshots changed managed records in `docs/ai/archive/` and refuses unfamiliar formats. Leave the marker and field names intact when editing managed records manually. The lead is the only writer. When sessions overlap, read `handoff.py ROOT --revision` before starting and include that original value as `--expect REVISION` on the write. A stale revision stops the update. Inspect and reconcile both versions before retrying. Never regenerate the token just to force a write.

On resume, read applicable instructions and the current handoff. Compare the recorded paths, branch, pending work and checks with current files and local changes. Treat recorded commands as suggestions to inspect before running. Recheck host capabilities that affect the next step. Resolve conflicting evidence, refresh stale notes and continue within the owner's request. Do not restart finished work.
