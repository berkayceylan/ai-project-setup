# Worker selection and independent checks

Use the current host inventory. Do simple calls directly when delegation would cost more. Never change the lead model. Apply the project's mode and retry cap. For a small choice use these rules directly. For competing constraints use [the routing helper](../scripts/route.py) with a temporary JSON file.

```sh
python3 "$SKILL_DIR/scripts/route.py" "$REQUEST" --settings "$SETTINGS"
```

With a current [capability inventory](fallbacks.md), add `--capabilities PATH` to apply host limits. Without one you must verify each control manually. The explicit file overrides `AI_PROJECT_SETTINGS`. Omit both to use built-in defaults. Explicit task choices override defaults, except that local `tools: offline` always blocks external routing even when a task requests online access. The example uses fictional worker IDs and illustrative values. Never infer prices or quota from them.

```json
{
  "agents": "adaptive", "mode": "balanced", "risk": "medium",
  "required": ["code"], "failures": 0, "max_retries": 1,
  "models": [
    {"id":"worker-a","family":"a","available":true,"tier":1,"capabilities":["code"],"cost":2},
    {"id":"worker-b","family":"b","available":true,"tier":2,"capabilities":["code","visual"],"cost":5}
  ]
}
```

## Input and eligibility

- Set `agents` to `off`, `adaptive` or `same` with `lead` ID. Use `pin` for an explicitly required worker and `trivial` for tasks cheaper to do locally. Use `risk` low, medium or high according to consequences and complexity.
- Rate models using observed suitability for this kind of work. Tier 1 handles bounded checks, 2 routine professional work and 3 complex reasoning. Require the exact modalities through `required`. Set `available` only for workers the host exposes. Label every external worker with `external: true`. Put only explicitly permitted model IDs for this data in `allow_external`. Use `offline: true` to exclude external routes.
- Supply optional `cost` and remaining `budget` as nonnegative integer cents in the same currency. Use a defensible estimate for the entire call. Omit unknown costs. Under a cap, unknown costs are ineligible. Reserve estimates across parallel workers and reconcile actual charges only from host reports. Do not double-allocate a shared budget.
- Supply `remaining` only for known call counts. Before dispatch reserve a slot. Record quota failures in a local session ledger and pass those IDs in `excluded` until a reset is confirmed. Update the inventory after each result. A provider-wide limit excludes all affected routes. Keep usage data outside shared project records.

## Selection and retries

`economy` prefers the cheapest eligible known estimate. `balanced` targets tiers 1, 2 and 3 for low, medium and high risk. `quality` prefers the highest eligible tier. `custom` requires an ordered allowlist of IDs in `order`. High risk requires at least tier 2. Bounded failure escalation raises the floor one tier per failed attempt up to 3. Count previous failed calls in `failures`. One retry permits at most two total attempts. Diagnose before retrying and vary the approach. Never repeat an irreversible operation as a retry.

The result recommends `local`, `delegate` or `blocked`. Treat a blocked result as a reason to report an unresolved constraint. Never silently substitute a pinned worker. The helper is stateless and cannot itself spend, enforce host quotas, verify availability or launch agents.

Set `trivial: true` for a small low-risk task. Set `shared_writes: true` for overlapping edits that must be serialized or reassigned. Use a separate read-only request with `review_required: true` for mandatory independent review. This bypasses the trivial shortcut and blocks if no permitted reviewer is available. Preserve required pins. Assign a specific risk such as tied ordering, malformed input or exact boundaries.

## Review

For routine changes, run the focused acceptance checks and review the diff. After failures or for high-impact changes, use a fresh, independent reviewer if authorized. Pass the original requirement, scope, actual changes and reproduction commands without the author's conclusions. Request a read-only assessment listing concrete defects, severity, evidence and untested behavior. Supply `author_family` to favor another family among comparable candidates. A separate worker of the same model can still perform an independent check.

The lead verifies findings, assigns fixes to the owner, reruns the relevant and combined checks and records unresolved issues before integration. If independent review is unavailable or workers are disabled, perform a separate local check and state the limitation. Keep mandatory review open when no independent result arrives. Track selection, launch, return and lead reconciliation separately. Include lead and worker usage when comparing costs.

Optionally run `route.py EVENT.json --check-review` against a temporary host observation. Use distinct session IDs for `author` and `worker` even if the models match. Only use `returned` when a real report exists. Set `reconciled` after comparing it with the contract and observed evidence.

```json
{"state":"returned","author":"first","worker":"second","result":"Boundary checked against both neighboring values.","reconciled":true}
```

An incomplete observation returns exit 1, including `selected`, `launched`, `aborted` and missing reports. Exit 0 means the supplied evidence describes a finished review. It does not authenticate the observation or declare the patch correct.
