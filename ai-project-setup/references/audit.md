# Read-only project audit

For an audit-only request, inspect and report without modifying the project or changing integrations. This differs from setup with `--tools audit`, which writes setup records but leaves integrations unchanged. Honor offline restrictions. Do not repair findings unless asked.

## Check the records

For the standard layout run [the auditor](../scripts/audit.py). It reads the project instructions and four active records. It never executes recorded commands or initiates connections.

```sh
python3 -B "$SKILL_DIR/scripts/audit.py" "$PROJECT_ROOT" --json --max-age-days 30
```

The default window for reviewing dated tool evidence is 30 days. Change it for the project. A host or dependency change warrants a fresh check regardless of the window. Exit 0 means the supplied checks passed, 1 flags review items, and 2 means a blocker or invalid input. Check stderr for argument errors. Omit `--json` for Markdown.

The helper checks readable files, common local links, standard preference labels, unfinished scaffolds, the managed checkpoint, tool rows and newly detected profiles. Start the fourth cell of each tool row with its check date in YYYY-MM-DD format. A single shared date above the table still covers older undated rows. A new check for one tool never refreshes another tool's dated evidence. For a custom layout, use [zero-write assessment and record aliases](existing.md#zero-write-mode) to check existing roles. Do not force migration to satisfy the helper.

A `tool-format` warning flags unchecked rows in the standard capability table or an archive without current tool rows. Inspect the affected operation before deciding readiness. With permission, use `Required` or `Optional`, give a status and put conditions in the dated evidence. Keep historical tables under a heading named `## Archive` and examples in code fences. Other section names can describe active operations.

Use [instruction discovery](instructions.md) to check automatic loading in the active host. Add `--host HOST` for that check. Omitting it preserves the file-only audit.

## Verify actual behavior

For an onboarding review, follow a representative change through the saved design. Compare the actors, outcome, dependencies, evidence and authority to the original brief. A structural pass can miss a reversed responsibility or a decision reported as approved too soon. Use a [fresh reader](transfer.md#independent-rehearsal) when appropriate. For a narrow health check, stay within the requested checks.

1. Compare the project map to manifests, entry points and current changes. Review scoped instructions and equivalent vendor files for conflicting rules. Check ownership, dependency order, stale completed work, missing acceptance checks and obsolete decisions. Review the date and source of each critical claim individually.
2. Follow [the tool checks](tool-checks.md) for the capabilities being audited. For live checks use only authorized read-only probes. Compare previously working MCP operations, browser control, plugin permissions, skills and local tools with the current milestone. Identify unused integrations without uninstalling them. Never treat a listing or a static pass as proof of connectivity.
3. When useful, provide the observations in a temporary JSON file outside the project. Use names matching the first column in TOOLS.md. Re-run the auditor with `--probes PATH`. Report untested capabilities and distinguish optional failures from blockers. Required tools that are now verified still need their stale records reconciled.

```json
[
  {"name":"Scene inspection","status":"blocked","needed":true,"required":true},
  {"name":"Legacy preview","status":"unverified","needed":false,"required":false}
]
```

Valid states are `verified`, `blocked` and `unverified`. A status is supplied evidence. No live probes run inside the helper. Use a clean workspace or an isolated copy for checks that create files. If writes are prohibited, leave such checks unverified.

4. Verify [session continuity](transfer.md) when requested or at a model transition. Follow reported line references into TOOLS.md and explain the actual cause. Report impact, evidence, the least disruptive fix and the next step for each finding. Keep static results, live observations and independent verification separate. If the owner requests repairs, apply only agreed changes, preserve history and repeat the same audit.

## Check optional memory

Add `--memory` for a read-only integrity check of tasks, requirement histories, verification evidence and decisions. Supply `--check-environment CHECK=LABEL` for environment-specific checks. Missing evidence on a completed task and stale passes require review. Broken decision chains, conflicting active choices for an explicitly shared topic, malformed records and missing local Markdown links are errors. Resolve links from the note that contains them. Use explicit Markdown links to reference files in task or decision fields.

The audit checks recorded facts. It cannot infer contradictions in arbitrary prose, inspect remote links or prove all acceptance criteria were declared. Correct the source record after review. Never reactivate an obsolete workaround to silence a finding.

## Worker limits

When a numeric cap was requested, compare it with the active entry using `audit.py ROOT --expect-workers N`. Use the number the owner approved even if no worker ran during setup. A zero or negative declared maximum and contradictory active limits block the standard audit. An unspecified expected maximum cannot establish the owner's intent. Review custom wording manually and distinguish `Subagents — off` from serial delegation.
