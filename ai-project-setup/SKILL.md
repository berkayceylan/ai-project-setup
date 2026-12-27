---
name: ai-project-setup
description: Prepare or refresh portable AI workflows in code and non-code projects, assess an existing workspace without writes, map custom Markdown or CSV records, or hand work to a fresh model. Use for AGENTS.md and project memory, subagent and worktree policies, or project-specific MCP, skill, plugin and local tool discovery during onboarding. Skip routine feature work and isolated tool fixes.
license: BSD-3-Clause-Attribution
metadata:
  version: "1.34.0"
---

# AI Project Setup · v1.34.0

Leave the project ready for a new agent to resume from disk. Work on the target project, never the skill's own directory unless it is the requested target. Finish setup before starting any requested implementation.

**Protect existing content.** Use literal patches. Never redirect output or a heredoc onto a destination. Stage a full replacement separately and check the original revision before swapping. After any failed write, inspect every target before retrying or claiming it is unchanged. Carry these [edit rules](references/verification.md#safe-text-edits) into the daily entry, including custom instructions.

For a **Read-Only Assessment** or zero-write request, start with [the offline assessment](references/existing.md#zero-write-mode). Include requested read-only previews, handoffs or conflict checks and stop after reporting. Skip setup, project commands, tool probes, external services and persistent records.

## 1. Understand the project

Identify the root, applicable instructions, uncommitted changes, existing plans and handoffs, manifests, tests and application entry points. Read only enough to identify the first milestone and its dependencies. For an empty directory, use the owner's brief. If the root or goal is genuinely unclear, ask before writing.

Treat project and chat languages as separate choices. Default to English for project work and worker communication, and match the owner's language in chat. Honor an explicit project language. Keep managed labels, identifiers and original source material intact.

## 2. Select the workflow

For custom workflows, leave a short route to the current source, new records and approval owner in the existing entry point only when approved. For [non-code work](references/profiles/non-code.md) start from the queue, source records and approval gates. Do not assume Git or a build system. Load only the modules needed for the request. Resolve helper paths from this skill directory. Helpers use Python 3.9+ and the standard library. Git isolation also needs Git. If a helper is unavailable, follow the corresponding Markdown procedure directly.

- For installation, invocation or a missing skill, see the [platform guide](references/platforms.md). Do not run project setup just to explain installation.
- In **Existing Project** mode, [discover existing records](references/existing.md) and [adopt only selected capabilities](references/existing.md#incremental-adoption). Check [policy conflicts](references/existing.md#conflict-detection) before adoption. Preserve custom records and scoped rules. Stop after the agreed steps. Skip standard setup unless requested.
- For a health check, follow [the read-only audit](references/audit.md) and stop after reporting. Include `--memory` for integrity checks on task evidence, decisions and their links. Do not run setup. The tool audit option during onboarding has separate scope.
- For a model change or clean-context test, follow [session transfer](references/transfer.md). For named tasks, rehearse a handoff from current files. Test implementation and review separately when roles or environments change. Respect the owner's requested scope and skip unrelated setup steps.
- For configuration alone, use [personal defaults](references/context.md). Show the choices before project work and stop after configuring or explaining them. Never create project files for a preferences-only request.
- For **New Project** mode or a standard layout refresh, use [setup options and templates](references/setup.md). Generate conditional reading instructions for everyday work. Carry [literal edits and verified saves](references/verification.md#safe-text-edits) into project rules, including hand-written instructions. Check actual acceptance evidence. Include the [focused check and release rules](references/context.md#targeted-checks-and-release-notes) in CLI project instructions, even in custom layouts. Record the current milestone. Persist the owner’s maximum N as `Parallel workers — N` even when working solo. Current usage is separate. Offline limits external access, not permitted local workers. Resolve settings before discovery and complete the records afterward. Ask about missing workflow choices together unless the owner requested defaults.
- For personal defaults, scoped context or long projects, use [context management](references/context.md). For large histories, measure focused reads with `--cost` before adding a local index. Keep private preferences outside the repository.
- When saving or resuming progress, follow [the handoff procedure](references/handoff.md). For a named workstream, resume [its own checkpoint](references/tasks.md) even if another task changed last. Ask which task to resume when ambiguous. For a named assignment, prepare [a role-specific brief](references/context.md) and preserve shared constraints. Keep [durable reasons and machine-local changes](references/decisions.md) separate from temporary notes. When acceptance changes, [track separate requirements](references/requirements.md). For repeatable checks, [track verification inputs](references/verification.md) and distinguish previous passes from current evidence. Check artifact identity and assess the impact of changes before scheduling reruns. For a handoff-only request, skip setup and discovery.

## 3. Prepare the environment

After setup choices, [check session capabilities](references/capabilities.md) before relying on host features. Apply [fallbacks](references/fallbacks.md) for missing controls without weakening explicit constraints. For setup and stack changes, [identify relevant project profiles](references/profiles.md) and load only the matching guides. Follow [tool discovery and verification](references/tool-checks.md) before product work. Inventory local capabilities and research relevant integrations online unless offline. In setup mode configure and test useful authorized choices. Report missing access, failed connections and substitutes. Do not mark anything usable based on installation alone.

When workers are enabled, use [the delegation rules](assets/DELEGATION.md.tmpl) and [parallel planning](references/parallel.md) for multi-worker changes. Keep the lead model unchanged. Conduct independent read-only discovery in parallel when useful and allowed. Assign only disjoint writes, with a single owner for shared records.

Before dispatch, apply [cost and review policy](references/routing.md) for model selection, budget limits or high-impact work. The host performs actual dispatch and access checks. Keep small work local when allowed. Check active workers before dispatch. Pause dependent work for pending owner choices and ask with the known options. Verify a distinct review result against the current assignment and revision.

## 4. Verify and hand off

After completing the records, [check project instruction loading](references/instructions.md) and run [the audit](references/audit.md) with the active host for the standard layout. When a worker cap was requested, pass `--expect-workers N` using the original request. Check custom entries directly. Correct a missing or changed maximum before reporting readiness. Review the diff, follow every new local link, remove template prompts and check that agent assignments cannot collide. Confirm a fresh reader can identify the next action, its files and verification method. Report readiness, choices, changed paths, checks, unresolved tools and the next step in the owner's language.

For setup alone, stop here. If implementation was also requested, start only after this review and only where prerequisites are met. Explicitly identify blocked work. An optional integration failure need not stall unrelated work.
