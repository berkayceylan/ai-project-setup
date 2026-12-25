# Switching agents or models

Use this procedure on a requested model change, host migration or clean-context rehearsal. The skill cannot switch a host's active model by itself. Use an authorized host control if available. Otherwise prepare a portable handoff and identify what the owner must select.

## Outgoing session

1. Stop assigning new work. Collect outstanding changes, checks, dirty worktrees and any unanswered questions. Record the base commit and pending paths where available. Do not discard work to obtain a clean tree.
2. Update the [session handoff](handoff.md) and current ownership. Keep the active instructions self-contained. Record any capability or provider dependency that must be rechecked without exposing credentials.
3. Confirm the recipient can access the same working tree or an authorized copy that includes uncommitted changes. A different host may lack local preferences, credentials and tools. Do not transfer private settings or send project data to another provider without authorization.

## Incoming session

At the target root, [check instruction discovery](instructions.md) before opening AGENTS.md manually. Follow the session handoff. Inspect the matching files, actual Git state and required tools before acting. [Recheck the incoming session](capabilities.md) before depending on its controls. Reconcile any drift with observed evidence. Report the milestone, next action, boundaries, unresolved failures and verification method. Take over the work only within the owner's request. Do not assume a prior model's permissions or completed checks apply on this host.

## Independent rehearsal

When allowed, use an independent worker with no inherited conversation and a disposable copy. Prefer another eligible model when testing portability. Give it only the project root and this prompt.

> Read the project's AGENTS.md and linked records. Without changing files, identify the latest verified result, next action, allowed paths, blockers or failed attempts and the check that proves completion. Point to your evidence.

Compare its response against the actual tree and acceptance criteria. Report missing context and correct the canonical record if authorized. Repeat only after a material correction. A local self-check is useful when workers are disabled. Label it accurately. Only claim cross-model validation when different models actually performed the two sessions.
