# Releasing AI Project Setup

Open [Actions → Release](https://github.com/berkayceylan/ai-project-setup/actions/workflows/release.yml). Select **Run workflow** on `main`, choose **patch**, **minor** or **major** and run it. Use patch for fixes, minor for compatible additions and major for breaking changes. Leave **rollback** and **target** blank for an ordinary version increment. The summary links the published files and reports each installation and index check.

- **Preview** by checking **dry_run**. It builds the candidate and runs the same package and platform tests without updating Git refs, making a release or submitting listings. Download the run artifact to inspect the candidate. A live Codex installer test needs the new version on GitHub, so it runs only after publication.
- **Release a specific version** by entering a newer stable tag such as `v1.8.0` in **target**. Leave **rollback** blank. The target overrides **bump** and creates one release with the commit subjects since the previous release. Preview with **dry_run**, then dispatch with the same target and **dry_run** cleared. Both runs build the same candidate when `main` points to the same commit.
- **Retry** with **Re-run failed jobs** on the original run. If a failure was transient, this reuses the candidate, tag, draft and matching uploads. Never delete or replace a published tag to retry. The artifact is retained for 14 days. Re-run all jobs on the same dispatch to rebuild it. A new dispatch normally selects the next version. Resolve any incomplete release first.
- **Roll back** by entering an earlier stable tag such as `v1.2.0` in **rollback**. Preview first. The workflow restores the skill and matching tests from that release as a new patch, keeping current automation, manifests and history. The bump field is ignored during recovery. Existing installed copies require an update. For an immediate local fallback, install the earlier release ZIP into a clean location.

## What runs

If GitHub cancels a macOS job before assigning a runner, check the job annotations. To use the standard Intel pool during an Arm capacity shortage, set the Actions repository variable `MACOS_RUNNER` to `macos-26-intel`. Remove it to use `macos-latest` again. Both choices run the same suite. This setting applies to new workflow runs and does not change old workflow definitions.

The quoted `metadata.version` in `ai-project-setup/SKILL.md` identifies the previous release. The workflow selects the next release version, updates the visible heading and plugin manifests, builds a changelog from commit subjects, and creates a local candidate commit. The tests consume its exact ZIP on Ubuntu, macOS and Windows. The publisher checks the artifact hashes and commit parent, pushes the commit and tag atomically, uploads missing assets to a draft, verifies their digests and marks the release latest. Conflicting assets and a changed main branch stop publication. The two skill ZIP names contain identical bytes. The plugin ZIP wraps the same skill files.

Candidate packaging enforces the Agent Skills limits of 64 characters for the name and 1,024 for the description. The OpenAI plugin ZIP may contain at most 5,000 entries, with up to 20 path segments per entry, 100 MiB per extracted entry, 512 MiB extracted in total and 100 MB for the ZIP itself. GitHub release assets must each be smaller than 2 GiB.

The build logs a warning if `SKILL.md` exceeds the 500-line guidance or its body exceeds Antigravity's 24,000-byte preload. It also warns when packaged Markdown instructions or Markdown templates exceed 800 lines or 46,080 bytes, since some hosts may need multiple reads. These warnings allow packaging to continue.

Clean public installations check all files, version metadata, scaffold generation and session resume. The stable ZIP download is streamed up to the exact candidate size, with a one-byte end check and SHA-256 verification before extraction. GitHub CLI adds source metadata and can reformat the YAML, so the verifier compares its original fields and Markdown body separately. Automated installs disable skills CLI telemetry. Directory web responses over 2 MB are reported as unverified. A delayed or unavailable directory is reported separately from a failed public install.

## Channels and credentials

| Channel | How updates arrive |
| --- | --- |
| [GitHub Releases](https://github.com/berkayceylan/ai-project-setup/releases/latest) and GitHub CLI | Release tag, [stable skill ZIP](https://github.com/berkayceylan/ai-project-setup/releases/latest/download/ai-project-setup.zip), versioned ZIP, plugin ZIP and SHA-256 checksums. |
| [skills.sh](https://www.skills.sh/berkayceylan/ai-project-setup/ai-project-setup) | [Discovery](https://www.skills.sh/docs/faq) depends on genuine installs. Check the page, search and [cached files](https://www.skills.sh/api/download/berkayceylan/ai-project-setup/ai-project-setup) separately. For stale content use [listing support](https://www.skills.sh/contact). |
| [SkillsMP](https://skillsmp.com/about) | Automatic GitHub indexing. The workflow checks the exact creator and repository. For a linked repository, [My repositories](https://skillsmp.com/changelog) supports a daily manual refresh after GitHub sign-in. |
| [AgentSkill.sh](https://agentskill.sh/@berkayceylan/ai-project-setup) | The [importer](https://agentskill.sh/submit) advertises daily sync. If the source stays stale, analyze the same GitHub repository again and check the existing entry. A current SKILL.md can accompany an incomplete set of helpers. |
| [Awesome Skills](https://www.awesomeskills.dev/en/skill/ai-project-setup-ai-project-setup) | Check the indexed heading. If it stays behind, inspect the [submission page](https://www.awesomeskills.dev/en/submit) before requesting a refresh. |
| [FindSkills](https://findskills.co/skills/) and [Skillboard](https://www.skillboard.lol/search?q=ai-project-setup) | Submitted for review. The workflow checks public listings. A missing result gives no information about a private review decision. Avoid duplicate submissions. |
| Claude Code | The repository marketplace reads `.claude-plugin/plugin.json`. The [official directory](https://claude.com/docs/plugins/submit) additionally needs an eligible publisher, GitHub access and review. For approved listings track `main` and enable the portal's update checks and auto-publish where appropriate. |
| [ChatGPT and Codex](https://developers.openai.com/plugins/deploy/submission) | Use [the plugin ZIP](https://github.com/berkayceylan/ai-project-setup/releases/latest/download/ai-project-setup-plugin.zip) with a verified, eligible publisher identity. Directory review and updates go through the publisher portal. |

Only the publish job has `contents: write` on the temporary GitHub token. The other jobs have read access. No personal token is required. If SkillsMP requires authentication, add `SKILLSMP_API_KEY` under **Settings → Secrets and variables → Actions**. The optional key is used only for the SkillsMP search. Do not store credentials in the repository or release files. Keep third-party directory logins and attestations in their respective portals.

[Directory checks](https://github.com/berkayceylan/ai-project-setup/actions/workflows/indexes.yml) rechecks the latest stable release daily during its first 72 hours. Use **Run workflow** there at any time to refresh the report without installing, publishing or changing versions. A successful check means the report was generated. Read its individual rows for pending and unconfirmed results.

GitHub repository search and `gh skill search` use different indexes. The latter uses [code search](https://cli.github.com/manual/gh_skill_search). An incomplete API response or HTTP 429 leaves visibility unknown. Check separately with `gh skill search ai-project-setup --owner berkayceylan --json repo,path,skillName` in a signed-in local terminal. Keep CI telemetry disabled.

The skills.sh download and AgentSkill.sh listing checks compare each directory's text files with the Git blobs under `ai-project-setup/` in the release tag. The version comes from SKILL.md frontmatter. Only an exact file set and byte match verifies the directory copy. A matching heading, a search hit and a successful GitHub installation each answer a different question.

The AgentSkill.sh check reads the listing API only. Its [installer can change SKILL.md separately](https://github.com/agentskill-sh/ags/issues/14#issuecomment-8122332078). Keep installation requests out of scheduled checks. When investigating a mismatch, compare the returned files as data before loading them in an agent. Use the release ZIP for an unmodified copy.

For a new read-only index, add a probe and a URL to `CHECKS` in `.github/scripts/status.py`. If a registry supports publication later, use a separate job after publication, check the exact version and digest first, and give only that job its scoped secret.
