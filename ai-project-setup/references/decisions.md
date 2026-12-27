# Keep the reason for a decision

Use PROJECT.md or an existing design record for ordinary decisions. Keep a reason when reconstructing it would be expensive, the code alone is misleading or a regression could undo a compatibility fix. Keep a research recommendation pending until the person with authority selects it or delegates that choice. Name the source, scope and trigger for reconsideration. Leave run logs and short-lived workarounds in the handoff. Preserve observable evidence and rationale without recording private reasoning.

## Follow the effect of a change

Identify what changed, who can decide it and which revision applies. A general change can coexist with a narrower rule. Keep that exception in force and leave its wording intact. If the request directly supersedes it, check what replaces it. If both cannot hold and authority is unclear, ask about the conflict before changing the affected part.

If the owner reopens direction, [refresh the relevant evidence](research.md) and preserve the former rationale. When the goal stands but an operation fails or access changes, [check that operation](tool-checks.md) on this host. Explain any loss of coverage, cost or change in permissions before relying on a fallback.

Follow the affected item to its consumers using the project's own links. Check current assignments, shared interfaces, approvals and [evidence](verification.md). For example, a corrected claim can invalidate a narration take, matching captions and approval of the assembled cut. An independent export preset test still stands if its inputs and environment match. A previous render cannot prove the corrected cut.

An explicit decision from the authorized owner can be the new evidence. Record it once within scope, preserving the previous rationale. Keep original inputs intact. A fresh decision can change the interpretation of a study without altering the study.

For material changes check active instructions, handoffs, work items and derived comparisons for the old rule. Follow its meaning as well as the literal value. Separate observations from policy. Recalculate affected cases and confirm the entry leads a fresh reader to the same decision. Use links instead of extra live copies where practical. Update only authorized destinations and report any remaining conflict. Rebrief affected workers before integration.

## Recover an earlier agreement

Use a choice still present in chat when it applies. Where persistence is allowed, store a consequential choice once in the canonical record and link its ID at the next handoff. A chat-only choice stays out of files, archives, caches and worker records. If it is unavailable after a switch, inspect authorized sources first. Ask one narrow question about the missing distinction before implementing a guessed contract. A paused implementation remains pending.

## Link once

When several [tasks](tasks.md) need the same choice across sessions, use the [decision helper](../scripts/decisions.py). Link the file from PROJECT.md. Refer to its ID in task notes instead of repeating the explanation. The two focused roles load the matching records automatically.

```sh
python3 "$SKILL_DIR/scripts/decisions.py" . add --id legacy-renderer --task linux-package \
  --task preview --scope local --choice "Use the compatibility renderer." \
  --why "The preview was blank with the default driver on the original host." \
  --revisit "Try the default renderer on the target GPU before applying this override." \
  --reference "tests/render.md describes the blank-frame reproduction."
python3 "$SKILL_DIR/scripts/decisions.py" . list --task linux-package
```

- `project` covers a shared choice. Inspect the referenced file or test and check whether the revisit condition applies.
- `local` records a fix applied only on the outgoing machine. Transfer the explanation, never credentials, private paths or personal configuration. Compare the new environment, reproduce the symptom safely and apply the change only if necessary and authorized. Record the observed outcome separately.

During transfer, distinguish committed changes, pending files in the shared copy and changes left on the previous host. Check that a reference exists and say why it matters. A missing file or unresolved contradiction is a reason to investigate.

## Maintain the record

Focused context skips damaged entries explicitly assigned to other tasks. If a record has no readable task assignment, inspect the warning before acting. A malformed matching entry blocks the brief. Use the unfiltered list to check all records.

The helper creates `docs/ai/decisions/ID.md` only when requested. IDs follow the same portable rules as task IDs. Each field is a nonempty single line. To replace an active decision, use `add` with a new ID, the same task set and `--supersedes OLD_ID`. An optional `--topic renderer` identifies an exclusive choice for each associated task. A replacement inherits the old topic. Use `retire` when the fix is unnecessary. Keep the original file in place. A replacement adds a final Supersedes field and a retirement adds a separate note under `decisions/retirements/`.

```sh
python3 "$SKILL_DIR/scripts/decisions.py" . retire legacy-renderer --reason "Upstream fixed blank frames."
python3 "$SKILL_DIR/scripts/decisions.py" . list --task preview --history
```

The default list and both roles use only current decisions. History shows why each choice was made and how it ended. Retiring a replacement never restores an earlier workaround. Investigate a returning issue before creating a new decision. Check the [memory audit](audit.md) for conflicting topics and invalid chains. Preserve any older manually archived notes and links.

Without Python, keep the same information in PROJECT.md or use this exact optional Markdown layout with a final newline.

```md
# Decision record
<!-- ai-project-setup:decision-v1 -->

- **Tasks** — linux-package, preview
- **Choice** — Keep the portable export format.
- **Why** — The older loader cannot read compressed metadata.
- **Scope** — project
- **Revisit** — Drop this restriction when support for the old loader ends.
- **Reference** — export.cfg selects the metadata format.
```
