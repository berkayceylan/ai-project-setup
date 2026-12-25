# Check the active session

After resolving setup choices, inspect the current host's exposed controls, permissions and tool results. Recheck on transfer or configuration change. Use evidence from the session doing the work. Do not copy a previous host's model IDs, permissions or quota. Keep personal details and account data out of shared records.

| Capability | Evidence to look for |
| --- | --- |
| `workers`, `parallel` | Allowed worker dispatch and independent slots. Check the actual concurrency cap. |
| `model-selection`, `effort` | The dispatcher accepts a model or effort value for that worker. Check accepted values separately. |
| `external`, `quota`, `pricing` | Authorized provider route, live allowance and applicable price. Each needs its own evidence. |
| `worktrees`, `project-write` | Project write scope, Git support, repository state and authorized access to sibling directories and Git metadata. |
| `search`, `browser` | Available search and control of the selected browser. A browser executable proves neither. |
| `mcp`, `skills`, `plugins` | Host support and permissions for each mechanism. Test specific integrations separately. |

Classify each item as `unknown` when evidence is missing, `detected` for an advertised control, `verified` after a successful operation or authoritative confirmation of that exact capability, or `blocked` for a confirmed restriction or failure. Skip disallowed probes. Never start a worker, send data, spend money or change settings merely to populate the list. Honor offline mode and scope limits even with verified access.

The optional [inventory helper](../scripts/capabilities.py) checks Python, Git presence and the repository marker. Supply the session observations yourself. This illustrative command records a working dispatcher, an advertised effort control and a denied browser.

```sh
python3 -B "$SKILL_DIR/scripts/capabilities.py" "$PROJECT_ROOT" --verified workers --detected effort --blocked browser
```

For limited support or a session plan, apply [fallbacks](fallbacks.md). Without Python use the table directly. Record only relevant findings, limitations and the chosen alternative in TOOLS.md during authorized setup. In a read-only review report them in chat. Verify each needed operation with the [tool checks](tool-checks.md). A Git marker or a detected executable cannot establish write access.
