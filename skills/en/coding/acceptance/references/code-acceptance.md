# Code acceptance rules

This file is read conditionally by [`SKILL.md`](../SKILL.md): use it when accepting an actual code diff, behavior, tests, regression, or performance evidence.

## Object of acceptance

The actual code diff, observable behavior, contracts, tests, regression, and performance evidence.

## Verification

Cover normal, boundary, and failure paths per contract; when behavior changes, update tests and comments together, preferring the project's existing frameworks and check methods:

- Run available checks as required by the change; when adding key logic or changing behavior, add valuable tests according to risk. If the project has no test framework, state the limitation and do not introduce a new framework.
- Stop adding verification once related checks sufficiently cover the impact and pass; if failures appear, the impact grows, or specific doubts remain, expand or rerun the affected checks.
- For defect fixes, first establish a failing case or reproducible evidence, locate the root cause with runtime evidence, then judge; after the fix, re-verify under the same conditions and regress the affected paths. When it cannot be reproduced, tighten conditions or add observability; do not guess the cause first.
- If several consecutive fixes remain stuck on the same check or symptom, first verify the premise shared by those fixes; do not keep layering on fixes.
- Core invariants (money, limits, state transitions, concurrency, and permissions) can be stress-tested at boundaries in bulk with property-based or generative tests; if tools are unavailable, state the limitation. Modeling tools such as TLA+ can only prove that an implementation conforms to the written rules, not that the requirements themselves are correct; they do not replace actual runtime validation.
- For non-trivial mechanical bulk changes, confirm one unit first, then verify the rest of the deterministic script or codemod output; the script should be rerunnable.
- When the same problem recurs, first check whether it has been pinned down with types, architectural constraints, or automated checks; when adding a check, first confirm with a known counterexample that it fails.
- Split multi-step changes into small units that end in a checkable state; check the next unit only after the previous one passes.
- For performance optimization, first define the metric, target value, and measurement conditions; in large changes, vary only one primary factor per step, and exclude wrong measurement targets such as cache hits or unexecuted code.
- Record baseline, run count, same-environment before/after comparison, variance range, and limiting factors for performance conclusions; preserve behavioral contracts before and after structural changes unless the task explicitly authorizes a change.

## Completion judgment

A coding task is judged on the final actual diff and its impact scope, not solely on the shape of local code, the original plan, or memory of the changes.

Functional acceptance, standards review, and verification results are judged separately and cannot substitute for one another; when there are unmet or unconfirmed items, state the remaining items explicitly rather than claiming an overall pass.

- Briefly explain, against this round's goal, what was changed, what problem it solves, key grounds, the actual review and verification scope, and remaining limitations; adjust length to the problem and do not narrate the coding process again.
- `PASS`: goal, proposal premises, actual behavior, regression, and evidence hold within this scope; the code verdict carries a revision.
- `ISSUES`: provable behavior, contract, regression, or evidence problems exist.
- `BLOCKED`: revision, environment, evidence, or reviewable conditions are missing, so judgment is impossible.
- For additions, removals, or adjustments to validation and rule items, and for implementation choices involving real tradeoffs, briefly explain what was handled, why it was necessary, the impact, and verification results; other implementation choices need no item-by-item explanation.
- Distinguish code inspection, locally simulated regression, and actual integration or deployment validation, report according to what was actually executed, and do not describe the former as the latter having been completed; continue to list unmet or unconfirmed acceptance requirements.

## Prohibitions

- **Indiscriminate full checks and low-value tests**: never ignore actual impact and pile on every check, and never add tests that merely repeat implementation steps or pad the count; assertions should target observable behavior and contract outcomes.
- **Tampering with assertions and misreporting verification**: never modify correct assertions to accommodate a wrong implementation, and never report unrun checks or unconfirmed behavior as passing; compilation passing, subagent self-reports, and cached results cannot replace actual behavior validation.
- **Conclusions without a baseline or with the wrong object**: never report performance improvements or regressions without a baseline, run count, or variance range; never treat a difference smaller than the variance or a wrong measurement target (cache hits, unexecuted code, noise) as an optimization effect; and never treat a structural rewrite that lacks supporting measurements as performance optimization.
- **Exaggerating scope and concealing failures**: never describe partial results as overall completion, and never omit still-unresolved problems or verification failures.