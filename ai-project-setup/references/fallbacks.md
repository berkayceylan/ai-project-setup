# Work with limited host support

Preserve the owner's requested policy across sessions. Limit the current plan to what this host can do. Report the missing capability, alternative, effect on verification and any remaining action. Continue independent work. Never substitute for a required model, browser, isolation guarantee or permission.

| Gap | Safe action |
| --- | --- |
| No worker dispatch or model choice | Work on the lead for unpinned tasks. Block a pinned worker until it can be honored. If no independent review is possible, label a separate local check accurately. |
| No effort control, quota or cost evidence | Omit unsupported effort settings. Never assume a price, remaining quota or free tier. Under a spending cap exclude unknown costs. |
| Missing provider, exhausted route or stale custom IDs | Exclude affected routes. Recheck the local allowlist. Use an eligible alternative only within policy. Never broaden custom order on a host change. |
| No parallel slots, Git or sibling write access | Serialize work. If isolation is required, block parallel writes until available. Keep independent reads when permitted. |
| No project write access | Provide a preview and list pending writes. Never claim setup completed. |
| No search, browser, MCP or plugin access | Record unverified operations. Use authorized local evidence, a permitted substitute or a manual verification plan. Offline mode excludes remote calls. Browser `none` excludes browser automation. |
| No Python or skill discovery | Follow the Markdown modules from the absolute `SKILL.md` path. Use the template contents and make the same safety checks manually. |
| No automatic project instructions | Read `AGENTS.md` explicitly and follow the applicable route. Use the handoff for continuation. Report the manual entry step. |

## Optional session plan

Run the [inventory](capabilities.md) with `--plan`. Use `--settings PATH` for a temporary private file reflecting the resolved choices, or use `AI_PROJECT_SETTINGS` or built-in defaults. Reconcile any project-specific overrides manually. Only verified controls enter the suggested plan. The result cannot grant access, establish model eligibility or test a browser. `blocked-parallel` still permits serial work when the task allows it.

To apply the same observations to the [router](routing.md), save the UTF-8 JSON inventory outside the project. Supply it with `--capabilities PATH` and pass the same preferences and task constraints separately. The router respects a saved lead-only plan and excludes external routes when `external_candidate` is false. These restrictions can only narrow the choices. Pass the same settings for custom model order, retry limits and other preferences. Regenerate the plan after any policy change. Never reuse evidence from another session. Skip an unavailable effort field when dispatching.

```sh
python3 -B "$SKILL_DIR/scripts/capabilities.py" "$PROJECT_ROOT" --plan --verified workers --verified model-selection --blocked parallel > "$INVENTORY"
python3 -B "$SKILL_DIR/scripts/route.py" "$REQUEST" --capabilities "$INVENTORY"
```

Use these example flags only when supported by actual observations. Choose a fresh private destination. In Windows PowerShell, save JSON as UTF-8 without a BOM or use the manual workflow.
