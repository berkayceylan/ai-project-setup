# Optional project instruction imports

Keep `AGENTS.md` as the only source of project rules. Create no adapter by default. These imports help a host that cannot load the canonical instructions automatically. They do not install the skill. First [check discovery](instructions.md) and review any existing host files, inherited instructions and import chains for conflicts or cycles.

| Selected host | Prefer when available | Optional root file | Entire file content |
| --- | --- | --- | --- |
| `claude-code` | Native `AGENTS.md` loading or the owner's [Project instructions setting](https://code.claude.com/docs/en/memory#agentsmd) | `CLAUDE.md` | `@AGENTS.md` |
| `gemini-cli` | Include `AGENTS.md` in [context.fileName](https://geminicli.com/docs/cli/gemini-md/) while preserving other names | `GEMINI.md` | `@./AGENTS.md` |

If the owner selects a project adapter, preview the [import helper](../scripts/adapter.py) after the canonical file is complete. Substitute the selected host.

```sh
python3 -B "$SKILL_DIR/scripts/adapter.py" "$PROJECT_ROOT" --host claude-code
```

Add `--write` only for an authorized creation. A preview, audit or transfer alone grants no permission to change files or settings. Without Python, create the selected one-line file only if absent and safe. Never replace, append to or follow a linked destination. For a conflicting existing file, report the proposed import and preserve the original. The helper detects obvious direct cycles only. Inspect transitive imports manually.

Restart or reload and repeat the fresh-session check. Preserve a manual entry prompt if loading remains unverified. When reverting an adapter remove only a confirmed, unchanged file created for that purpose, with permission. Leave all project rules in `AGENTS.md`.
