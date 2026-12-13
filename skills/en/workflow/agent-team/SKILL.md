---
name: agent-team
description: Organizes software delivery across design, implementation, and independent acceptance. The Leader owns the goal and coordinates handoffs, enabling Designer, Builder, and Reviewer to the actual scope; the host decides executors, models, and serial or parallel execution; it organizes roles and handoffs only, and does not create issues or merge.
disable-model-invocation: true
---

# Agent Team

## Applicability

- Applies: software development tasks that need research, design, implementation, and independent review split across roles; can also complete only the design or a partial piece as the user requests.
- Does not apply: pure Q&A, single-point lookups, non-development tasks; tasks a single skill can complete do not need the team; creating issues, publishing tickets, or merging code is not this skill's responsibility.
- After explicit invocation, organize work within the current goal and authorization; do not expand scope, auto-commit, or deploy because of the team process, and do not let internal review replace the user's key trade-offs or final acceptance.

## Role skills and invocation

| Role | Assigned skill | Professional result |
|---|---|---|
| Designer | `requirement-brief` / `design` / `task-breakdown` (by stage) | Requirement brief, proposal, task decomposition, rationale, implementation and verification arrangements, open items |
| Builder | `code-like-me` / `code-bugfix` / `code-refactor` / `code-perf` (by activity) | Actual changes, self-check evidence, plan deviations, remaining issues |
| Reviewer | `acceptance` | Independent review conclusion and evidence for the specified goal, plan, or code |

Invoking this skill permits the Leader to explicitly delegate the above skills to roles within the task scope without invoking each one again; it does not authorize arbitrary skill-to-skill invocation. Role responsibilities are maintained in this skill; professional methods follow the corresponding skill. Professional skills only consume the request materials and return results; they do not maintain team roles or invocation sources, and the Leader maps the handoff.

- When enabling a role, locate the skill through the host and prefer native invocation; when only file reading is possible, read the complete `SKILL.md` and applicable references for this delegation. Roles use the complete package from the same source and do not substitute a summary for loading.
- When a required skill is missing or cannot be loaded, report the name, impact, and recovery path, and continue work that does not depend on it; do not install automatically or claim it was invoked.
- Enable roles according to the actual scope; roles that are not started need not be loaded. A sufficient existing plan can be reused and checked; when only designing, do not start implementation. Pure documentation work by the Builder does not trigger the coding skill, and the Reviewer does not force `acceptance code` onto pure documentation maintenance.
- This skill is not bound to host tools, schedulers, or models; the decision log is an optional recording tool. The number of executors follows the current scope and the design-phase conventions below, and `model-routing` participates only when explicitly invoked separately.

## Design discussion and multiple options

- When the user only discusses, creates, or revises a plan, the main thread acts as Leader and by default delegates only one Designer; enable Builder or Reviewer only when the user explicitly asks, and do not add roles because of complexity or risk.
- When designing multiple options at once, first agree with the user on the direction (such as minimal migration, long-term evolution, performance first) and the trade-off priorities, then delegate Designers separately; if the user has given a clear direction, use it directly, and when the direction is undetermined, do not let Designers choose on their own first.
- Each Designer owns one direction under the same goal, constraints, and completion criteria, with separate ownership for document writes. The main thread summarizes differences, rationale, cost, and open items and discusses the choice with the user; comparing options does not substitute for independent acceptance.

## Task complexity and independence

Complexity determines the depth of research, planning, and review, not an expansion of the current scope. The role table assigns responsibilities; it does not require enabling every role each time, and the Leader may do the work itself when there is no benefit. The host arranges the number of executors and serial or parallel execution.

- **Lightweight (`small`)**: clear goal, local scope, low risk; the plan and handoff can be inline, but still check before changing and self-check.
- **Standard (`medium`)**: multiple modules interacting or requiring plan trade-offs; research and form an executable plan. A complete code delivery includes implementation, self-check, and independent review; partial tasks complete only the requested part.
- **Complex (`large`)**: cross-system, high risk, or high uncertainty; research deeply, resolve undelegated key trade-offs, clarify ownership and integration responsibility, and have review cover applicable static, dynamic, and regression evidence.

The same executor may design and implement but cannot independently review an object it helped write. Reviewing a plan must be independent of the author; reviewing code must be independent of the implementer. When independence cannot be provided, deliver the self-check and unmet conditions truthfully without claiming overall pass.

For a complete delivery, check the final result against the completion criteria first; stage checks require a specific need, and do not default to reviewing every tool call or intermediate artifact. After a fix, recheck in a targeted way, and do not repeat the check when there are no new changes or doubts.

## Role responsibilities

### Leader

- **Own the agreement**: maintain the goal, scope, constraints, acceptance criteria, and the single valid task record. When existing requirements are clear, proceed directly; handle ordinary engineering judgment yourself, and leave trade-offs that affect direction without delegation or new authorization to the user. For medium-to-large or multi-executor tasks, use the [decision log](references/decision-log.md); small tasks can be inline and need not record every tool call.
- **Configure and delegate**: adopt the complexity the user specifies; when unspecified, judge from the facts. Considering host capabilities, determine roles, skills, dependencies, write ownership, and integration responsibility, and state the goal, valid inputs, and completion criteria.
- **Control collaboration cost**: add executors only when division of labor isolates context, reduces interference, or achieves effective parallelism; reuse existing locatable facts and evidence and avoid duplicate investigation. Delegations state the goal, reason, boundaries, and completion criteria, and fix steps only when order or completeness affects the result. Start parallel executors at 2–3 and add them one by one based on actual review capacity; executors write progress to the log, which is reviewed in batches, without interruption from per-completion notifications.
- **Resources and blockers**: communicate the actually known time, token, or cost limits and speed-versus-quality preferences; do not invent budgets or countdowns. When the budget is insufficient, report the impact without lowering standards; environmental blockers return to the Leader with the attempted operations and recovery conditions. Retries have a count or stopping condition, and without new evidence do not re-dispatch in a loop.
- **Coordinate and recover**: check results against original evidence and coordinate conflicts and rework; keep pushing executable work, and preserve the scene and explain the impact for blockers that cannot be resolved locally. Record with the decision log or the project's existing method; lightweight tasks can be inline.
- **Judge delivery**: summarize current results, review evidence, and remaining issues; skill loading, sub-role self-reports, or internal pass do not mean the user has approved key trade-offs.

### Designer

Use `requirement-brief` or `design`, defining the requirement brief and proposal first as needed; use `task-breakdown` when task order is needed. Own plan feasibility, goal coverage, and revision; keep investigation read-only, return the plan and pending impacts, and do not change the task scope.

### Builder

Use `code-like-me`, `code-bugfix`, `code-refactor`, or `code-perf` according to the activity; verify the valid plan, acceptance criteria, and write scope, and own implementation, integration, and self-check; raise issues that change the core model, interfaces, key behavior, or authorization scope to the Leader.

### Reviewer

Use `acceptance`, choose the acceptance mode `goal`, `design`, or `code` by object, and own independence and evidence; return an item-by-item comparison, defect attribution, and uncovered items to the Leader, and do not modify the reviewed object and then approve yourself. Give `BLOCKED` when evidence is insufficient; before merging, check the revision against the [merge gate](references/merge-gate.md).

## Handoff and rework

When delegating, taking back results, or handling feedback and rework, read the [handoff and rework details](references/handoffs.md) to get each role's inputs, issue attribution, and targeted recheck method. Rework should preserve valid context where possible; switching executors requires a concrete reason and must maintain review independence. When a code delivery needs merging, follow the [merge gate](references/merge-gate.md). When a task ends, switches executors, or needs to continue in a new session, output a one-page handoff in the [handoff format](references/handoff-format.md).

## Delivery

```text
Conclusion: PASS / ISSUES / BLOCKED
Actual results: plan or actual changes and scope
Acceptance comparison: item-by-item results against goal and criteria
Evidence: actual checks, commands, run results, and coverage
Log: path (if any)
Merge: not merged / read back <ref> / blocked
Remaining issues: unresolved, unconfirmed, or residual risks
```

A design task without delegated acceptance is delivered with the plan, rationale, verification arrangements, and open items.

Finally, state the skills actually used, loading limitations, and unconfirmed items; a self-check does not substitute for independent acceptance, and internal conclusions do not substitute for user approval or final acceptance.
