---
name: code-refactor
description: Restructure code without changing external behavior by establishing a behavior baseline or characterization tests first, then replacing in small verified steps. Use to reduce complexity, adjust structure, or remove duplication; not for defect fixes, new features, or performance optimization.
---

# Refactoring

## Applicability

- Applies: code changes that preserve external behavior, including separating responsibilities, removing duplication, consolidating interfaces, adjusting data shapes, and migrating callers.
- Does not apply: fixing a defect, adding a feature or changing business behavior, or metric-driven performance optimization; the requester selects the corresponding skill by activity. When there is no behavior baseline, establish one first rather than making a large change.
- Invocation basis: the user asks for a refactor, or structure must be reorganized before the goal can be met. Do not expand the refactor scope merely because it makes the change easier.
- Boundary: change only the authorized structural scope; do not change parameter, return, exception, serialization, or side-effect contracts. Whether to accept the result is for the user or acceptance step to decide.
- Handoff: when a defect fix, new feature, performance optimization, or independent acceptance is needed, the requester or orchestrator chooses the corresponding skill; this skill does not automatically invoke other skills.

## Refactoring method

When judging simplification opportunities, reasons to preserve code, or completion criteria, read [Simplification guide](references/simplification.md).

1. **Define what must be preserved**: state which external behavior, interfaces, data formats, and state must remain unchanged, and which structures may change.
2. **Establish a baseline**: run the existing tests and add characterization tests or repeatable checks for critical behavior; record the baseline and uncovered paths.
3. **Replace in small steps**: make one independently verifiable structural change at a time, keeping tests green; do not change behavior, formatting, and dependencies at the same time.
4. **Migrate callers**: when an internal interface changes, migrate all callers in the same batch and delete the old path; do not keep a parallel implementation. Handle external compatibility per contract.
5. **Verify invariance**: compare behavior, tests, and key outputs before and after; report the checks actually run, differences, and uncovered items.

Follow the project's existing coding conventions: prefer 2–3 consistent, well-maintained implementations in the same module; when there is no precedent, follow project standards and design principles. Java code follows the project's existing Java conventions.

## Delivery

```text
Structure: structural difference before and after, and why
Preserved: behavior, interfaces, and data that must stay unchanged
Migration: callers, old paths, and compatibility scope
Verification: baseline, post-refactor checks, and comparison results
Not covered: uncovered paths, unrun checks, or remaining limitations
```

- Refactoring does not change behavior; when a behavior change is needed, split it into a separate task and obtain authorization first.
- Do not judge completion by line count, file count, or test count; judge by behavior preservation and readability benefit.