---
name: acceptance
description: Independently accept a specified goal, design proposal, or code change against criteria and actual evidence, reporting defects, grounds, and uncovered items. Use when an independent verdict is needed; not for implementing or modifying code, filling in a design proposal, read-only investigation, pure documentation maintenance, or code-quality review only.
---

# acceptance

## Applicability

- Applies: accepting a goal, design proposal, or code change.
- Does not apply: implementing or modifying code, filling in a design proposal, read-only investigation, pure documentation maintenance, or code-quality review only; handle these as their corresponding tasks.
- Invocation source: automatic or explicit when the user, a handoff, or the task requires an independent verdict. Obtain the original goal, criteria, valid proposal, actual results, existing evidence, and inspection scope from the current request and handoff materials.
- Boundary: independently check the specified object without standing in for implementation or design; return conclusions to the requester. They do not mean the user has accepted product preferences, key tradeoffs, or final acceptance.
- Do not modify the object under acceptance; report problems found instead of fixing them or filling in proposals on your own.
- The reviewer must not have participated in writing or modifying the object under review; the review plan must be independent of the proposal author, and code review independent of the implementer. Without independence, report only self-check facts and limitations, and do not pass this off as independent acceptance.

## Adjacent skills

- Goal acceptance uses the criteria supplied by the requester, design acceptance uses the valid proposal, and code acceptance uses the delivery of the relevant `code-*` skill.
- This skill only judges; it does not modify the object. Return issues to the requester, who decides whether to complete a specification, proposal, or task plan; this skill does not automatically invoke upstream skills.

## Mode selection

Choose the acceptance mode `goal`, `design`, or `code` as specified by the user:

- `goal`: accept requirement goals, acceptance criteria, metric definitions, and validation methods.
- `design`: accept architecture, data shapes, interfaces, state, migrations, risks, and validation plans.
- `code`: accept the actual code diff, behavior, tests, regressions, and performance evidence.

When unspecified, infer from the object: use `goal` for acceptance criteria or goal documents, `design` for design or proposal documents, and `code` for code diffs or test results; if the object cannot be determined and it affects the conclusion, explain the basis or ask. Combine across modes in the dependency order `goal → design → code`; when an upstream result does not hold, mark downstream conclusions with that premise.

You are not required to run three separate rounds of acceptance every time. Not separately performing an upstream acceptance does not automatically mean the upstream does not hold; when the current check finds goal or proposal conflicts or critical evidence gaps, state explicitly how they limit downstream conclusions.

Read the detailed rules:

- When accepting a goal, read [Goal acceptance rules](references/goal-acceptance.md).
- When accepting a design proposal, read [Design acceptance rules](references/design-acceptance.md).
- When accepting code, read [Code acceptance rules](references/code-acceptance.md).

## General principles

- Judge by actual evidence, not by the implementer's self-report, the shape of a local code snippet, or the original plan.
- Verify the conditions for the goal, proposal, and code separately; they cannot substitute for one another. When upstream is known to fail or has unconfirmed items that affect the conclusion, downstream must not claim an overall pass.
- Distinguish code inspection, locally simulated regression, and actual integration or deployment validation, and report according to what was actually executed.
- List unmet or unconfirmed items separately; unconfirmed does not count as pass.
- Acceptance conclusions cover only this object, scope, and evidence; do not extend them to unchecked parts.
- You may run authorized checks and save evidence, but do not modify the object or change correct assertions to fit results. Do not pad findings when there is no provable problem; with insufficient evidence, do not judge pass merely because "no defects were found".

## Evidence and reruns

- `PASS` requires at least one reviewable piece of evidence; code acceptance must give a revision, i.e. the commit SHA or the exact range of uncommitted changes.
- `ISSUES` lists provable problems and their evidence; `BLOCKED` lists gaps, environment limitations, or reasons why verification cannot be performed; unconfirmed does not count as pass.
- If the same object cannot be judged twice in a row due to the same evidence gap, record it as a gap and return it to the requester; do not keep guessing or retry a third time.
- When machine judgment or a merge gate is needed, write the result as JSON and validate it with `scripts/validate_verdict.py check --file`; the script's `--help` gives the fields and examples.

## Delivery

```text
Verdict: PASS / ISSUES / BLOCKED
Object: goal / design / code
Revision: commit SHA or range of uncommitted changes (required for code)
Scope: objects and boundaries covered by this check
Evidence: checks actually run, commands, file:line, artifact, or results
Issues: provable defects and impact (required for ISSUES)
Not covered: unverified, unconfirmed, or remaining limitations
```

`PASS` means pass for this object and scope; `ISSUES` means provable problems exist; `BLOCKED` means insufficient evidence, inability to verify, or a blocked check. None of the three replaces the user's decisions on product preferences, key tradeoffs, and final acceptance.

- Do not modify the object under acceptance; when fixes are needed, list the problems and let the implementation or design stage handle them.
- When handing off check results, add an item-by-item comparison against the criteria and the defect facts and impact, distinguishing proposal problems, implementation problems, and items to investigate. After fixes, check the current results and re-review the affected scope and related regressions; do not carry old conclusions over to a changed object.
- Do not substitute "checked according to the skill" for actual results; checks not run, subagent self-reports, and compilation passing cannot replace behavior validation.

## Prohibitions

- **Acceptance without criteria**: never give a pass conclusion when there are no acceptance criteria, metric definitions, or completion conditions.
- **PASS without evidence**: never give `PASS` without reviewable evidence or a code revision; insufficient evidence can only yield `BLOCKED`.
- **Self-attestation and misreporting**: never report implementer self-reports, unrun checks, or unconfirmed behavior as passing; never tamper with assertions to accommodate the implementation.
- **Passing off old conclusions after modifying the object**: never reuse an original acceptance conclusion after modifying the object under acceptance; re-accept it and explain the differences.
