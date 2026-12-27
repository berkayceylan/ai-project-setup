# AI Project Setup privacy

AI Project Setup is a skill with local scripts and templates. The package has no publisher-operated service, account, analytics, or telemetry. Its installation does not connect to a publisher service.

## What the workflow uses

Your agent can read the project files, paths, preferences, and local tool information needed for the task you request. The workflow uses this material to prepare or audit project instructions, tool records, and handoffs. Project records are written to your project, and optional personal settings can live in a separate file you control. These files remain until you or your tools change or remove them. If you commit a file, copies may remain in Git history or with anyone who already received it.

## What may leave your machine

Your AI host handles conversations, project context it reads, and tool calls under its own privacy and retention policies. If you allow online research, the agent can send generic queries about the open project question, audience, alternatives, tools or documentation to a search provider. If you authorize a connected tool or external worker, that service receives the inputs needed for the task under its own policies. The skill instructs the agent to keep private project details out of searches and to avoid reading secrets. External model routes are disabled by default.

Choose offline mode to skip online discovery and remote tool probes. The mode controls the workflow's tool use. Your AI host may still process the conversation. You can also choose which project files to share, restrict optional integrations, and delete or edit the local records you control.

For existing projects, [zero-write mode](ai-project-setup/references/existing.md#zero-write-mode) reports local paths, field names, rule locations and optionally one task ID and status. These can be sensitive. Store approved maps outside the project. The helper does not persist its report, execute project commands or contact services. Keep terminal output and chat sharing in mind.

## Support

Use the [GitHub issue tracker](https://github.com/berkayceylan/ai-project-setup/issues) for bugs or questions about the skill. Issues are public and managed by GitHub. Include only information you intend to make public.
