---
name: task-breakdown
description: Break an existing requirement, specification, or clear goal into dependent, verifiable tasks with parallel points, checkpoints, and completion evidence. Use when a task is too large, dependencies must be ordered, or parallel work must be arranged; not for requirement clarification, technical design, deciding whether a technical approach is sound, or direct implementation.
---

# Task Breakdown

## Applicability

- Applies: a requirement brief, specification, or clear goal already exists and must be broken into independently verifiable tasks; the task is too large, dependencies are unclear, parallel work must be arranged, or checkpoints are needed.
- Does not apply: requirements are still vague, the technical approach is undecided, or the task is direct implementation; the requester selects the corresponding skill by stage. An executable task list already exists and needs no adjustment.
- Invocation basis: the user asks for a task breakdown or ordering, or task size, dependencies, and parallel scheduling affect delivery.
- Boundary: decide only what to do, in what order, and how to verify it; do not decide requirements or the technical approach for the user, and do not execute tasks. When a plan change affects scope, return it to the requester.

## Adjacent skills

- Requirement brief: `requirement-brief`; technical design: `design`.
- Implementation: the executor selects `code-*` by activity; independent acceptance: `acceptance`.
- These handoffs are chosen by the requester or orchestrator; this skill does not automatically invoke other skills.

## Decomposition method

1. **Read the input**: obtain goals, scope, acceptance criteria, constraints, an existing proposal, and open items; when requirements or acceptance are unclear, return to `requirement-brief`; when key interfaces or tradeoffs are undecided, the requester decides whether to add `design`.
2. **Draw the dependency graph**: list prerequisites among data, interfaces, configuration, callers, and verification. Build foundations first, then the capabilities that depend on them; mark what can run in parallel and what must be serial.
3. **Choose slices**: prefer vertical slices so every task is end-to-end verifiable; define the contract first when backend and frontend must proceed in parallel; put the highest-risk or most uncertain task first.
4. **Write tasks**: for each task state the purpose, input, output, completion evidence, dependencies, likely scope, and size; do not slice only by file or layer.
5. **Order tasks and checkpoints**: order by dependency, place a checkpoint after every 2–3 tasks to check tests, build, the core flow, and whether human confirmation is needed; do high-risk tasks early.
6. **Expose risks**: list the critical path, external dependencies, open items, and conditions for changing the plan; do not present estimates as commitments.

## Slicing strategies

- **Vertical slice**: complete one usable end-to-end path at a time, such as "create, save, display", rather than "build the entire database, then all APIs, then all UI".
- **Contract first**: when several executors must work in parallel, define the types, interfaces, or API contract first; implement callers and callees against it, then verify integration.
- **Risk first**: verify the technical point most likely to invalidate the proposal first; when a high-risk slice fails, stop expanding and return it to the requester.

## Task template

```text
Task N: <short, verifiable title>
Purpose: what the user or system can do after this task
Input: dependent tasks, materials, contracts, or environment
Output: the actual artifact or behavior change
Completion evidence: tests, build, commands, screenshots, or observations to run
Dependencies: prerequisite tasks; write "none" if there are none
Likely scope: modules, files, or interfaces expected to change
Size: XS / S / M / L / XL
```

## Task sizing

| Size | Reference scope | Handling |
|---|---|---|
| XS | A single config value or small function | Execute directly |
| S | 1–2 files, one independent behavior | Suitable as one task |
| M | 3–5 files, one feature slice | Keep as one task; split if needed |
| L | 5–8 files across several components | Prefer splitting into S/M |
| XL | Multiple subsystems, or acceptance cannot be stated | Do not schedule; decompose first |

Keep splitting when a task contains "and", spans two independent subsystems, or cannot state its completion conditions in three bullets or fewer.

## Delivery

```text
Tasks: verifiable tasks in dependency order
Dependencies: prerequisites, parallel points, and external dependencies
Checkpoints: verification and confirmation points after every 2–3 tasks
Verification: completion evidence and check method for each task
Risks: critical path, open items, and conditions for changing the plan
```

- Do not start execution before the plan is confirmed; when the user changes scope or priority, update the affected tasks and checkpoints.
- Do not judge plan quality by task count or estimate precision; judge by whether each task is independently verifiable and dependencies are clear.
- Do not overwrite an existing plan that still has unfinished tasks; revise the same plan in place, and explain the conflict to the user before replacing it with a different plan.