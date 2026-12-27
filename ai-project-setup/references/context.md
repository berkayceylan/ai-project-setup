# Personal defaults and context

## Configure before starting a project

Use [the settings helper](../scripts/settings.py) to create a private JSON file outside project folders. This step is optional. The neutral [example](../assets/settings.example.json) uses English project work, matching chat, automatic browser selection and no external worker. To copy an opt-in example instead, add `--preset tr-firefox-neon` to the creation command. Never assume a provider is enabled because a profile names it.

```sh
export AI_PROJECT_SETTINGS="$HOME/.config/ai-project-setup/settings.json"
python3 "$SKILL_DIR/scripts/settings.py" --init "$AI_PROJECT_SETTINGS"
# Edit the file in your text editor, then validate without showing its values.
python3 "$SKILL_DIR/scripts/settings.py" --check
```

With no Python, ask for preferences in chat or give the agent the path to your copy of the JSON. Ask for the missing workflow choices together. Only create a settings file when the owner requests one. Never overwrite an existing profile during initialization.

## Use the right file

The settings, scaffold, context and routing helpers accept an explicit `--settings PATH`. Otherwise they use the absolute path in `AI_PROJECT_SETTINGS` if configured. Without either, the helpers use their own defaults. Check whether a desktop host inherits terminal environment variables. When in doubt, provide the path directly. Do not select settings by searching a repository.

All keys are optional. The [setup table](setup.md) describes the project choices. Use `context_words` for the extract budget and `order` for private worker identifiers in [custom mode](routing.md). The reader prints supplied fields only when run without `--init` or `--check`. Keep that output local. Never store credentials in JSON.

## Separate local and shared values

When scaffolding, pass the selected settings file directly. Do not repeat its private chat, browser or external route values as CLI flags. Explicit flags become shared project instructions. Describe tool checks by capability when personal names would reveal private preferences. Keep local settings paths, model order, account details and private subscription information out of project files.

Project language, worker policies, retry caps and tool modes can be shared. Apply the local chat language and browser preference in the current session. A personal model preference never grants authorization. Keep external calls disabled unless a route and the data involved are explicitly authorized.

## Read less on each turn

In an ongoing session, act on the current request with its governing rules, target and nearest effective check. Skip setup and broad tool discovery. A material change calls for [following its dependencies](decisions.md#follow-the-effect-of-a-change). After a gap or compaction, recover the active assignment and authority first. Reconcile stale summaries with current sources.

Choose the smallest sufficient source. In an approved standard layout with a long project map, `python3 "$SKILL_DIR/scripts/context.py" . --task rules` selects active level-two `Project choices`, `Shared constraints` and `Workflow checks`, including subsections. It opens only PROJECT.md among the project records. Missing or oversized policy requires direct inspection or an approved larger budget. This view cannot discover differently named rules, nested instructions or separate owner approvals. Check them independently. A current supplied rule or a short source section usually costs less.

For a known task, `--focus TASK` already provides the checkpoint revision, decisions and verification status. Use it directly. List candidates only to resolve uncertainty. For actions or provenance alone choose the [verification report](verification.md#resume). Pass current environment labels. Resolve missing evidence instead of treating an empty report as a pass. Use native equivalents on custom layouts and when the installed helper is unavailable.

After reading applicable instructions, start with the record for this task. [The context reader](../scripts/context.py) returns whole Markdown blocks, flags omissions and skips archived sections. It counts whitespace-delimited content words, excluding its own notes. An explicit `--budget` overrides `context_words`, which defaults to 600. Open the relevant source section if the extract omits a needed constraint.

```sh
python3 "$SKILL_DIR/scripts/context.py" "$PROJECT_ROOT" --task delegate --budget 400
```

Use `resume` for current state, `plan` for project locations and decisions, `tools` for access checks and `delegate` for work boundaries. Give each worker its scope, constraints, inputs, acceptance check and relevant excerpts. Avoid copying chat history or entire tool logs.

Use explicit headings such as `Archive`, `History` or `Historical notes` for old entries. The reader skips their nested sections too. A feature heading such as `Search history` stays active. Put literal HTML comment markers in backticks or a code block. For indented code, leave a blank line and indent four columns beyond the surrounding list or paragraph. Tabs advance to the next four-column stop. The [Markdown reader](../scripts/markdown_records.py) keeps these examples in extracts and checks for active text outside code blocks and comments.

When active records exceed the useful budget, extract completed milestones into dated Markdown under `docs/ai/archive/`. Preserve evidence, fix relative links and link the archive from its former location. Verify the copy before removing completed entries from active records. Keep open blockers and current decisions accessible. Split growing reference topics by task and link them from the project map. Before compaction, session end or a model switch, persist the next action and pending checks.

## Limit repeated output

For a known path and symbol, start with the relevant section. Reuse previously inspected content only while it is still current. Check new, untracked and user-edited paths before assuming a cached view still applies. Refresh on compaction, external edits, changed instructions or worker return. Review the complete relevant change before integration, including shared callers. Keep the pre-edit state distinct from the original commit.

Prefer concise native test output. Review failures, skipped checks and unexpected counts. Preserve status when filtering output. Use the [optional log reader](verification.md#short-check-output) only when a large log warrants it. Short output that triggers repeated searches can cost more than a complete small result.

## Resume with an intact checkpoint

When an approved ceiling is available, use `--budget 240 --expand-to 1200` with `--strict`, `--focus TASK` or `--task release`. These numbers illustrate a starting target and a hard ceiling. Never raise an explicit owner limit without approval. The reader budgets required content first and expands only by the missing amount. Optional task references stay within the initial target. A managed resume needs the complete checkpoint. An expanding release requires active policy and all active unreleased entries. If required material cannot fit, no partial brief is returned. Read the indicated sources directly. Without `--expand-to` the existing fixed limits and omission warnings still apply.

For an ambiguous continuation on the managed layout, run `context.py ROOT --task resume --strict` if the helper is available. It returns shared policy and the entire managed handoff or exits 2 without a partial brief. Test a proposed content limit with `audit.py ROOT --resume-budget 240`. This is a trial value. The default remains 600 words and explicit settings still apply. Read applicable instructions separately. The check cannot establish freshness, infer custom policies or clear an approval.

For a custom layout or a failed check, read the equivalent sources directly. Confirm unresolved decisions, failed checks and permitted paths against the current tree. Use the work record for gaps and the relevant tool entry for changed capabilities. For a self-contained edit skip the handoff unless a governing instruction or an unresolved dependency requires it.

## Hand off a named assignment

The lead checks the worker's actual access. A focused brief includes standard Workflow checks where present. Add missing scoped rules, current owner limits and relevant acceptance exceptions. For an inaccessible source, supply a permitted excerpt with its revision and scope. Ask for the check and any unresolved dependency in the return. If the rule cannot be shared or verified, keep that part local or pause it. A status of active alone grants no permission.

Read applicable AGENTS.md files directly. The reader reserves any active `## Project choices` and `## Shared constraints` sections of PROJECT.md on every route. Put cross-task requirements there, including limits on tools and editable paths. Keep unrelated choices under other headings. For older layouts, inspect the equivalent sections manually.

```sh
python3 "$SKILL_DIR/scripts/context.py" "$PROJECT_ROOT" --focus packaging --role implementer
python3 "$SKILL_DIR/scripts/context.py" "$PROJECT_ROOT" --focus packaging --role reviewer
```

Both briefs include the selected task's scope, status, constraints and acceptance checks. An implementer gets the current action and task decisions. A reviewer gets a read-only assignment without the author's proposed next step or conclusions. Supply the actual diff and required evidence separately. If a reference is omitted, read it at the indicated source. If the required material exceeds the budget, increase `--budget` or read the original records before proceeding. Never trim a constraint to fit.

## Measure the selected context

Use `--cost` with a standard route to report record words, budget, the number of notes and the complete rendered brief in UTF-8 bytes and whitespace-delimited words. The JSON goes to stderr. A longer source file can yield the same brief. Measure actual model usage separately, including follow-up calls and retries. Compare results only alongside delivery quality and retained constraints. File counts, line counts and ZIP sizes have no independent targets.

For a named task, add `--cost` to print a JSON report on stderr without changing the brief. `available` counts decision records and verification runs. `read` counts the ones opened for routing or content, `relevant` includes matching history, and `inactive_decisions` counts superseded or retired choices for that task. A run counts once even when both its start and finish are read. These counts exclude filesystem metadata checks, the project map, task files, requirements and the source inputs hashed for verification. `words` counts the emitted record content against `budget`. These are not provider token estimates.

When unrelated records dominate, optionally build a [local index](../scripts/memory_index.py) outside the repository. Use a new private file. Only load an index you generated and control. It contains task identifiers and file metadata fingerprints. Never accept one from a project or another agent.

```sh
python3 "$SKILL_DIR/scripts/memory_index.py" "$PROJECT_ROOT" "$HOME/project-lookup.json"
python3 "$SKILL_DIR/scripts/context.py" "$PROJECT_ROOT" --focus packaging --role reviewer \
  --index "$HOME/project-lookup.json" --cost
```

The index routes reads to matching tasks. Source records still determine which decisions and checks apply. The reader checks file identity, size and timestamps across the inventory. Missing, damaged or stale caches fall back to a scan. Generate a fresh file after changes. Use a full scan for an integrity audit or on storage with unreliable timestamps. No project needs an index to resume.

The full memory audit and verification report reuse task or requirement filename listings within one invocation. They check directory metadata before reusing a listing and validate each record as they read it. The listings stay in memory.

## Targeted checks and release notes

For ongoing CLI work, keep these rules in the existing project entry point when authorized.

> Use the current entry point and nearest effective check. Choose quiet output before running when permitted. Preserve command, exit, counts, skips and failure details. Check requested variants, a counterexample and affected callers. Inspect the saved change against the pre-edit state. Read uncovered sections or new files directly. Reuse current evidence. Expand on failure, shared changes or project requirements. For release notes, compare user-visible changes and fixes since the last release against the saved entry. Flag gaps.

Read related symbols and their test fixtures in one pass. Check realistic invocations, including output, status and a negative case. Prefer the configured suite's concise mode when permitted. Preserve required commands and rerun after changes. Open the full failure before guessing at a fix. Avoid duplicating an already current small test run merely to print a different summary.

When preparing a release, start from the last published boundary. If the project tracks user-visible deltas in `docs/ai/WORK.md`, use a level-two `Unreleased` or `Unreleased changes` heading. At normal handoffs keep brief entries for changes, compatibility and fixes since that boundary. Reuse an existing canonical changelog where available. Do not duplicate it or add a new per-turn log.

`context.py ROOT --task release` reads the matching active sections and shared project policy. It never runs project commands. Expand omissions at the source. Confirm coverage against the applicable history, examples and current behavior, including fixes outside the command's help output. Check version identifiers together. Compare the saved release entry with that inventory. Disclose missing evidence.
