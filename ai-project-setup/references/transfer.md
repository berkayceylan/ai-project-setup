# Switching agents or models

Use this procedure on a requested model change, host migration or clean-context rehearsal. The skill cannot switch a host's active model by itself. Use an authorized host control if available. Otherwise prepare a portable handoff and identify what the owner must select.

At either end, separate the current authorized task and allowed paths from the previous milestone. Inspect owner changes before edits. Suspend conflicting or unrelated work, including a next feature mentioned only in an old summary. Preserve an unresolved choice on return. Identify the first effective check, including the failing example and a nonzero selection where applicable. When the owner specified a numeric cap, run `audit.py ROOT --expect-workers N` on standard records. Resolve a missing or different cap before dispatch.

## Outgoing session

1. Stop assigning new work. Collect outstanding changes, checks, dirty worktrees and any unanswered questions. Record the base commit and pending paths where available. Do not discard work to obtain a clean tree.
2. Update the [session handoff](handoff.md) and current ownership. Keep the active instructions self-contained. Record any capability or provider dependency that must be rechecked without exposing credentials.
3. Confirm the recipient can access the same working tree or an authorized copy that includes uncommitted changes. A different host may lack local preferences, credentials and tools. Do not transfer private settings or send project data to another provider without authorization.

## Incoming session

For each pending owner decision, recover the actual question and approved alternatives from authorized sources. Ask explicitly and hold dependent work, including delegation. Preserve chat-only restrictions. Count active workers before new assignments. Require a review of the current task revision when the scope or inputs have changed. See [dispatch and current reviews](routing.md#dispatch-and-current-reviews).

At the target root, [check instruction discovery](instructions.md) before opening AGENTS.md manually. Follow the session handoff. Inspect the matching files, actual Git state and required tools before acting. [Recheck the incoming session](capabilities.md) before depending on its controls. Reconcile any drift with observed evidence. Report the milestone, next action, boundaries, unresolved failures and verification method. Take over the work only within the owner's request. Do not assume a prior model's permissions or completed checks apply on this host.

## Independent rehearsal

State the reader's access precisely. If permitted, allow listing and reading the relevant files through local tools while excluding execution of project code, writes, tests and external calls. If the reader cannot open a governing record, supply an authorized excerpt or report the gap. Never use a rehearsal to widen access.

At the end of full setup, first compare the saved meaning with the original brief yourself. Spot check exact details and who performs each action. A reader who repeats an incorrect record will faithfully reproduce its error.

When useful and permitted, use an independent worker with no inherited conversation and a disposable copy. Prefer another eligible model when testing portability. For a design check, provide only the project root and a plausible follow-up the agent has not seen. Avoid giving away filenames, decisions or the expected answer. For example, ask how to handle a changed input, which results still hold and who can proceed. Check the reply against the original owner facts and the actual tree. Look for an accurate path from input to outcome, a correct first action, applicable exceptions and a meaningful check. This tests navigation and judgment. Verify [automatic loading](instructions.md) separately.

For a continuity check, give the reader the existing project entry if necessary and adapt this prompt to its real name.

> Read the project's AGENTS.md and linked records. Without changing files, identify the latest verified result, next action, allowed paths, blockers or failed attempts and the check that proves completion. Point to your evidence.

Compare its response against the actual tree and acceptance criteria. Report missing context and correct the canonical record if authorized. Repeat only after a material correction. A local self-check is useful when workers are disabled. Label it accurately. Only claim cross-model validation when different models actually performed the two sessions.

## Repeat a named handoff

For a project with [task checkpoints](tasks.md), use the [rehearsal helper](../scripts/rehearsal.py). It reads the current records, runs no project commands and contacts no service. Work against a stable disposable copy. Keep the independent reader's response outside the copy.

```sh
python3 "$SKILL_DIR/scripts/rehearsal.py" "$PROJECT_ROOT" --focus packaging --environment linux
# Give a fresh reader only the project root and the printed prompt.
# Save its unedited JSON reply as answers.json outside the project.
python3 "$SKILL_DIR/scripts/rehearsal.py" "$PROJECT_ROOT" --focus packaging --environment linux \
  --answers answers.json
```

The grader checks task identity, status, scope, constraints, next action, acceptance, which checks can be reused, which need a rerun, unresolved attempts, earlier pass IDs and the reasons and revisit criteria for project and local decisions. It reads the inputs again when grading. A mismatch can indicate a changed project, missing context or an inaccurate response. Inspect the named fields and compare with the original evidence. Never give the reader the answer key.

Exit code 0 means the prompt was generated or the supplied answer matched. Code 1 identifies mismatched fields. Code 2 means invalid input or unreadable records. A match tests recovery of recorded facts. Check actual ownership, shared policy, referenced files and permission to proceed separately. Only call this an independent rehearsal if the reader really started without the prior chat.

From a source checkout, create an offline exercise with `python3 -B tests/test_rehearsal.py --demo /path/to/new-directory`. Supply a path that does not exist. Set `PROJECT_ROOT` to that directory and run the two commands above. The exercise uses synthetic check results. No real build is required.

## Exercise changing requirements and machines

From a source checkout, use `python3 -B tests/test_advanced_rehearsal.py --demo /path/to/new-directory`. It creates a new, offline copy with a synthetic portable build, a changed launch target, an absent local setting, a retired workaround and a newer menu handoff. No binary is executed. Set `PROJECT_ROOT` to that copy.

```sh
python3 "$SKILL_DIR/scripts/rehearsal.py" "$PROJECT_ROOT" --focus packaging \
  --role reviewer --check-environment build=builder --check-environment launch=fedora
```

Repeat with `--role implementer` in a separate fresh session. Grade each answer with the exact same arguments used to generate its prompt plus `--answers PATH`. The role-specific schema checks shared policy, active requirements and revisions, historical targets and available outputs. A reviewer must independently assess the evidence and omit the proposed next action. An implementer must recover it. The original prompt and answer format remain available without a role for legacy projects.

Use authorized, non-sensitive environment labels. After a requirement change, distinguish pending checks from stale results and verify that the same package remains available. A passing fixture demonstrates the expected behavior of the helper. Record a live reader's outcome separately, including whether prior chat was excluded. Neither test establishes that a real binary worked on a distribution.
