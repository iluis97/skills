---
name: requirement-brief
description: Turn a vague requirement or idea into an executable requirement brief (specification) covering goals, non-goals, usage scenarios, acceptance criteria, and boundaries. Use for a new project, feature, or significant change with no specification, or when requirements are vague; not for technical design, task breakdown, direct implementation, or verbal alignment that produces no brief.
---

# Requirement Brief

## Applicability

- Applies: starting a new project, feature, or significant change when the goal, scope, scenarios, and acceptance criteria are not written down; requirements that are vague or exist only in conversation or an idea; a single requirement that must be decomposed into independently acceptable capabilities.
- Does not apply: it is already clear what to build and only the technical approach, task breakdown, or direct implementation is missing; only verbal alignment is needed and no brief is produced; the requester selects the corresponding skill by stage. Pure Q&A, point lookups, and read-only investigation follow the original task.
- Invocation basis: the user asks for a specification, requirements document, or acceptance criteria, or the task lacks a specification and that gap would affect implementation and acceptance.
- Boundary: define only what to build, why, and how completion is judged; do not choose technology, break down tasks, or modify implementation. Whether to accept the specification is for the user to decide.

## Specification method

1. **Goal and problem**: state the problem to solve, target users, usage scenarios, and expected outcomes; distinguish facts, inferences, and open items.
2. **Scope and non-goals**: list the capabilities to build this time, what is explicitly out of scope, and external dependencies and boundaries.
3. **Acceptance criteria**: for each capability, write observable, verifiable completion conditions; for metrics, state the definition, unit, and evidence source.
4. **Constraints and risks**: record business rules, permissions, compatibility, migration, compliance, and irreversible operations; list unknown items as open questions.
5. **Capability decomposition**: when the requirement spans multiple independently acceptable capabilities, give a capability map and dependency order without expanding into technical design.

A specification should let designers and implementers judge "what counts as done", not decide "how to do it". When technical tradeoffs, interface design, or implementation steps are needed, the requester decides whether to enter `design`; when task order and parallel scheduling are needed, the requester decides whether to enter `task-breakdown`. This skill does not automatically invoke other skills.

## Delivery

```text
Goal: problem, users, scenarios, and expected outcomes
Scope: capabilities and non-goals
Acceptance: observable completion conditions, metric definitions, and evidence for each capability
Constraints: business rules, permissions, compatibility, migration, and compliance
Open items: missing information, impact, and who must decide
```

- After the specification is accepted, do not move directly into implementation. The requester decides whether to enter `design` for the technical approach and then `task-breakdown` for task decomposition; this skill does not automatically invoke downstream skills.
- Do not write unconfirmed inferences as requirements; do not mark a capability without acceptance criteria as deliverable.