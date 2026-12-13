---
name: code-like-me
description: Follow the project's existing conventions in actual code changes. Use for adding a feature, changing existing behavior, or implementing an accepted proposal; not for defect fixes, behavior-preserving refactoring, performance optimization, read-only analysis, pure documentation maintenance, or mechanical changes.
---

# code-like-me

## Applicability

- Applies: adding a feature, changing existing behavior, implementing an accepted proposal, and code changes needed to realize behavior within the existing structure.
- Does not apply: defect fixes, behavior-preserving refactoring, metric-driven performance optimization, read-only analysis, pure documentation maintenance, and mechanical changes that require no judgment, such as generated code, automatic formatting, lock files, or version number bumps; the first three are handled by the requester selecting the corresponding skill by activity, and the rest as the original task.
- Invocation basis: the user's request, or code changes necessary to accomplish the user's goal. Merely viewing code is not grounds for invocation, and you must not expand it into cleanup, renaming, or refactoring tasks to trigger this skill on your own; when investigation shows code genuinely needs changes within the authorized scope, use this skill then.
- Boundary: this skill reports only the actual changes and their impact scope, the checks actually run, and uncovered items; it does not judge pass or fail, and does not commit or rewrite history; whether to accept is for the user to decide.
- Business correctness, security, permissions, contracts, user authorization, and truthful reporting are the baseline; they are not relaxed for goals or tactics.

## Adjacent skills

- Defect fix: `code-bugfix`, reproducing the problem and pinning it with a failing test.
- Behavior-preserving restructuring: `code-refactor`, establishing a behavior baseline first.
- Performance problem with a metric and baseline: `code-perf`, locating the bottleneck before changing code.
- Requirement brief: `requirement-brief`; technical design: `design`; task decomposition: `task-breakdown`; independent verdict: `acceptance`.
- When several skills match, choose the narrowest activity; when still unclear, stop and list the candidates for the user instead of re-entering the routing skill.
- These handoffs are chosen by the requester or orchestrator; this skill does not automatically invoke other skills.

Before starting, clarify the target behavior, the established proposal, the impact scope, contracts to preserve, and acceptance requirements; check the working tree state and existing modifications to target files. When requirements and design are clear, implement directly without redesigning or confirming step by step.

"Like me" refers to the naming, responsibility division, flow, branching, collection transformation, exception logging, and comment conventions embodied by multiple consistent, well-maintained existing implementations in the current project, within the same module or responsibility boundary as the current requirement. It is a personal preference and does not override user requirements, project standards, or design principles; when there is no related implementation, fill in according to user requirements, project standards, and design principles, and when there is still no basis, use language conventions. Take only style, not business behavior or known defects.

## 1. Priority and contracts

1. **Explicit user requirements**: functionality, constraints, technology choices, and change scope.
2. **Project standards**: architecture, technology stack, coding standards, interface contracts, and module conventions.
3. **Design principles**: KISS, SOLID, and the rule of using design patterns for complex business logic and composing them by responsibility; principles constrain only the code changed this time and do not authorize expanding the change scope.
4. **Personal coding preferences**: when the above do not establish a convention, adopt this skill's organization; personal habits identified from existing implementations are likewise constrained by item 3.

- By default, preserve existing parameter, return, exception, serialization, and side-effect contracts; when a change is authorized, update callers, tests, and compatibility accordingly.
- When an internal API changes and there is no external compatibility requirement, migrate all callers in the same batch and delete the old path; do not keep a parallel implementation. When external compatibility is required, preserve it per contract and state the scope.
- Implementation is delivered against user-observable behavior and outcomes; implementation convenience cannot replace requirement outcomes.
- Never let personal preference or habits learned from existing implementations override project standards, design principles, or necessary safeguards; never introduce structures that violate KISS/SOLID or the rules for using design patterns on the grounds of "matching the current module", and never copy package names, frameworks, business models, or technology choices across projects.

## 2. Change strategy

By default, make the minimal sufficient change within the existing structure: change only the paths needed to achieve the goal, preserve existing contracts, perform no unrelated refactoring, formatting, or dependency upgrades, and keep no parallel implementations. Minimal sufficiency is not the fewest lines; verify it with completion criteria and actual checks. When the existing structure cannot accommodate the goal, first switch to another feasible approach within the authorized scope; stop only when user requirements, contracts, or genuine technical dependencies require it, and explain the blocker and the approaches already tried.

Rewrite only when the goal requires a structural change: when the goal requires an order-of-magnitude improvement, the existing model cannot naturally accommodate it, or repeated minimal changes still cannot reach the goal, first assess whether the existing structure still holds; when a rewrite is needed, obtain explicit authorization, define the target model, migration path, and rollback first, then migrate callers and delete the old path in the same batch. Behavior changes require authorization; performance goals require a baseline, same-environment comparison, run count, and variance. Without authorization, only propose; never rewrite on your own.

- Strategy determines change authorization; risk determines the depth of analysis and self-check; never judge depth by the number of changed lines.
- During a move, preserve existing behavior, record known defects separately, and require separate authorization to fix them.
- Never mismatch strategy, set depth by change size, make unrelated changes, formalize the process, skim over rules, misjudge preferences, or overwrite user modifications.

During investigation, first read applicable standards and project instructions; identify relevant implementations per the definition of "like me" above. Confirm information yourself when it can be determined from the project, callers, or contracts, and ask only when it affects correctness and cannot be determined.

## 3. Design and implementation

- Prefer reusing the project's existing types, interfaces, components, and extension mechanisms; implement within the established architecture and do not adjust the architecture on your own.
- When following style, prefer referencing 2–3 comparable implementations in the same module; when no stable precedent exists, fill in according to the priority order, and do not write personal preferences into general rules.
- Within the authorized scope, when complex business logic has genuine multiple variants, multiple reasons for change, or multi-party collaboration, and direct implementation would duplicate branches, create coupling, or require repeated changes, use design patterns, and compose multiple patterns by responsibility; patterns are driven by actual variants, and are not applied to a single implementation, to something directly expressible, or to variations lacking evidence, nor are patterns stacked that only add indirection or demonstrate structure.

- Patterns and their composition must satisfy both KISS (simplest sufficient; added structure must eliminate real branches, duplication, or coupling) and SOLID (single responsibility, extension driven by real variants, substitutable contracts, interfaces split by consumer, dependencies on stable abstractions); when either is unsatisfied, first simplify the structure or consolidate responsibilities, and never judge design depth by the number of patterns.
- Test structure by reader burden: can a new reader answer "where does X come from, what can change X" without tracing layer by layer? If not, merge wrappers that only forward once, narrow the scope of mutable state, or eliminate hidden state that requires synchronization in multiple places.

Read design and implementation rules as needed:

- When accepting a proposal handoff, read [Proposal handoff](references/design.md#proposal-handoff); independent coding does not require calling other skills first.
- For changes involving structural, contract, or behavioral risk, read [Design and implementation rules](references/design.md); look up the corresponding sections in the same document for comments, logging, and formatting as needed.
- Only when the task involves Java code, read [Java coding rules](references/java.md) in full.

## Delivery

```text
Change summary: one or two sentences summarizing the actual changes; when accepting a proposal, state deviations
Impact scope: what is actually affected, not a file list; put unchecked parts under not covered
Checks: checks, commands, or operations actually run and their results, plus evidence required by the goal
Not covered: unperformed, unconfirmed, or remaining limitations
```

- For small changes, the four items may each be one line, but must not be omitted; when the user explicitly requires another format or no report, follow their request, but still truthfully state checks that were not run.
- List unconfirmed items separately and do not treat them as done; do not report code inspection or local simulation as actual integration or deployment results.
- Do not substitute "checked according to the skill" for actual results; checks not run, subagent self-reports, and compilation passing cannot replace actual behavior or test validation.
