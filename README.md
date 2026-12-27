# AI Project Setup

**Turn one brief into a project design that another agent can pick up.** AI Project Setup is a portable Agent Skill for software, research and creative work. Before implementation, your agent investigates open questions, compares tools for the work you actually do and designs the workflow around your constraints. It records the decisions, evidence and next steps in Markdown, using your existing project records where they already work.

## Quick Install

Choose **one** method. For a project install, run the command in the target Git repository. The examples target Codex. Use `-a claude-code` with npx or `--agent claude-code` with GitHub CLI for Claude Code.

**npx** · Node.js 22.20+ or 24 LTS

```sh
npx -y skills@1.12.2 add berkayceylan/ai-project-setup --skill ai-project-setup -a codex -y
```

**GitHub CLI** · sign in with `gh auth login` and use a version with `gh skill`

```sh
gh skill install berkayceylan/ai-project-setup ai-project-setup --agent codex --scope project
```

**Codex skill-installer** · user-level install on macOS or Linux with Git and the bundled installer

```sh
python3 "${CODEX_HOME:-$HOME/.codex}/skills/.system/skill-installer/scripts/install-skill-from-github.py" --repo berkayceylan/ai-project-setup --path ai-project-setup --method git
```

**Claude Code plugin** · user-level install from this repository's marketplace on Claude Code 2.1.275+

```sh
claude plugin install ai-project-setup --marketplace berkayceylan/ai-project-setup
```

Use `/ai-project-setup:ai-project-setup` for the plugin. The standalone skill uses `/ai-project-setup`.

**Manual install** · [Download the latest skill ZIP](https://github.com/berkayceylan/ai-project-setup/releases/latest/download/ai-project-setup.zip) and extract its single `ai-project-setup/` folder into [your agent's skills directory](#platform-guide). Keep the folder intact. [Checksums](https://github.com/berkayceylan/ai-project-setup/releases/latest/download/SHA256SUMS) are available for the latest release.

Third-party installers can serve older instructions, omit files or [add an automatic rating request](https://github.com/agentskill-sh/ags/issues/14#issuecomment-8122332078). AI Project Setup never asks your agent to send ratings. If your copy contains an added feedback instruction or lacks `scripts/scaffold.py` or `LICENSE`, replace it with a clean copy from the GitHub release ZIP before use.

Reload your agent and ask it to use `ai-project-setup`. For a specific release, use its [versioned download](https://github.com/berkayceylan/ai-project-setup/releases) or add `--pin vX.Y.Z` to the GitHub CLI command. GitHub CLI tracks releases. npx and the Codex installer use the default branch by default. Avoid installing multiple copies.

[Quick start](#quick-start) · [Personal settings](#personal-settings) · [All options](#all-options) · [Project records](#project-records) · [Releases](RELEASING.md) · [Privacy](PRIVACY.md) · [License](#license)

## Quick start

**Start with your goal.** Tell the agent what you want to achieve, which decisions are settled and what it can decide on its own. You can leave the architecture and tool research to the agent.

Open your **target project** and try this prompt.

> Use ai-project-setup for a desktop photo organizer. Originals must stay untouched and the library must work offline. Recommend an architecture and show how we could recover from an interrupted import. Ask before writing files or using online tools. Setup only.

By default, project work uses English, conversation follows your language and the agent selects a browser and workers to suit the task. External worker providers are disabled. You can change these [preferences](#personal-settings) in the same request.

> Use the ai-project-setup skill for this Godot game. Chat in Spanish, keep project work in English, use two adaptive workers, no external providers and no browser. Work offline. Target Linux. Use defaults for the rest. Setup only.

A host without skill discovery can use the same request beginning with “Read and follow `/absolute/path/to/ai-project-setup/SKILL.md` in the current project.”

### What to expect from full setup

**If the direction is open**, ask the agent to research options, explain the limits of the evidence and recommend a way to test its choice.

> Use ai-project-setup. I want to make a local multiplayer game for a short museum session. I haven't picked a format. Research what could work on our equipment, recommend a direction and let me make the final choice. Prepare the project without starting development.

**If the specification is settled**, the agent keeps those decisions and investigates how to deliver them. For a game with a fixed engine and art direction, finding suitable models and preparing them for import are separate tasks. The agent could compare an asset catalog or MCP server with manual search, then propose a Blender conversion trial on one approved model. Check the source, permitted use, scale and materials before adopting the workflow.

**At handoff**, expect a [project design](ai-project-setup/references/architecture.md) that follows one real example from input to outcome. It should identify who does each step, which tasks can run in parallel, where approval is needed and what to do if a step fails. The agent proposes a first end-to-end trial and reports which checks actually ran, which tools remain unavailable and what still needs your decision.

Use `offline` to work from local evidence, or tool mode `audit` for research without configuring integrations. Setup alone stops before implementation.

### Start with an established project

Choose **New Project** to design a workflow from the brief, **Read-Only Assessment** to inventory existing workflows offline, or **Existing Project** to onboard in place or adopt selected capabilities. For zero writes, use an existing installation or install outside the target first.

> Use ai-project-setup on our documentary series. When a claim changes we lose track of affected takes and subtitles. Follow one claim through our current process. Recommend improvements, keep the existing production notes authoritative and add only missing navigation. Setup only.

> Use ai-project-setup in Read-Only Assessment mode. Identify the existing rules, task queue and approval gates. Report in chat only.

> Use Existing Project mode. Preview a handoff and evidence review for task alpha using my private record map. Report in chat only. No file changes or external actions.

> Create only a new handoff for task alpha. Link it to the current queue, source evidence and approval rules. Leave all existing files untouched and tell me where to start next time.

See [discovery, custom record mapping and incremental adoption](ai-project-setup/references/existing.md). Try it on synthetic data from a repository checkout with `python3 -B tests/existing_fixture.py /path/to/new-demo`. Pass the absolute path of [the example map](ai-project-setup/assets/records.example.json) to the helper. Keep the demo outside the checkout.

From the skill folder, try a read-only handoff on that demo.

```sh
python3 -B -S scripts/adopt.py /path/to/new-demo --mode existing --profile career-management \
  --map "$PWD/assets/records.example.json" --focus alpha --enable handoff --enable verification
```

The result keeps the original queue and points to one review. Before changing an existing workflow, [check for conflicts](ai-project-setup/references/existing.md#conflict-detection) with language, routing, approvals, external access and writable paths.

## Platform guide

Use the row for the active agent in your editor. Each directory below is relative to the **target project**. Copy the complete skill folder into it. For example, Codex should see `.agents/skills/ai-project-setup/SKILL.md`. Avoid a second `ai-project-setup/` wrapper when cloning the repository.

| Agent | Project directory | How to start |
| --- | --- | --- |
| Codex | `.agents/skills/` | `$ai-project-setup` |
| Claude Code | `.claude/skills/` | `/ai-project-setup` |
| Gemini CLI | `.agents/skills/` | Check `/skills list`, then ask it to use the skill by name |
| Antigravity | `.agents/skills/` | `/ai-project-setup` |
| OpenCode | `.agents/skills/` | `@ai-project-setup` in v2, or ask by name |
| VS Code with Copilot | `.github/skills/` | Choose the skill from the slash menu |

Check [platform-specific instructions and troubleshooting](ai-project-setup/references/platforms.md) before switching agents. Discovering the skill and loading a project's `AGENTS.md` are separate checks. The optional `agents/openai.yaml` supplies interface text for OpenAI clients. Other clients can use the same package unchanged.

For a new standard layout keep `AGENTS.md` as the source of project rules. For established projects preserve the existing authority. If a host misses it, follow [instruction discovery](ai-project-setup/references/instructions.md). Claude Code and Gemini CLI users can request an [optional one-line import](ai-project-setup/references/adapters.md). The default setup creates no host-specific files.

## Personal settings

**No configuration file is required.** For a one-time change, tell the agent. To reuse your choices across projects, create a private JSON file outside the repository. The following commands run from the root of a clone.

### macOS and Linux

```sh
export AI_PROJECT_SETTINGS="$HOME/.config/ai-project-setup/settings.json"
python3 ai-project-setup/scripts/settings.py --init "$AI_PROJECT_SETTINGS"
# Edit the file with your preferences, then validate it.
python3 ai-project-setup/scripts/settings.py --check
```

### Windows PowerShell

```powershell
$env:AI_PROJECT_SETTINGS = Join-Path $HOME ".config/ai-project-setup/settings.json"
py -3 ai-project-setup/scripts/settings.py --init $env:AI_PROJECT_SETTINGS
# Edit the file with your preferences, then validate it.
py -3 ai-project-setup/scripts/settings.py --check
```

Initialization refuses to overwrite an existing file. These environment variables apply to the current shell and its child processes. If your desktop agent runs separately, give it the absolute settings path in your prompt. You can also copy [the neutral example](ai-project-setup/assets/settings.example.json) manually.

A minimal file for someone who prefers French conversation, English project work and an offline workflow might look like this.

```json
{
  "chat": "French",
  "project_language": "English",
  "browser": "none",
  "agents": "off",
  "tools": "offline"
}
```

**Optional preset.** The [tr-firefox-neon example](ai-project-setup/references/tr-firefox-neon.md) selects Turkish conversation, English project work, a Firefox preference and an optional Gemini Neon route through T3 Code. Use it by name in a prompt, or initialize a separate editable copy.

```sh
python3 ai-project-setup/scripts/settings.py --init "$HOME/.config/ai-project-setup/personal.json" --preset tr-firefox-neon
```

Select the new file with `--settings PATH`, set `AI_PROJECT_SETTINGS` to its absolute path, or tell your agent which file to use. No provider is contacted by creating a file. The route requires an available connection and authorization for the data involved.

## All options

Every field is optional. For a new project, explicit choices override a selected preset, local preferences and the built-in defaults. On refresh the agent preserves existing project decisions unless you ask for a change.

| JSON field | Default | What you can change |
| --- | --- | --- |
| `chat` | Match the owner | Language for conversation |
| `project_language` | `English` | Language for authored work, worker briefs and handoff content |
| `agents` | `adaptive` | Choose per task, use the `same` model or turn workers `off` |
| `parallel` | `auto` | A positive worker cap or `off` for sequential work |
| `worktrees` | `auto` | `required` for isolated parallel writes or `off` |
| `mode` | `balanced` | `economy`, `quality` or `custom` |
| `order` | Empty | Ordered array of eligible worker IDs for custom mode |
| `max_retries` | `1` | Nonnegative retry count |
| `external` | `none` | A named preferred route, subject to permission and availability |
| `browser` | `auto` | `none`, a preferred browser with fallback or a required browser |
| `tools` | `setup` | Online discovery and authorized configuration, `audit` for read-only tool checks, or `offline` for local checks |
| `context_words` | `600` | Positive word limit for context extracts |

Private chat, browser, provider names and model order from your settings file stay out of generated project instructions. Project language and operational rules are shared. Passing personal values as explicit scaffold flags makes them project choices. Keep credentials and billing data out of settings and project records.

The settings, scaffold, context and routing helpers accept `--settings PATH` before falling back to `AI_PROJECT_SETTINGS`. The router keeps a local offline setting in force even if a task requests network access. For a preview, run the following command against an existing directory. Leave off `--write` to avoid changes.

```sh
python3 ai-project-setup/scripts/scaffold.py /path/to/project \
  --goal "Build a desktop catalog" --profile rust-desktop \
  --project-language English --choice "Target platform=Linux"
```

The helper creates initial Markdown in English. The agent completes it in the chosen language, preserving machine-readable labels. The scaffold protects existing files from automatic replacement. For a refresh, specify which existing records the agent may edit.

## Project records

The agent chooses a structure around how the work is done. A production team might navigate from a cue to a reviewed take and its release decision. A desktop app may need to explain where state lives and how to recover it after an interrupted save. Existing projects can keep their entry points, scoped instructions, queues and records.

The standard scaffold remains available when it fits or you ask for it. Its CLI creates the following five records. Commands that read standard fields expect those paths and headings. On custom layouts follow the project links directly or use a [private record map](ai-project-setup/references/existing.md#custom-record-mapping) for supported reads. A package upgrade never migrates your workspace automatically.

| File | Purpose |
| --- | --- |
| `AGENTS.md` | Where to start, how to delegate and which rules apply |
| `docs/ai/PROJECT.md` | How the work fits together, important choices, key files, checks and decisions |
| `docs/ai/WORK.md` | Active assignments, dependencies and acceptance checks |
| `docs/ai/HANDOFF.md` | Latest result, failed attempts, next action and verification |
| `docs/ai/TOOLS.md` | Dated evidence of working and unavailable capabilities |

The skill combines [12 project profiles](ai-project-setup/references/profiles.md). Rust desktop, games, video, web, mobile and machine learning can be combined with [research, document management, personal knowledge, career management, content production and business operations](ai-project-setup/references/profiles/non-code.md). Other projects can use general setup. Add project-specific constraints in the prompt or through repeated `--choice "Key=Value"` arguments.

### Everyday changes

Keep the current project instructions in context. Before editing, resolve any missing choices, approval limits and scoped rules. For a small patch, inspect the affected code, check the saved diff against the prior state and run the nearest meaningful test in quiet mode when permitted. Open additional records for an unresolved question. Honor mandatory project checks and expand on failures or changed dependencies.

For long standard records, use the [context reader](ai-project-setup/references/context.md#read-less-on-each-turn) in the installed skill's `scripts/` directory. Choose the command for the missing information.

| Need | Optional command from the project root |
| --- | --- |
| Standard choices, constraints and workflow checks | `python3 "$SKILL_DIR/scripts/context.py" . --task rules` |
| Named task, active decisions and current verification | `python3 "$SKILL_DIR/scripts/context.py" . --focus TASK` |
| Checks to rerun or confirm | `python3 "$SKILL_DIR/scripts/verification.py" . report --task TASK --impact` |

Set `SKILL_DIR` to the installed skill folder and replace `TASK` with the task ID. Supply applicable environment labels for [tracked verification](ai-project-setup/references/verification.md#resume). Inspect missing rules at their source. When syncing [tracked criteria](ai-project-setup/references/requirements.md), `--if-changed` preserves the revision for identical values. Existing project instructions stay unchanged until you approve a scoped refresh.

### Return to an existing project

- **Resume a named task** — “Go back to Linux packaging, even if the last session worked on the UI. Ask me if more than one task matches.” Use [per-task checkpoints](ai-project-setup/references/tasks.md) for separate sessions. A single activity needs no additional files.
- **Inspect only** — “Use the ai-project-setup skill to audit this repository offline. Report blockers without changing files.”
- **Refresh** — “Change the project to use one worker. Keep the rest of the workflow and all progress.”
- **Switch agents** — “Prepare a handoff. Have a fresh agent identify the next action without reading our chat.”

An audit-only request leaves the repository untouched. Setting `tools` to `audit` during setup still allows the setup records to be written.

### Resume without the previous chat

A single project can keep using the five records above. No migration is required. Add [task checkpoints](ai-project-setup/references/tasks.md) when sessions work in parallel. For example, ask “Resume Linux packaging as a reviewer. Show the acceptance checks, which results still hold and which fixes only existed on the last machine.”

- Locate newly arrived records with `discovery.py ROOT --sources desk`. Check the actual owner and effective approval before acting. A filename date is a hint.
- For a short managed resume, `context.py ROOT --strict` returns the complete handoff and shared policy or asks for expansion. Preview a limit with `audit.py ROOT --resume-budget 240`. Existing project instructions remain unchanged until you approve a refresh.
- Add `--expand-to N` to a strict resume, named brief or release summary to allow required material up to an explicit word ceiling. For incomplete discovery use `discovery.py ROOT --deep` or `profiles.py ROOT --deep` and inspect remaining coverage gaps.
- [Role-specific briefs](ai-project-setup/references/context.md) reserve the shared rules first. A brief stops if the required context cannot fit.
- [Short check output](ai-project-setup/references/verification.md#short-check-output) keeps the shell status visible and flags empty selections. The optional helper reads a supplied log without executing anything.
- For [stronger evidence](ai-project-setup/references/verification.md#verify-the-request), optionally require changed output bytes or a known digest and record the actual exit code and test count. A zero-test run cannot establish a pass when reported.
- [Verification records](ai-project-setup/references/verification.md) compare declared inputs and environment labels. An interrupted rebuild preserves the earlier pass as history. An unrelated passing check can still be reused.
- [Decision records](ai-project-setup/references/decisions.md) keep a fix, its rationale and when to reconsider it together. Record a local override once and reassess it after switching machines.
- For [release notes](ai-project-setup/references/context.md#targeted-checks-and-release-notes), `context.py ROOT --task release` selects active unreleased changes in the work log along with shared policy. Reconcile this list against actual changes.
- [Edit text safely](ai-project-setup/references/verification.md#safe-text-edits) with a literal patch or an optional staged replacement that checks both revisions.
- [Verify a saved result](ai-project-setup/references/verification.md) with observed exit status, test selection or changed artifact bytes. For a sensitive UTF-8 replacement, preview both revisions with `safe_edit.py ROOT PATH --staged REVIEW_FILE`. After any editor saves, use `--verify --sha256 HASH` to compare the result with your reviewed digest. A short log excerpt cannot prove that the correct check ran.
- [Check dispatch limits](ai-project-setup/references/routing.md#dispatch-and-current-reviews) against active workers, carry open owner decisions forward and match mandatory reviews to the current task and revision.
- [Check a worker handoff](ai-project-setup/references/routing.md) using the actual return and the lead's review. After a host change, `audit.py ROOT --expect-workers 2` checks a requested two-worker limit in standard instructions.
- [Rehearse a handoff](ai-project-setup/references/transfer.md) using a fresh reader and a repeatable offline exercise. Compare its answers with the current files.

### When requirements change

A build succeeds. Later you ask for a clean-machine launch test, then change the target distribution. [Track that criterion](ai-project-setup/references/requirements.md) as a separate revision. The build remains reusable if its inputs, output and build environment match. [Check the impact](ai-project-setup/references/verification.md) with `report --impact` to see which checks still apply and which need new evidence.

- Replace or retire [a workaround](ai-project-setup/references/decisions.md) while preserving its original rationale. Run [the memory audit](ai-project-setup/references/audit.md) with `--memory` to inspect references, decisions and completion evidence.
- Measure a standard or focused brief with `--cost`. Compare actual token use across completed work, including corrections. A larger package can produce the same daily context. Large projects can use a [private, disposable index](ai-project-setup/references/context.md). No additional setup is required for a small project.
- [Rehearse both roles](ai-project-setup/references/transfer.md) after changing machines or requirements. The offline exercise uses synthetic checks. Live agents and real product builds require separate validation.

## Working across hosts

[Check session capabilities](ai-project-setup/references/capabilities.md) again after switching agents. A [session plan](ai-project-setup/references/fallbacks.md) can limit work to verified controls without changing saved preferences. A missing dispatcher leaves unpinned work with the lead. A required model stays blocked until available. Use the [read-only audit](ai-project-setup/references/audit.md) with `--host` to check instruction discovery separately.

## Runtime and verification

The Markdown workflow works offline without Python. Optional helpers use Python 3.9+ and the standard library. Git isolation needs a Git installation with worktree support. External integrations are opt-in. The core workflow never installs them automatically.

The test matrix covers Python 3.9 on Linux and Python 3.14 on Linux, macOS and Windows. It exercises file handling and helper behavior. Live agent capabilities must be checked in the target session. See the [release guide](RELEASING.md) for package checks and host limits.

The host provides [tool access](ai-project-setup/references/tool-checks.md), [worker dispatch](ai-project-setup/references/routing.md) and live quota or cost evidence. The helpers can [plan independent tasks](ai-project-setup/references/parallel.md), create approved worktrees and [audit records](ai-project-setup/references/audit.md). They cannot grant permissions or connect accounts by themselves.

Run the suite from the repository root.

```sh
python3 -m unittest discover -s tests -v
```

## License

[BSD-3-Clause-Attribution](LICENSE). When redistributing the skill, including a modified version, retain the required notices and the following acknowledgment. Using the skill alone does not require adding a credit to every project you create. See the [SPDX license entry](https://spdx.org/licenses/BSD-3-Clause-Attribution.html) for the standard terms.

> This product includes software developed by the AI Project Setup project (https://github.com/berkayceylan/ai-project-setup).
