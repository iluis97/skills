---
name: gets-me
description: State the goal, current problem, and this round's scope in your own words, separating facts from inferences. Use when a task is large, direction may drift, understanding may be inconsistent, or key tradeoffs are involved; not for pure Q&A, already-confirmed content, or tasks that must produce a requirement brief, design, or task breakdown.
---

# Understand Me

## Applicability

- Applies: larger tasks, possible direction drift, inconsistent understanding, or key tradeoffs where understanding of the goal and scope needs checking.
- Does not apply: pure Q&A; content already confirmed without new ambiguity is not re-aligned; when a requirement brief, technical design, or task breakdown must be produced, use `requirement-brief`, `design`, or `task-breakdown`.
- Boundary: this skill only aligns understanding and does not judge whether the goal is achieved; when a pass conclusion against acceptance criteria is needed, use `acceptance`.

## What to align

- **Goal**: the final result the user wants, not the action or approach they mention.
- **Problem**: the current blocker, pain point, or reason that triggered this request.
- **Scope**: how far this round needs to go and how it relates to the goal; do not expand the goal, scope, or authorization on your own, nor shrink a complete implementation the user requested into a partial fix.
- Explain only enough to judge "whether the understanding matches", do not restate all details, and do not expand the approach or task breakdown in the alignment content.

## How to align

- Base it on the current conversation, existing artifacts, and materials the user provided; phrase it to show your understanding rather than rewriting the original text as a restatement.
- Distinguish "what the user explicitly said" from "what I inferred": mark inferences near where they appear; add rationale only when it helps judge whether the understanding is correct, not as a fixed separate section.
- When there are multiple reasonable readings that affect direction, key information is missing, or the goal clearly mismatches the proposed approach, point out the key ambiguity and ask only one most critical concrete question at a time; do not decide key trade-offs for the user or fill in answers.
- When the user cannot articulate terminology or direction, first confirm their true goal and, if needed, explain key terms in plain language before restating; do not require the user to know the jargon first.
- Do not treat industry conventions, general best practices, or unfounded guesses as the user's goal.

## Completion and follow-up work

- When invoked on its own, delivering the alignment content completes this task; do not execute the original task on the user's behalf.
- When the user also explicitly asks to continue analysis, design, or implementation, proceed under the existing authorization; content already confirmed without new ambiguity does not need confirmation again.
- When there is a key ambiguity that affects direction, resolve it before pushing work that depends on it; do not turn every alignment into a fixed confirmation gate.

## Delivery

```text
Goal: <result the user wants to achieve>
Problem: <problem to solve right now>
Scope: <how far this round needs to go>
```

- By default, briefly explain the three items above without forcing a form format; append one concrete question only when there is a key ambiguity.
- After delivering the alignment content, end naturally or continue follow-up work as the user requests.
