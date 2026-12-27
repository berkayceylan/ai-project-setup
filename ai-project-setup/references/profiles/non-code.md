# Non-code project workflows

Start with the item being managed, its source of truth, the person who can approve a transition and the evidence needed to move it. Keep raw material separate from drafts. Follow the existing retention and access rules. Work locally on the smallest useful sample. Never include personal details in tool searches or worker examples.

During full onboarding, consider whether an approved local lookup, comparison or review tool would improve traceability or reduce repetitive copying. For precision-sensitive wording, compare against the authoritative revision before suggesting paraphrases. Prefer a reliable existing link when a new integration would expose data without improving the decision.

| Profile | Example source | A useful first exercise |
| --- | --- | --- |
| `research` | `references.bib` | Trace a finding to a citation and mark unresolved contradictions. |
| `document-management` | `document-register.csv` | Identify the approved revision and separate it from a draft. |
| `personal-knowledge` | `knowledge-map.md` | Follow a note to its source without exposing unrelated private notes. |
| `career-management` | `applications.csv` | Recover one opportunity's status and draft review. Keep submissions separate. |
| `content-production` | `editorial-calendar.csv` | Check a planned item against its brief and publication approval. |
| `business-operations` | `operations-register.csv` | Reconcile an open case with the responsible person and evidence of closure. |

[Profile discovery](../../scripts/profiles.py) treats these filenames as hints. Confirm against the brief. Different names need no renaming. Combine profiles explicitly for mixed workflows. Do not infer a career or other private domain from generic folders or a table alone.

- For an existing workspace, [map records and select modules](../existing.md). Pass `--profile career-management` to [assessment](../../scripts/adopt.py) to see source, check and approval guidance alongside the mapped task. This path does not detect or launch applications.
- For a new workspace, pass one or more `--profile` arguments to [the scaffold](../../scripts/scaffold.py). It adds checks to the standard project map. Replace generic source descriptions with the actual record locations during setup.
- A valid check can be a manual reconciliation, an editorial review or a confirmed source link. Record who reviewed which revision and what remains unresolved. Do not invent a build, repository, passing test or sign-off.

Before requesting a missing fact, [refresh the source](../existing.md#refresh-a-source) and check the actual file named by the owner. For a replacement, verify the approved wording in the target after writing. A valid link and a current draft are separate checks. Resolve new instructions against withdrawn approvals and escalate unresolved conflicts to the authorized owner.

For a fresh handoff ask the next reader to identify the current item, governing rules, supporting evidence, next permitted action and the point where owner approval is required.
