# Install and invoke the skill

Find the directory containing `SKILL.md`, `references/`, `assets/` and `scripts/`. Install that directory as `ai-project-setup` under one supported skills location. A repository clone can have an extra outer folder. Keep the inner folder intact, including its license. A user-level installation avoids committing the skill to each project.

| Host and official guide | Project location | Try in the target project | Project instructions |
| --- | --- | --- | --- |
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/` | `$ai-project-setup` | Root `AGENTS.md`, subject to overrides |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `/ai-project-setup` | [Version 2.1.277+](https://code.claude.com/docs/en/memory#agentsmd) can read `AGENTS.md`. By default project `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` here or above can take precedence. Check Project instructions in `/config`. |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `.agents/skills/` or `.gemini/skills/` | `/skills reload`, then `/skills list` in a trusted workspace. Ask Gemini to use ai-project-setup. | [Defaults to GEMINI.md](https://geminicli.com/docs/cli/gemini-md/). Check `context.fileName` and `/memory show`. |
| [Antigravity](https://antigravity.google/docs/cli/gcli-migration/) | `.agents/skills/` | `/ai-project-setup` | Reads `AGENTS.md` and `GEMINI.md`. Recheck both after migrating from Gemini CLI. |
| [OpenCode](https://opencode.ai/docs/skills/) | `.agents/skills/` or `.opencode/skills/` | `@ai-project-setup` in v2. Ask by name on [v1](https://opencode.ai/v1/docs/skills/). Check skill permission. | [Reads AGENTS.md](https://opencode.ai/docs/instructions/) |
| [VS Code with Copilot](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) | `.github/skills/` | Choose `/ai-project-setup` from the slash menu. | [Supports AGENTS.md](https://code.visualstudio.com/docs/agent-customization/custom-instructions). Check the active harness. |

For a shared Codex and Claude Code installation on a system supporting directory symlinks, point `.claude/skills/ai-project-setup` at `../../.agents/skills/ai-project-setup` from the link's parent. Check for an existing entry first. Avoid duplicate independent copies. A user-level installation can instead use `~/.agents/skills/` for Codex or `~/.claude/skills/` for Claude Code.

The [shared helper code](../scripts/portable.py) handles UTF-8 output and checks for linked paths, including Windows junctions. Preserve it alongside the command-line scripts. Redirected Markdown is UTF-8. Legacy terminals may show escape sequences for unsupported characters.

## Verify the two entry points

1. Reload the host. Check the skill list, selected path and permissions. Try “Use the ai-project-setup skill to show setup choices only. Do not write files, delegate or go online.” If it cannot find the skill, ask it to read the absolute path to the installed `SKILL.md` and follow the relative references there. Keep the target project as the working directory.
2. In a new session at the project root, check which project instructions loaded. For a continuity test ask for the current milestone and next check, then compare against the handoff. If automatic loading is unavailable, start with “Read AGENTS.md and follow the route for this task.” A successful manual read establishes a recovery path only.

For another host, consult its current skill locations and project instruction settings. The [Agent Skills format](https://agentskills.io/specification) allows optional files. `agents/openai.yaml` provides interface metadata, while the separate hidden `.agents/skills/` directory is an installation location.
