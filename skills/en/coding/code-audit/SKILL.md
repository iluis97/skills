---
name: code-audit
description: Review the quality of a code change across correctness, readability, architecture, security, and performance, with severity, evidence, and structural remedies. Use before committing or merging, or when reviewing code written by another agent or person; not for replacing independent acceptance, modifying code, or implementing features; use `acceptance` when a PASS/ISSUES/BLOCKED verdict is needed.
---

# Code Audit

## Applicability

- Applies: reviewing a code diff before commit or merge; reviewing code written by yourself, another agent, or a person; checking quality after a refactor, defect fix, or feature implementation.
- Does not apply: replacing independent acceptance, modifying code, implementing features, filling in a design proposal, read-only investigation, or pure documentation maintenance; handle those as their corresponding tasks.
- Invocation basis: the user asks for a code or diff review, or the task reaches a pre-merge check. Merely browsing code is not grounds for invocation.
- Boundary: read-only review; do not modify the object under review. Report problems and evidence, not a `PASS / ISSUES / BLOCKED` acceptance verdict. Whether to accept or merge is for the user or the acceptance step to decide.

## Adjacent skills

- Independent acceptance: `acceptance`; the requester decides whether to enter acceptance after the review, and this skill does not invoke it automatically.
- Implementation or repair: the requester selects `code-*` by activity; this skill does not modify code or automatically invoke other skills.

## Review method

1. **Understand the context**: read the purpose of the change, the requirement or task it serves, the expected behavior change, and the impact scope; when context is missing, state the limits of the review basis.
2. **Review the tests first**: confirm the tests cover behavior rather than implementation details, and check edge cases, error paths, and regression cases; when useful, use a mutation check to verify that the tests can actually catch a defect.
3. **Check the five axes**: examine correctness, readability, architecture, security, and performance; find high-impact problems first, then details.
4. **Verify the evidence**: check each finding against callers, guards, tests, and runtime results; mark what cannot be confirmed as open, and do not conclude from code shape alone.
5. **Propose structural remedies**: when flagging a problem, give an actionable repair direction, such as collapsing duplicate branches, separating orchestration from business logic, reusing an existing helper, or making a type boundary explicit. Do not leave only "this is complex".
6. **Severity and ordering**: order by impact, reporting correctness and security first, structural problems next, and style suggestions last. Zero findings is a valid result; do not invent findings to fill the report.

## Five axes

- **Correctness**: does it match the requirement; are boundaries, nulls, error paths, concurrency, and state handled; do the tests cover real behavior?
- **Readability**: are names clear, is control flow direct, are abstractions earning their complexity, is there dead code, a meaningless wrapper, or commented-out code?
- **Architecture**: does it follow existing patterns, are module boundaries and dependency direction sound, is feature logic leaking into shared modules, and does the refactor reduce or merely relocate complexity?
- **Security**: is input validated at boundaries, are secrets kept out of code and logs, and are permissions, injection, output encoding, and external data treated as untrusted?
- **Performance**: are there N+1 queries, unbounded loops, unpaginated lists, large objects in hot paths, or unnecessary synchronization?

## Finding severity

```text
Critical: causes data loss, a security vulnerability, broken functionality, or blocks merge
Required: a correctness, structural, or test gap that should be fixed in this change
Optional / Consider: worth considering but does not block merge
Nit: formatting, naming, or style preference the author may ignore
FYI: context only; no action needed
```

## Delivery

```text
Object: code diff, files, or revision
Scope: files, callers, and verification evidence actually reviewed
Conclusion: pass / issues found / insufficient evidence
Findings: ordered by severity, with location, impact, and repair direction
Not covered: unchecked paths, unrun checks, or review limitations
```

- The review conclusion covers only this object and scope, not unchecked parts.
- Do not present personal style preferences as defects, and do not present "no findings" as "definitely correct".
- Return findings to the requester or implementer; this skill does not modify code directly.