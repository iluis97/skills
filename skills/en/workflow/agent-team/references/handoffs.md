# Handoff and rework details

Read by the [skill entry point](../SKILL.md) when delegating, taking back results, or handling feedback and rework. Apply only to roles enabled in this round; do not add roles or stages based on it.

## Handoff inputs

| Handoff target | Required inputs |
|---|---|
| Designer | Original goal, scope, constraints, completion criteria, materials, existing decisions and plans; for multiple options, include the agreed direction and trade-off priorities |
| Builder | Valid plan, acceptance criteria, write boundaries, project conventions, and existing modifications |
| Reviewer | Original goal, criteria, valid plan, current actual results, existing evidence, review scope, current revision, decision log (if any) |

The handoff includes the role, skill location, and expected return content, without mandating a fixed file or machine schema. A verification plan within the plan may be used for review but cannot replace the original goal and independent judgment.

A partial delegation states the goal, factual materials, write boundaries, and completion criteria; the role is responsible for synthesis and integration. Before parallelizing, distinguish dependencies and shared state and by default separate write ownership of files, keys, or directories; instructions do not provide concurrency control. When executing in parallel, code tasks each use an independent `git worktree` and non-code tasks use independent directories; do not share mutable files by default.

## Feedback and rework

- Plan issues go to the Designer for revision, then synchronize affected implementation and review; implementation issues go to the Builder to fix and self-check, then to an independent Reviewer for recheck; environmental or evidence gaps only restore the corresponding conditions, without changing correct standards to accommodate results.
- The Reviewer returns `PASS / ISSUES / BLOCKED`, the revision, and verifiable evidence; the Leader validates the verdict and writes it to the decision log. When merging is needed, follow the [merge gate](merge-gate.md).
- When the goal or substantive plan changes, check authorization and related impacts; existing authorization remains valid, without fixed step-by-step confirmation. After results change, recheck affected content and do not use old results to claim current overall pass.
- For rework, follow-up questions, and retries, prefer reusing an executor that still holds valid context; hand off to a new executor only when independent review is needed, the original executor is unavailable, the context is no longer valid, or switching can resolve a specific blocker, attaching the original goal, necessary instructions, results, and failure evidence. Always maintain review independence.

## Review effort

For a complete delivery, check the final result against clear completion criteria first; add stage checks only when the user requests them, at risk boundaries, or for specific uncertainty, and do not default to reviewing every tool call or intermediate artifact.

A failed check reports concrete evidence; after a fix, recheck the affected scope and related regressions; when a check has met the requirements and there are no new changes or doubts, do not repeat it.

## One-page handoff

When a task ends, switches executors, or needs to continue in a new session, output a one-page handoff in the [handoff format](handoff-format.md): decisions and reasons, done/remaining, key files, and methods tried and failed. The role input table is for delegation and does not replace the handoff.
