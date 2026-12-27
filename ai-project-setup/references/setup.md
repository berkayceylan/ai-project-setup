# Project setup options

Honor the current request and applicable instructions. When the owner names a settings file or sets `AI_PROJECT_SETTINGS`, read [local defaults](context.md) before asking questions. For a new project apply the current request, a specifically selected preset, local defaults and built-in defaults in that order. On refresh keep recorded project choices unless asked to change them. Respect the project's governing instructions and resolve any conflict explicitly. Apply the optional [tr-firefox-neon preset](tr-firefox-neon.md) only when selected. The preset's name and local preferences stay out of shared records by default. Never infer provider consent from a language, a browser or an installed app.

Before searching online, delegating, configuring or writing, resolve the applicable workflow choices. In interactive setup, offer the unresolved preferences together in the owner's language. Include any decision needed to scope the work now. Let the owner accept them in one reply or change individual fields and wait for their answer. Skip the preference prompt when choices are known or the owner requested defaults or unattended setup. A preview stops before any project or integration changes. Do not propose online access or worker delegation when disabled.

Use the brief and current sources first. Ask about a missing constraint when different answers would change what is viable, permitted or safe to undo. Distinguish an example from a mandate using the owner's language. If unclear, keep the stated method available and present a consequential alternative before switching. Make reversible decisions the owner delegated, explain important assumptions and bring back unresolved tradeoffs after research. Never infer permission from a default or silence. An open direction can itself be the research assignment.

> I'll keep project files in English and match your chat language. I propose adaptive subagents, no external providers, automatic parallelism, automatic browser selection and online discovery with authorized setup. Accept these defaults or name any changes. If you have a target platform in mind, include it too.

| Choice | Default | Other options |
| --- | --- | --- |
| Project and worker language | English | Set `project_language` or `--project-language` |
| Owner chat | Match the owner's language | Any named language |
| Subagents | `adaptive`, choose per task | `same` model or `off` |
| Cost and retries | `balanced`, one retry per task | `economy`, `quality`, `custom`, or a nonnegative retry cap |
| External providers | `none` | Explicitly allowed routes for adaptive mode |
| Parallel workers | `auto` for independent work | A positive cap or `off` for sequential work |
| Git worktrees | `auto` for substantial independent edits | `off` or `required` for parallel writes |
| Browser | `auto` when needed | Prefer or require Firefox, Chrome, internal, another browser, or none |
| Tool setup | `setup` | `audit` for research without configuration, `offline` for local checks only |
| Project choices | Existing constraints | Any meaningful key and value, such as export platform or offline rendering |

For `--mode custom`, pass `--settings` with an `order` array of eligible worker IDs. Keep this order private and record the local dependency. Resolve a missing order before dispatch. Include `--max-retries N` to change the retry limit.

Apply the resolved choices during setup and future work. For a request allowing up to N workers when useful, keep `--parallel N` and the requested delegation policy, including when setup uses no workers. Verify the saved entry against the request with `audit.py ROOT --expect-workers N`. Never derive the cap from current usage. State assumptions. Defaults grant no new permissions. With workers off, disable parallel and external delegation. With the same model selected, omit external routes. In offline mode, make no external calls even if a preset allows them for later use.

## Write the handoff

Start from the [agreed design](architecture.md). For each important task, follow the route a new agent will need from the entry to the responsible source, decision, work item and proof. Reuse an existing page, section, queue or design record when it already owns the information. Add only missing connections or authorized records. Split material when audience, access, update frequency or responsibility differs. A shared fact has one home. Link to it where needed. Keep local-only choices and restricted content out of shared guidance.

For an existing workspace, [adopt in place](existing.md#incremental-adoption). For new work, choose portable names from the domain. Use the standard five records when they serve the work or the owner requests them. A custom arrangement can serve the same purpose with different sections and files. A reader should be able to navigate it directly without a private mapping or helper.

Before writing, distinguish records you may consult, create or change. Under a new-files-only request, point from each new note to its sources. Never add a return link to the original. Treat untracked and partially completed records as existing files. Check each intended path immediately before writing. Prefer a create-only operation such as [safe edits](verification.md#safe-text-edits) with `--expect new`. Stop that write and reconcile if a destination already exists.

Confirm the expected changes and how to undo them. Reuse valid records, repair only authorized gaps and leave complete work unchanged. Verify supporting records before publishing new navigation. Use [safe edits](verification.md#safe-text-edits) for authorized updates. After an interruption inspect each destination and recheck the route from the saved handoff.

For generated and handwritten entries, point directly to the sections containing active choices, scope limits and approval gates. Require the agent to resolve missing applicable rules before editing, even for small requests. Reuse supplied current instructions. Route a self-contained change to its target and nearest check. Reserve the handoff for continuation and work or tool records for gaps. Verify with a real exception absent from the task prompt.

Prefer existing canonical records. Keep applicable rules and a clear route to task-specific material in root `AGENTS.md`. Use relative links for details. Keep permissions, ownership and verification requirements intact regardless of length. Check actual host loading after significant growth. Preserve existing instructions and scoped files. Keep vendor-specific files out of the default layout. Only add an [optional one-line import](adapters.md) when explicitly selected. Never replace user work wholesale. Resolve real conflicts with the owner before changing their rules.

## Standard layout

Use [the scaffold helper](../scripts/scaffold.py) for new standard records on free paths. It checks each new file against the rendered bytes before proceeding and creates the entry last. A failure can leave partial files. Inspect them before continuing. In this example, `SKILL_DIR` is the directory containing SKILL.md and `PROJECT_ROOT` is the target repository. Substitute the actual paths and resolved choices. Omitting `--write` previews all initial files without changes.

```sh
python3 "$SKILL_DIR/scripts/scaffold.py" "$PROJECT_ROOT" \
  --goal "Build a Godot puzzle game for desktop." --project-language English \
  --agents adaptive --parallel 2 --external none \
  --browser auto --tools setup --choice "Export target=Linux" --write
```

The helper takes single-line values in the project language and repeated `--choice "Key=Value"` arguments. It creates initial English scaffolding and records the language policy. It performs no translation, discovery or installation. Write the finished project prose and worker briefs in the selected project language. Preserve fixed audit labels, status values, field names and Markdown paths so helpers can read them. If Python is unavailable, fill the templates directly. Never bypass a symlink refusal by writing through the link.

On an existing project, merge only missing or changed guidance. Replace the entire superseded rule, including any old fallback in the same paragraph. Check every linked record for conflicting active values. A change to chat language replaces language matching without changing the project language. Leave unrelated edits, completed history and unchanged files intact.

For hand-written instructions, use the [daily instructions](../SKILL.md#what-authorized-setup-must-leave-behind) in the approved entry. Give the real location of constraints, current work and evidence. Include the native check or a manual acceptance step. On long standard maps mention `context.py . --task rules` when installed. Keep a direct route usable without Python. Verify the saved text against the owner's language, limits, workflow and access choices, including any narrower scope. Do not add a competing entry or copy standard paths into a custom layout.

Complete the records before reporting success, adapting names and links to the repository. Check the actual generated instructions in a clean session. A small edit should go straight from applicable rules and protected choices to its target. A continuation needs a current checkpoint. Keep the four links conditional, with changing milestones in the work record. For older setups propose a targeted routing diff and preserve user sections. A package upgrade alone leaves existing instructions intact.

- [AGENTS.md](../assets/AGENTS.md.tmpl) routes future agents to the right files and records the language, delegation, parallel ownership and handoff rules. For enabled workers insert [delegation rules](../assets/DELEGATION.md.tmpl) at the workflow slot. With workers off, state that the lead works alone. Remove instructions for unused modes. Keep the finished project usable without this skill.
- [PROJECT.md](../assets/PROJECT.md.tmpl) explains the [project design](architecture.md) in the team's terms. Follow the main workflow across roles, boundaries, evidence and recovery. Map actual tasks to files, constraints and checks. Link existing decisions. Mark proposals and untested commands clearly. For new projects state what has yet to be created.
- [HANDOFF.md](../assets/HANDOFF.md.tmpl) captures the actual checkpoint after setup. Follow [the handoff procedure](handoff.md).
- [WORK.md](../assets/WORK.md.tmpl) records the current milestone, last checked outcome, blockers and next action. Identify independent tasks, owners or unassigned scopes, prerequisites and acceptance checks. Make shared-file integration a dependent step. A plan alone does not mean a worker ran.
- [TOOLS.md](../assets/TOOLS.md.tmpl) records dated capability checks, sources, limitations, alternatives and any action needed from the owner.
