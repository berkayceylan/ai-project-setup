# Optional preset for Turkish chat, Firefox and Neon

Load only for an explicit `tr-firefox-neon` selection. The owner's individual overrides take precedence. [The reusable JSON example](../assets/settings.tr-firefox-neon.json) contains the same preferences. To use it once, pass that file to the helpers through `--settings`. To customize it, use the [local settings instructions](context.md). No account or provider connection is bundled.

| Setting | Value |
| --- | --- |
| Owner chat | Turkish |
| Project and worker language | English |
| Delegation and concurrency | Adaptive, automatic |
| Browser | Prefer Firefox when needed, with the internal browser as fallback |
| External route | Gemini Neon (`gemini-4-neon`) through Antigravity in T3 Code, when authorized and available |

For an eligible small task consider Neon with low thought effort. Check that the host actually exposes the route and that the information may be shared. Never assume a subscription, price or remaining allowance. If unavailable, use another suitable permitted model and disclose the fallback. On a quota error stop assigning new tasks to this route until reset. Keep the lead model unchanged.

Keep account details out of the project. Apply ordinary tool setup defaults unless overridden. If the owner disables external delegation or selects offline operation, do not call the route. Record only the authorized operational boundary in shared files.

Example request

> Use the ai-project-setup skill with tr-firefox-neon for an offline video editor. Use defaults for the remaining choices. Prepare the workspace only.
