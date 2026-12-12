---
name: git-rewrite
description: Tidy commit history by splitting mixed-together changes, merging fragmented commits, reordering, and completing messages; only changes how commits are organized, not file content.
disable-model-invocation: true
---

# Rewrite History

Turn a set of commits into a history where each commit can be explained independently, ordered by dependency. Only the organization of the history changes; the repository content must be exactly the same before and after the rewrite.

## Applicability

- Applies: tidying local, unshared, or confirmed-rewritable commit history.
- Does not apply: unconfirmed shared history, simultaneously modifying code content, or cleaning up secrets or sensitive information.

## Assessment and the Four Operations

Ask whether this set of commits lets someone explain what each step did without reading the code. If not, it falls under one or more of the following problems: one commit mixes several things; one thing is split into several fragmented commits; the order is inverted relative to dependencies; the commit message cannot explain the change. Choose an operation by the problem, without mechanically applying a checklist.

- **Split**: when one commit contains multiple independently explainable changes, recommit them by change unit, not by mechanically cutting along files; a single logical change may span multiple files.
- **Merge**: merge only fragments within the same stage—WIP, typo, repeated patching, and commits with zero net change (paired commit/revert pairs are deleted together). Different stages of the same requirement (such as schema, core logic, wiring, tests) are kept as multiple commits when each can be explained independently, and are not squashed into one.
- **Reorder**: order by dependency so that each commit remains understandable without looking at later commits; commits based on a wrong baseline are first rebased onto the correct baseline.
- **Rewrite messages**: the commit message states what was done and why, preserving attribution such as co-authors. The title of a stage commit states the capability added in that stage; internal iteration numbers are not the subject of the title, and if they must be kept, put them in the body.

## Three Hard Guardrails

- **Back up first, rewrite after**: create a backup branch and record the tree hash before the rewrite; at the end, `HEAD^{tree}` must match the recorded value, and if it does not, stop and troubleshoot without pushing.
- **Shared history is untouched by default**: already-pushed remote branches and history already merged into the mainline are not rewritten without explicit user confirmation; even after confirmation, force-push still requires separate confirmation.
- **Stop immediately when a secret is detected**: do not run a history-filtering tool yourself; explain the risk and give follow-up recommendations.

## Execution Order

1. Confirm the working tree is clean, create a backup branch, and record the tree hash.
2. Present the tidying plan: which changes each target commit contains, its order, and its commit message; touch the history only after confirmation.
3. Perform the split, merge, reorder, or message rewrite; on conflict, stop and check rather than guessing the trade-off.
4. Verify level by level, stopping if any level fails: content identical (`git diff <backup-branch> --stat` is empty and `HEAD^{tree}` is the same) → sequences correspond (`git range-diff` pairs old and new one-to-one, and any unpaired commit is explained as a merge, split, or deletion) → grouping matches the plan (compare file attribution commit by commit with `git show --stat`) → side effects (report author and co-author information truthfully).

Read-only checks may run in parallel. Before the rewrite, confirm only the shared-history guardrail; check author and co-author information later in the verification stage, without repeating it.

## Boundaries

- Do not simultaneously modify code content while rewriting history, otherwise the tree hash cannot verify it; raise incidentally found problems separately.
- Do not evaluate the quality of commit content; that is the job of review.
- See [references/commands.md](references/commands.md) for specific commands, conflict handling, and failure recovery.

## Delivery

```text
Conclusion: completed / not completed / stopped
Commit count: original count → new count
Content check: tree hash identical / not identical
Unpaired commits: how merges, splits, and deletions were handled
Push: not pushed / force-push confirmed / not performed
Outstanding issues:
```

- When the tree hash differs, verification fails, or shared history is unconfirmed, the conclusion can only be "not completed" or "stopped", which does not count as passing.