# Design proposal acceptance rules

This file is read conditionally by [`SKILL.md`](../SKILL.md): use it when accepting a design proposal, architecture, data shapes, interfaces, migrations, or a validation plan.

## Object of acceptance

The design or proposal document, including architecture, data shapes, interface contracts, state and ownership, exceptions and transactions, concurrency and resources, migration and rollback, risks, and the validation plan.

## Checks

- The proposal covers goals and constraints: functional, non-functional, compatibility, security, permissions, compliance, and existing contracts.
- Data shapes, state, ownership, and interfaces are clear; cross-module invocation patterns and error contracts are clear.
- Failure modes, exception semantics, transaction boundaries, concurrency conflicts, idempotency, and resource release are checked against actual risks; unrelated special topics are not required.
- When migration, compatibility, or canary rollout is involved, corresponding strategies exist; when rollback is infeasible, the recovery method is stated; known defects and legacy issues are recorded separately.
- Key tradeoffs are grounded: proposal comparisons, measurement evidence, constraints, or explicit authorization, not preference.
- It complies with KISS, SOLID, and pattern rules; no abstraction is added for imagined extension, and patterns are not stacked.
- The validation plan corresponds to the acceptance criteria: it can state the validation object, method, evidence, and completion conditions.
- A proposal lacking implementation details is not a problem; but gaps that affect goals, constraints, or failure modes must be pointed out.

## Completion judgment

- `PASS`: the proposal covers goals and constraints, key risks and failure modes are handled, and the validation plan is executable.
- `ISSUES`: the proposal conflicts with goals or constraints, key failure modes are missing, tradeoffs are ungrounded, or the validation plan is not executable.
- `BLOCKED`: constraints, data, interfaces, or risk information are missing, so judgment is impossible.

## Prohibitions

- **Proposal without goals**: never accept a proposal without clear goals and acceptance criteria.
- **Structure only**: never describe only the architecture and omit failure modes, transactions, concurrency, migration, or recovery issues that affect goals.
- **Ungrounded tradeoffs**: never treat personal preference, popular frameworks, or imagined extensions as grounds for a proposal.
- **Pattern stacking**: never substitute the number of patterns for proposal quality; never stack patterns for a single implementation or imagined change.
- **Substituting implementation**: never fill in implementation details during acceptance or turn the proposal directly into code.
