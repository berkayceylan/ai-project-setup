# Design around the real work

Use this for full onboarding or a requested redesign. Work out how the project should operate before choosing the files. Keep the owner’s existing architecture where it serves the goal. When direction is pending, design the common ground and identify the parts that depend on the choice.

## Walk a representative case

Choose an item that exposes an important constraint. Follow it from its actual origin through the people and systems that transform it to the person who uses the result. Name what crosses each boundary, who can change it, which revision counts and what must remain true. Keep roles distinct even when one person currently performs several of them.

Work from evidence. For an existing project trace one item through its real entry points, inputs, outputs and checks. Separate current behavior from recommended changes. For a new project propose the boundaries, interfaces and dependencies needed for that path. Label prospective paths and untested assumptions. Justify consequential choices against credible alternatives, including operating cost, privacy, failure recovery and future constraints when relevant.

If a source and working copy can differ, compare the same item, field and revision. A reviewer’s decision can settle what belongs in a draft without changing what the draft actually says. Record the discrepancy and next permitted action at the point of use. Keep any unrelated holds.

Try one disruptive change. What happens when an input disappears, a source is amended or a tool fails? Follow the effect to dependent work. Identify the last trustworthy state, what remains usable, the recovery path and who has authority to proceed.

## Give the work owners and checks

Design the production workflow around the case. Place human judgment and approvals where they matter. Assign agent work, tool operations and independent review according to actual access and risk. Identify what each worker receives and returns. Allow parallel work with stable interfaces and disjoint writes. Give shared artifacts and integration to a single owner. Keep a viable sequence for a solo host. Preserve [routing limits](routing.md) and [isolation requirements](parallel.md).

Choose the first result that demonstrates the workflow end to end. Include an input, an observable acceptance check, the relevant failure case and any decision that blocks it. If the main risk is feasibility, propose a bounded trial before committing to a stack. Keep plans distinct from implemented features, tested integrations and completed reviews.

## Make the design recoverable

Work backwards from the next agent’s likely decisions. For each one, identify the authoritative evidence, who updates it, when it expires, and how someone arriving without the chat can reach it. Store important reasons with the decisions they explain. Put a short route to each source where it will be used. Keep mutable status at its source. Carry the assignment, dependencies and next check into active work.

Use the project's own vocabulary and structure. An editor might follow a cue from a source to narration, captions and the cut. A changed claim can invalidate those takes while the export preset stays valid. A desktop app may instead need a boundary between immutable source files and recoverable user state. The useful records, checks and handoffs follow those differences. These examples imply no required filenames or number of documents.

Try changing a live assumption before saving the design. Which comparisons, actions or permissions would change? If updating the rule would require editing several manuals, keep the current value in one place and route the other readers there. Where a worker cannot reach that source, supply a scoped excerpt with its revision and when to refresh it.

Before committing the design, explain what will work differently, the important tradeoffs and the first proof. Ask only about unresolved choices outside the delegated scope. Then [build and verify the agreed structure](setup.md#write-the-handoff) within the owner's permissions.
