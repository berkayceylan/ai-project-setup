---
name: ai-project-setup
description: Turn an open idea, detailed brief or existing workspace into a project-specific design and portable AI workflow before implementation. Use for code and non-code project onboarding, evidence-based direction and tool research, MCP, skill and plugin discovery, AGENTS.md, project memory, subagent policies, read-only assessment, selective adoption and cross-model handoffs. Skip routine feature work and isolated tool fixes.
license: BSD-3-Clause-Attribution
metadata:
  version: "1.49.4"
---

# AI Project Setup · v1.49.4

Turn the owner's brief and the project's evidence into a design, a way to work and a reliable handoff. Do the preparation in the target project. Never treat the installed skill as the target unless explicitly requested. Finish setup before any requested implementation.

## Choose the scope first

**Read-Only Assessment or zero writes.** Follow [offline assessment](references/existing.md#zero-write-mode). Include requested previews, conflict checks or handoffs in chat only. Skip project commands, tool probes, external services and persistent records. Stop after reporting.

**Write limits.** Identify permitted creations and edits before choosing destinations. In new-files-only mode the edit list is empty, including existing instructions, indexes, logs and other Markdown. Use the one-way route below.

**Interrupted or repeated setup.** Match requested outcomes to existing work, including untracked notes. Reuse completed parts. If only a handoff is missing, add only that and link the existing orientation. If nothing is missing, verify and report without writing.

**Inherited blockers.** In the handoff or report, give a verdict on each claimed hold. Cite the governing rule, the current evidence and whether the trigger is met, absent or unknown. A previous agent's “wait” in a summary cannot create an owner veto. Count only sources that qualify under the rule. One authority and an outdated draft mean a correction is pending, even if a summary calls it a conflict. Respect separate owner holds. Keep today's write scope distinct.

**Narrow requests.** Use only the requested capabilities and stop. A preview makes no changes. A handoff or a routine edit needs no onboarding pass.

- [Installation or invocation](references/platforms.md) and [personal defaults](references/context.md) have no project setup side effects. Keep private settings outside the project.
- For a health check, use the [read-only audit](references/audit.md). Include `--memory` for evidence, decisions and links. Onboarding with tool mode `audit` is separate.
- For orientation only, follow [the existing route](references/existing.md#orientation-and-continuity-notes) within the requested scope. For selective adoption, [check conflicts and apply only selected modules](references/existing.md#incremental-adoption). Refresh only the affected choices, records and capabilities.
- For a clean session or model change, follow [transfer](references/transfer.md). For continuation use the [handoff](references/handoff.md) or the requested [named task](references/tasks.md), even if another task changed last. Resolve ambiguity first. For large histories, [measure focused reads](references/context.md#measure-the-selected-context) before adding a local index.

**Full onboarding.** Use the steps below for new projects and full integration into existing work. Follow relevant links for the decision at hand. Skip inactive procedures. Resolve optional helpers from this skill directory. They use Python 3.9+ and the standard library. Git isolation also needs Git. Without a helper use the corresponding Markdown procedure. Non-code work needs no build or repository.

## 1. Understand the project

Read the brief as a set of decisions. Who does what, for whom, and what observable result counts as success? Preserve the owner's purpose, exclusions, constraints and exact wording where it matters. Separate firm requirements from suggested methods, delegated choices, assumptions and unresolved questions. Improve the means within the goal. Explore broader directions only if the owner leaves direction open or requests expansion.

Confirm the root, scoped instructions and local changes. For **Existing Project** onboarding, [check conflicts](references/existing.md#conflict-detection) and [trace a representative item](references/existing.md#inspect-existing-records) through current sources, plans, entry points and checks. Identify what already works, friction and conflicts. A project may support more uses than the owner wants. For a **New Project** start from the brief.

## 2. Resolve preferences and authority

Apply [setup choices](references/setup.md) before external research, dispatch, configuration or writes. Reuse known preferences. Ask about remaining preferences together unless defaults or unattended setup were requested. Use evidence to resolve other gaps. Ask only for material choices the owner retains. Explain the effect, recommend a way forward and hold only dependent work.

Default to English for project work and worker communication. Match the owner's language in chat. Honor explicit language choices. Preserve managed labels, identifiers and original source material.

Keep this session's limits separate from standing policy. A proposal grants no permission. Choose delegated details yourself. Preserve actual sign-offs. Do not turn a skipped setup check into a permanent approval requirement or reopen settled evidence.

[Check capabilities](references/capabilities.md) before relying on host features. Use [fallbacks](references/fallbacks.md) within policy. Keep the lead model unchanged. When dispatching, apply [delegation](assets/DELEGATION.md.tmpl), [routing and independent review](references/routing.md) and [parallel ownership](references/parallel.md). Check active workers and budgets. Keep simple work local when allowed. Parallelize useful independent discovery with permission. Offline permits eligible local workers only.

## 3. Investigate before committing to a design

[Research open decisions](references/research.md). When the idea is open, investigate the intended audience, evidence of need and feasibility. When the goal is settled, concentrate on remaining production questions. Return a recommendation with sources, tradeoffs, uncertainty and what would change it. Respect who decides. A proposal is not an approved scope.

**Even with a detailed brief or working toolchain**, [review current AI methods](references/tool-checks.md) for the real bottleneck. Walk one item through the slow steps. What could an agent find, transform or verify? Compare the steps with and without assistance. Check access early when research needs a particular source.

Research MCP servers, skills and plugins online in permitted modes. Offline, compare feasible operations and mark access untested where necessary. Use the [relevant guide](references/profiles.md). For example, [game art](references/profiles/game-development.md) may need both catalog search and local mesh preparation in Blender. For [video](references/profiles/video-production.md), finding which takes need review can matter more than rendering faster. For [non-code work](references/profiles/non-code.md), consider where an evidence check can replace copying.

## 4. Design the work before choosing files

[Walk a representative case](references/architecture.md) from input to outcome and through a consequential change or failure. Decide the boundaries, responsibilities, dependencies and checks that make this project work. Connect human and AI roles to specific operations. Plan how the next agent will find the governing evidence, know what changed and recover safely.

Save the recommendation with the task and link it from the entry. Show the owner how each costly operation would change, which tool or method could help, what a person must still decide, and how to compare time and quality on one item. Tracking progress or working around a delay leaves the cost of the slow step unresolved. Keep the current method when justified.

Give the first end-to-end proof in the user's terms. Include observable actions and results beyond tool readiness. Configure useful authorized choices in setup mode, verify actual operations and adjust for limitations. Report failed connections and alternatives. Label proposals and unrun checks.

## What authorized setup must leave behind

Build the [project's own structure](references/setup.md#write-the-handoff) within scope. Choose files by how people use and update the information. Give each changeable decision one current source. Link to it from instructions, work and handoff instead of repeating changing numbers, requirements or review status. Keep standing safeguards and agent settings directly usable. Include revision-bound excerpts when readers cannot reach the source.

**New files only.** Link from new notes to existing sources. Leave every existing file untouched. Never add a backlink to a README, index, tool log or other original. Give the owner the new starting path in chat. Apply these limits to all steps below.

- **New workflow.** Use portable `AGENTS.md` and project-specific links. When the standard layout fits or is requested, use the [scaffold](scripts/scaffold.py) after design. Pass the owner's maximum as `--parallel N`. Use `--write` only for approved creation. Finish the generated records.
- **Existing workflow or orientation only.** Follow the existing entry. Put any missing [working safeguards](references/existing.md#orientation-and-continuity-notes) in the authorized handoff if the entry is protected.

Carry standing settings into the authorized guidance. For a numeric limit write `Parallel workers — N` using the requested maximum, even if nobody was delegated this time. Keep the conditions, provider restrictions and local scope with the cap. Keep session-only limits local. For a standing solo policy use `off`. Report any remaining gap.

**Daily instructions.** Put these actions where the next agent starts, including hand-written and non-code entries. Adapt them to the real paths and checks. Apply the same safeguards from the first setup edit.

- Use current instructions. Resolve missing project choices, approval gates and scoped rules at their source before editing. Start with the target and nearest check. Preserve owner changes. Routine work needs no fresh setup.
- A general request changes the default. Preserve specific owner exceptions and their recorded wording unless explicitly revised. Check both cases. For a changing source, give the reader its actual lookup path. Before answering or editing, inspect relevant amendments at that location, even when the handoff links one familiar file. Cite the effective decision. Respect withdrawals. Ask explicitly about pending choices or missing agreements and pause only dependent work. Keep private chat off disk.
- Use literal patches. Never redirect output or a heredoc onto a destination. Stage a full replacement separately and recheck the original revision before swapping. Verify the saved change. On failure inspect every target before retrying or claiming it is unchanged.
- Start with quiet checks when permitted. Keep status, counts, skips and failures visible. Check actual acceptance. Reuse current evidence and expand on risk or doubt.
- On a material change, apply the owner's decision at its source within scope. Check active instructions, handoffs and dependent work for the old rule. Link stale copies to the updated source. Reconcile affected results, approvals and proof. Preserve history. [Revisit only the affected design](references/decisions.md#follow-the-effect-of-a-change).

For sustained work, link [durable decisions](references/decisions.md), [changing acceptance](references/requirements.md) and [verification evidence](references/verification.md) where applicable. For [parallel assignments](references/context.md#hand-off-a-named-assignment), name the stable input both can use now, separate outputs and who checks the combined result. If one needs the other's output, put it later. Verify review scope and revision. For CLI work include [focused checks and release rules](references/context.md#targeted-checks-and-release-notes).

## 5. Verify the saved work and hand it over

After the last write, reopen the new or updated guidance and follow its key link for the first task. Check actual content, including new or untracked files. A draft in chat, a successful command or a clean diff alone cannot establish delivery. If no write was needed, cite the existing route. If a promised file is missing, empty or unreadable, repair it within scope or report setup incomplete.

Compare the saved entry and linked records to the original request, including actors, purpose, exact exceptions, decision rights, daily instructions and each explicit limit. Check the first assignment against the brief. Do its next action and requested approvals match the active gates? For a material discrepancy, check the exact item and field on both sides. State what is there now, what the evidence supports and what remains pending. Keep conditional holds conditional.

Follow the links from the actual entry and back from the handoff. [Rehearse a realistic change if allowed](references/transfer.md#independent-rehearsal) without relying on chat or the installed skill. Correct omissions within scope or report them.

Compare actual changes with permitted paths and the starting state, including pre-existing owner edits. Remove template prompts and check for conflicting assignments. [Check instruction loading](references/instructions.md) separately. Run [the audit](references/audit.md) for standard layouts. For a requested numeric cap use `--expect-workers N`. On custom layouts verify the relevant sources and checks directly.

Lead with the practical recommendation and its first trial in the owner's language. Include changed paths, actual checks, open choices and next action. Name only operations the evidence establishes. A version check cannot verify import or export. Reconcile later checks with the handoff. Separate setup from implementation and release readiness. Stop for setup alone. Start requested implementation only where prerequisites are met. An optional integration failure need not stall independent work.
