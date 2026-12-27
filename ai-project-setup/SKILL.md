---
name: ai-project-setup
description: Prepare or refresh portable AI workflows in code and non-code projects, assess an existing workspace without writes, map custom Markdown or CSV records, or hand work to a fresh model. Use for AGENTS.md and project memory, subagent and worktree policies, or project-specific MCP, skill, plugin and local tool discovery during onboarding. Skip routine feature work and isolated tool fixes.
license: BSD-3-Clause-Attribution
metadata:
  version: "1.34.0"
---

# AI Project Setup · v1.34.0

Leave the project ready for a new agent to resume from disk. Work on the target project, never the skill's own directory unless it is the requested target. Finish setup before starting any requested implementation.

For a **Read-Only Assessment** or zero-write request, start with [the offline assessment](references/existing.md#zero-write-mode). Include requested read-only previews, handoffs or conflict checks and stop after reporting. Skip setup, project commands, tool probes, external services and persistent records.

## What authorized setup must leave behind

**Choose by the requested workflow.** Existing product files alone do not imply an existing agent workflow.

1. **Ongoing development without an existing workflow.** When standard setup is in scope, use the [scaffold](scripts/scaffold.py) after resolving settings. Pass the owner's maximum as `--parallel N`. Use `--write` only for approved creation. Finish the generated records.
2. **Orientation only or an established workflow.** Respect the existing layout. Embed the [short working rule](references/existing.md#orientation-and-continuity-notes) in authorized notes even without AGENTS.md. Link back from a separate handoff. Stay within scope.

**Both routes.** Carry explicit workflow settings into the saved entry. For a numeric limit write `Parallel workers — N` using the requested maximum, even if nobody was delegated this time. Before the first write choose a literal patch or editor. Avoid shell heredocs and output redirection even for new notes. Inspect each destination after a failure.

**Daily instructions.** Put these actions where the next agent starts, including hand-written and non-code entries. Adapt them to the project's real paths and checks. Apply the same safeguards during setup.

- Use current instructions. Resolve missing project choices, approval gates and scoped rules at their source before editing. Start with the target and nearest check. Preserve owner changes.
- Preserve applicable exceptions when a general request leaves them intact. For approval-dependent work, identify the owner and cite the active decision. Check scope, new records and withdrawals. Pause only the unresolved part. Ask for missing prior agreements without saving private chat.
- Use literal patches. Never redirect output or a heredoc onto a destination. Stage a full replacement separately and recheck the original revision before swapping. Verify the saved change. On failure inspect every target before retrying or claiming it is unchanged.
- Start with quiet checks when permitted. Keep status, counts, skips and failures visible. Check actual acceptance. Reuse current evidence and expand on risk or doubt.

For custom layouts add the actual source and resume routes. Identify where to check both policy and decisions when they differ. Save only approved changes. If the entry cannot be updated, report the missing guidance and offer a scoped patch.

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
- For **New Project** mode or a standard layout refresh, use [setup options and templates](references/setup.md). Resolve settings before discovery and complete the records afterward. Ask about missing workflow choices together unless the owner requested defaults. Offline discovery allows permitted local workers. Record the current milestone. Include [focused checks and release rules](references/context.md#targeted-checks-and-release-notes) in CLI instructions.
- For personal defaults, scoped context or long projects, use [context management](references/context.md). For large histories, measure focused reads with `--cost` before adding a local index. Keep private preferences outside the repository.
- When saving or resuming progress, follow [the handoff procedure](references/handoff.md). For a named workstream, resume [its own checkpoint](references/tasks.md) even if another task changed last. Ask which task to resume when ambiguous. For a named assignment, prepare [a role-specific brief](references/context.md) and preserve shared constraints. Keep [durable reasons and machine-local changes](references/decisions.md) separate from temporary notes. When acceptance changes, [track separate requirements](references/requirements.md). For repeatable checks, [track verification inputs](references/verification.md) and distinguish previous passes from current evidence. Check artifact identity and assess the impact of changes before scheduling reruns. For a handoff-only request, skip setup and discovery.

## 3. Prepare the environment

After setup choices, [check session capabilities](references/capabilities.md) before relying on host features. Apply [fallbacks](references/fallbacks.md) for missing controls without weakening explicit constraints. For setup and stack changes, [identify relevant project profiles](references/profiles.md) and load only the matching guides. Follow [tool discovery and verification](references/tool-checks.md) before product work. Inventory local capabilities and research relevant integrations online unless offline. In setup mode configure and test useful authorized choices. Report missing access, failed connections and substitutes. Do not mark anything usable based on installation alone.

When workers are enabled, use [the delegation rules](assets/DELEGATION.md.tmpl) and [parallel planning](references/parallel.md) for multi-worker changes. Keep the lead model unchanged. Conduct independent read-only discovery in parallel when useful and allowed. Assign only disjoint writes, with a single owner for shared records.

Before dispatch, apply [cost and review policy](references/routing.md) for model selection, budget limits or high-impact work. The host performs actual dispatch and access checks. Keep small work local when allowed. Check active workers before dispatch. Pause dependent work for pending owner choices and ask with the known options. Verify a distinct review result against the current assignment and revision.

## 4. Verify and hand off

Check the **saved entry** against the original request and daily instructions above. Compare each explicit limit with its saved value, including in custom notes. Verify a fresh reader can find the governing source, [edit safely](references/verification.md#safe-text-edits), run the relevant check and resume without this skill. Correct omissions within scope or report them before claiming readiness.

[Check instruction loading](references/instructions.md) and run [the audit](references/audit.md) for standard layouts. For a requested numeric worker cap, pass `--expect-workers N` using that maximum. Review the diff, follow new local links, remove template prompts and check that assignments cannot collide. Report readiness, choices, changed paths, checks, unresolved tools and the next step in the owner's language.

For setup alone, stop here. If implementation was also requested, start only after this review and only where prerequisites are met. Explicitly identify blocked work. An optional integration failure need not stall unrelated work.
