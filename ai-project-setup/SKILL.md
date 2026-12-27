---
name: ai-project-setup
description: Turn an open idea, detailed brief or existing workspace into a project-specific design and portable AI workflow before implementation. Use for code and non-code project onboarding, evidence-based direction and tool research, MCP, skill and plugin discovery, AGENTS.md, project memory, subagent policies, read-only assessment, selective adoption and cross-model handoffs. Skip routine feature work and isolated tool fixes.
license: BSD-3-Clause-Attribution
metadata:
  version: "1.34.0"
---

# AI Project Setup · v1.34.0

Work on the target project. Start with the owner's outcome. Investigate open decisions and current AI methods, [design how the work will run](references/architecture.md), then build the records and tools the design needs. Leave a new agent able to continue from disk. Finish setup before starting any requested implementation.

For a **Read-Only Assessment** or zero-write request, start with [the offline assessment](references/existing.md#zero-write-mode). Include requested read-only previews, handoffs or conflict checks and stop after reporting. Skip setup, project commands, tool probes, external services and persistent records.

For a narrow request, use only [the requested workflow](#2-select-the-workflow) and stop there. For full onboarding, start with [the owner's intent](#1-understand-the-project) before choosing files. A continuation after an interruption starts with the actual saved state.

## What authorized setup must leave behind

**Choose by the requested workflow.** Existing product files alone do not imply an existing agent workflow.

1. **New workflow.** Choose the layout after design. When the standard layout fits or is requested, use the [scaffold](scripts/scaffold.py). Pass the owner's maximum as `--parallel N`. Use `--write` only for approved creation. Finish the generated records.
2. **Orientation only or an established workflow.** Reuse the current entry, including orientation left by interrupted setup. If only a handoff is missing, add just that and link the existing note. Never create a competing start page. Follow the [short working rule](references/existing.md#orientation-and-continuity-notes) even without AGENTS.md. Check reported blockers at their source. A stale draft alone does not establish a conflict between authorities.

**Both routes.** Carry explicit project settings into the saved entry. For a numeric limit write `Parallel workers — N` using the requested maximum, even if nobody was delegated this time. Keep session-only limits local. For a standing solo policy use `off`. Before the first write choose a literal patch or editor. Avoid shell heredocs and output redirection even for new notes. Inspect each destination after a failure.

**Daily instructions.** Put these actions where the next agent starts, including hand-written and non-code entries. Adapt them to the project's real paths and checks. Apply the same safeguards during setup.

- Use current instructions. Resolve missing project choices, approval gates and scoped rules at their source before editing. Start with the target and nearest check. Preserve owner changes.
- Preserve applicable exceptions when a general request leaves them intact. For approval-dependent work, identify the owner and cite the active decision. Check scope, new records and withdrawals. Pause only the unresolved part. Ask for missing prior agreements without saving private chat.
- Use literal patches. Never redirect output or a heredoc onto a destination. Stage a full replacement separately and recheck the original revision before swapping. Verify the saved change. On failure inspect every target before retrying or claiming it is unchanged.
- Start with quiet checks when permitted. Keep status, counts, skips and failures visible. Check actual acceptance. Reuse current evidence and expand on risk or doubt.

For custom layouts add the actual source and resume routes. Identify where to check both policy and decisions when they differ. Save only approved changes. If the entry cannot be updated, report the missing guidance and offer a scoped patch.

## 1. Understand the project

Read the brief as a set of decisions. Who does what, for whom, and what observable result counts as success? Preserve the owner's purpose, exclusions, constraints and exact wording where it matters. Separate firm requirements from suggested methods, choices delegated to you, assumptions and unresolved questions. Improve the means within the goal. Explore broader directions only if the owner leaves direction open or requests expansion.

Confirm the root, scoped instructions and local changes. In established work [trace a representative item](references/existing.md#inspect-existing-records) through current sources, plans, entry points and checks. Identify what already works, friction and conflicts. A project may support more uses than the owner wants. In an empty workspace start from the brief.

Resolve what the evidence can answer. Apply [settings and decision rights](references/setup.md) before external research, dispatch, configuration or writes. Ask only for material missing choices that the owner retains. Explain the effect, recommend a way forward and hold only dependent work. Never interpret a detailed specification as complete knowledge of AI tools.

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

## 3. Investigate before committing to a design

For full onboarding, [research open decisions](references/research.md) before choosing a direction, stack or first milestone. When the idea is open, investigate the intended audience, evidence of need and feasibility. When the goal is settled, concentrate on the remaining production questions. Return a recommendation with sources, tradeoffs, uncertainty and what would change it. Respect who decides. A proposal is not an approved scope.

After setup choices, [check session capabilities](references/capabilities.md) before relying on host features. Check access early when research needs a particular source. For setup and stack changes, [identify relevant project profiles](references/profiles.md) and open only matching guides.

**Every full onboarding, even with a detailed brief or working toolchain.** [Review current AI methods](references/tool-checks.md) for the actual work. Find where time, errors or quality matter most. Compare the current approach with relevant tools and workflows the owner may have missed. Research MCP servers, skills and plugins online in permitted modes. Stay local offline. Explain what to adopt or keep, why, and how it changes the plan. Configure only authorized choices in setup mode. Verify the operation, report failed connections and use [fallbacks](references/fallbacks.md) within policy.

When workers are enabled, use [the delegation rules](assets/DELEGATION.md.tmpl) and [parallel planning](references/parallel.md) for multi-worker changes. Keep the lead model unchanged. Conduct independent read-only discovery in parallel when useful and allowed. Assign only disjoint writes, with a single owner for shared records.

Before dispatch, apply [cost and review policy](references/routing.md) for model selection, budget limits or high-impact work. The host performs actual dispatch and access checks. Keep small work local when allowed. Check active workers before dispatch. Pause dependent work for pending owner choices and ask with the known options. Verify a distinct review result against the current assignment and revision.

## 4. Design the work before choosing files

For full setup, [walk a representative case](references/architecture.md) from input to outcome and through a consequential change or failure. Decide the boundaries, responsibilities, dependencies, choices and checks that make this project work. Connect the human and AI roles to specific operations. Plan how the next agent will find the governing evidence, know what changed and recover safely.

Explain the recommended approach, what the evidence changed and the first end-to-end proof. Resolve owner decisions that block it. Build the authorized structure around this design. Preserve existing sources and identify proposed components and checks that have yet to run.

## 5. Verify and hand off

Compare the **saved entry** and linked records to the original request, including actors, purpose, exact exceptions, decision rights, daily instructions and each explicit limit. Cross-check the first assignment against the brief. Verify a fresh reader can find the governing source, [edit safely](references/verification.md#safe-text-edits), run the relevant check and resume without this skill. Correct omissions within scope or report them before claiming readiness.

[Check instruction loading](references/instructions.md) and run [the audit](references/audit.md) for standard layouts. For a requested numeric worker cap, pass `--expect-workers N` using that maximum. Review the diff, follow new local links, remove template prompts and check that assignments cannot collide. Report readiness, choices, changed paths, checks, unresolved tools and the next step in the owner's language.

For setup alone, stop here. If implementation was also requested, start only after this review and only where prerequisites are met. Explicitly identify blocked work. An optional integration failure need not stall unrelated work.
