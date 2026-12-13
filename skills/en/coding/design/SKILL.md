---
name: design
description: Develop or revise a software technical proposal from goals, current state, and constraints, making key tradeoffs, data and interfaces, implementation boundaries, and how the proposal will be validated explicit. Use when requirements or a specification exist and the technical approach must be decided; not for a requirement brief, task decomposition, acceptance, or implementation.
---

# Technical design

## Applicability

- Applies: requirements, a specification, or a clear goal already exist and a technical proposal must be developed or revised; covers feature changes, defect fixes, refactoring, performance optimization, system integration, and migration.
- Does not apply: requirement clarification or specification, task breakdown, merely explaining code, summaries, independent acceptance, actual coding, and visual asset production; the requester selects the corresponding skill by stage or object.
- Invocation source: automatic or explicit; invocation does not expand the original task or operation authorization.
- Investigation keeps production implementation read-only, and you may write proposal documents as the task requires; do not modify business code, tests, or production configuration on your own, and do not automatically invoke other skills or dispatch executors.

## Adjacent skills

- Requirement brief: `requirement-brief`; task decomposition: `task-breakdown`.
- Implementation: `code-like-me`, `code-bugfix`, `code-refactor`, `code-perf`.
- Independent acceptance: `acceptance`; multi-role delivery: the user explicitly invokes `agent-team`; this skill does not invoke it.
- These handoffs are chosen by the requester or orchestrator; this skill delivers only the proposal and does not automatically invoke other skills.

## Input and context

Obtain the goal, scope, constraints, completion conditions, project materials, existing decisions, and existing proposals from the current request, context, and handoff materials.

- First investigate facts ascertainable from code, contracts, documentation, and runtime evidence, and attach locatable grounds to important judgments. Distinguish facts, inferences, engineering choices, and open items.
- When a critical gap would change direction, explain the basis, options, and impact to the requester. Continue work that the gap does not affect.
- When the user already has a decision or a sufficient proposal, adopt it directly and check the current state, deepening only the missing parts; when a conflict is found, explain the impact, and do not overturn the decision or redo the technology choice on your own.
- Complete ordinary engineering judgments yourself within authorization; do not turn every technical detail into a confirmation checkpoint. Key product tradeoffs or scope changes not covered by the delegation must go back to the decision-maker.

## Design method

1. **Check the current state**: follow real entry points to read the call chain, data flow, state, dependencies, and project conventions, and identify existing types, components, and extension mechanisms, as well as contracts that must be preserved.
2. **Define the change**: explain why the current implementation is insufficient, the target behavior, and the necessary change scope; redesign must have grounds in requirements, contracts, evidence, or explicit authorization.
3. **Establish core relationships**: first define data shapes, state, ownership, responsibilities, and interfaces, then elaborate normal, boundary, and failure flows; for cross-module work, explain the invocation pattern and error semantics.
4. **Compare key choices**: compare candidates only for genuinely existing tradeoffs, and make recommendations based on goal coverage, structural impact, implementation and evolution cost, performance, and consistency risk, stating the cost and preconditions.
5. **Plan implementation and validation**: give change units in dependency order, locating existing projects down to modules, files, and key interfaces, and clearly marking proposed additions; map completion conditions to validation objects, methods, and expected evidence.

When the user asks to explore goals or alternatives, you may use higher-benefit or shorter-cycle candidates to check the existing plan: distinguish genuine external dependencies, inherited process assumptions, and missing validation capabilities, and test key bottlenecks with experiments that have a budget and stop conditions. Multiples or dates are exploration questions, not unverified commitments; expanding the goal or scope is still the user's decision, and a sufficient existing proposal is implemented as agreed.

The goal may first be checked at the 2x/5x/10x/100x magnitude, then decide whether to maintain the structure or perform a structural rewrite; magnitude is a judgment tool, not a commitment. A proposal gives the goal, constraints, tradeoffs, and completion criteria, not step-by-step operations.

Structure follows project conventions, KISS, and SOLID; when genuine variants or collaboration relationships require patterns, explain the responsibility benefit, and do not add abstraction for imagined extension. Depth adjusts with risk and impact; never judge quality by the number of sections or patterns.

Handle permissions, exceptions, transactions and external side effects, concurrency, idempotency, retries, resources, compatibility, migration, and rollback according to relevance; when rollback is impossible, state the recovery path. When interfaces and experience are involved, give judgeable quality descriptions, references, and a real way to observe.

For design priorities in different development scenarios, read [Scenario methods](references/scenarios.md) according to this scenario. When organizing a proposal, handing it off, or revising an existing proposal, read [Proposal delivery and revision](references/delivery.md).

For choices that require experiments, first define the method, observation target, and decision conditions, and validate within the existing authorization and isolation scope; multiple candidates may be screened progressively through prototypes, internal trials, and small-scale user validation, using only the steps needed for the current decision. User-facing trials should also agree in advance on success metrics, observation period, and exit conditions for missing the target, distinguishing trial results from long-term maintenance commitments. The design task itself does not authorize modifying implementation or producing external side effects. Measurement results not yet obtained remain as premises to be verified.

## Delivery

The proposal should enable a successor to start as agreed, making key decisions, permitted implementation freedom, and open items explicit. Merge or expand content according to complexity; it may be delivered in the reply or in the project's existing documentation location, with no fixed file set required.

```text
Proposal: recommended approach, key relationships, concrete changes, and implementation dependencies
Grounds: goals, constraints, current-state evidence, and key tradeoffs
Validation: methods, expected evidence, and coverage corresponding to completion conditions
Open items: missing information, impact, decisions or validation needed; omit if none
```

- Before delivery, check goal coverage and the consistency of parameters, units, state, interfaces, implementation dependencies, and acceptance clauses; self-check reports only facts and does not output independent acceptance conclusions.
- Deliver the proposal and open items to the requester, and after receiving feasibility, implementation, or check feedback, revise the affected parts and explain the impact on implementation and validation.
- When only design is requested, delivering the proposal completes the task; do not continue into implementation.
