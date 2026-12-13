---
name: code-bugfix
description: Locate and fix a reproducible defect by reproducing it, pinning the behavior with a failing test, making the minimal fix, and adding regression coverage. Use for errors, failing tests, or behavior that does not match expectations; not for new features, behavior-preserving refactoring, or performance optimization.
---

# Bug Fix

## Applicability

- Applies: fixing a defect with a describable symptom, including errors, failing tests, behavior that differs from expectations, regressions, and the smallest fix for a production issue.
- Does not apply: adding a feature or changing business behavior, behavior-preserving restructuring, or metric-driven performance optimization; the requester selects the corresponding skill by activity. When there is no reproducible symptom, investigate first and do not change code on a guess.
- Invocation basis: the user reports a defect, or a defect must be fixed to accomplish the user's goal. Merely viewing code is not grounds for invocation.
- Boundary: fix only the confirmed cause; do not clean up unrelated code, expand scope, or change unrelated behavior. Whether to accept the result is for the user or acceptance step to decide.
- Handoff: when a new feature, behavior-preserving refactor, performance optimization, or independent acceptance is needed, the requester or orchestrator chooses the corresponding skill; this skill does not automatically invoke other skills.

## Fix method

When reproduction, localization, or reduction needs a more detailed decision tree, read [Diagnosis and recovery](references/triage.md).

1. **Reproduce and bound the problem**: record actual behavior, expected behavior, environment, revision, and the smallest reproduction. When it cannot be reproduced, gather evidence first rather than changing code.
2. **Locate the cause**: follow the real entry point through the call chain, data flow, state, and recent changes, separating root cause from incidental symptoms; test one hypothesis at a time.
3. **Pin the behavior with a failing test**: write a test or repeatable check that fails consistently first. When automation is impossible, explain why and give an equivalent reproduction command or procedure.
4. **Make the minimal fix**: change only the path needed to remove the root cause, preserving parameter, return, exception, serialization, and side-effect contracts; do not keep a parallel implementation or turn the fix into a refactor.
5. **Verify**: turn the failing test green and run regression checks for the affected scope; report the checks actually run, the evidence, and uncovered items.

Follow the project's existing coding conventions: prefer 2–3 consistent, well-maintained implementations in the same module; when there is no precedent, follow project standards and design principles. Java code follows the project's existing Java conventions.

## Delivery

```text
Symptom: actual behavior, expected behavior, environment, and reproduction
Root cause: the locatable cause and its evidence
Fix: the actual change and its impact scope
Verification: failing test, regression checks, commands, or runtime results
Not covered: unreproduced, unrun, or remaining limitations
```

- Do not reuse an acceptance conclusion from before the fix; when the object has changed, re-check the affected scope.
- Do not treat "it compiles" or "it looks right" as proof that the defect is fixed; when there is no reviewable evidence, say so.