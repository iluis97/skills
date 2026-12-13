---
name: prompt-refine
description: Diagnose and rewrite an ineffective prompt by distinguishing vague expression, insufficient depth, and missing terminology, then adding goals, primary materials, methods, and independent verification, or rewriting it with expert terms. Use when a prompt is vague, a task stays superficial, or the direction cannot be explained clearly; not for changing intent, expanding scope, inventing terms, or executing the task.
---

# Prompt Rewrite

After invocation, diagnose which layer the prompt is stuck at, then rewrite. The goal is clearer, deeper, and more verifiable, not longer; preserve the user's intent and constraints, adding only information that affects the result.

## Applicability

- Applies: a prompt is vague, the task stays superficial, or the direction or terminology cannot be explained; prompts for coding, product work, proposal writing, analysis, everyday office work, and similar scenarios; when the user gives a requirement, a sentence, or a draft.
- Does not apply: when the user asks to execute the task directly and does not need the prompt rewritten; when the original text is already complete and only needs polishing, make only necessary deletions and acceptance additions; when a requirement must become a formal brief, use `requirement-brief`; when only verbal alignment is needed, use `gets-me`; when only compressing material, use `plain-summary`.
- When the user has no draft, first ask the user to describe the goal and current state in plain language; when terminology reframing is needed but there are no materials, ask for files, code, or the user's own words.
- Do not invent facts, data, sources, terms, or business rules for the user; for missing information that affects the result, ask one key question at a time or mark it as to be added.
- Do not change the user's goals, scope, authorization, or content the user explicitly asks to keep.

## Diagnose first

Judge in order; problems may stack:

| Problem | Signal | Handling |
|---|---|---|
| Vague expression | Goal, audience, deliverable, or acceptance criteria are unclear; pleasantries, empty talk, or guesses dominate | Use "Rewrite into an executable description" below |
| Insufficient depth | The task stops at "make an X"; it only drives surface output; no primary materials, specific methods, or independent verification | Read [Deep rewrite](references/deepen.md) |
| Missing terminology | The user cannot say what they are doing and can only describe symptoms; the description may refer to several problems | Read [Terminology reframe](references/reframe.md) |

- When several problems coexist, align the goal and scope first, then add depth, and finally unify terminology; do not apply every method at once.
- State the diagnosis in one or two sentences; when the user only wants the result, give the rewritten prompt first, then the diagnosis and changes.

## Rewrite into an executable description

### What to capture

1. **Goal**: what result is ultimately needed, who it is for, and what decision it will support.
2. **Primary materials**: which raw data, documents, code, logs, interviews, or samples are available; do not let AI guess from secondhand summaries.
3. **Deliverable**: what to produce, including format, length, language, and structure; when style is sensitive, attach one example you like and one you dislike.
4. **Acceptance criteria**: what counts as done, which checkable conditions must be met, and which situations count as failure.
5. **Boundaries**: what cannot be changed, what must not be touched, what must be preserved, and which authorizations are involved; list approaches already tried and failed.
6. **What to do when uncertain**: whether to ask, mark assumptions, or stop when information is missing.

### How to revise

- **Delete first**: pleasantries, stacked role-play, repeated requirements, unverifiable adjectives ("more professional," "premium feel," "as perfect as possible"), and repeated emphasis with no added meaning ("extremely important," "be sure to check again carefully"); keep actual constraints and necessary review requirements.
- **Then align**: change "help me write a plan" into "for whom, solving what problem, delivering what, and how it will be accepted."
- **Leave execution space**: explain the reason behind the goal so AI can choose methods within the boundaries; keep fixed steps only when order or completeness affects the result, and do not additionally force step-by-step reasoning output or delegation to subagents. Keep processes the user explicitly requires; when there is a conflict, point out the impact.
- **Authorize questions**: state in the prompt that unclear points should be asked about before starting, at most N; do not let the model fill gaps by guessing.
- **Add evidence**: prioritize primary materials; when external information must be cited, require the source and date, and do not treat model memory as fact.
- **Define acceptance**: replace "write it better" with checkable conditions, such as "cover three exception paths and provide run logs" or "list the basis for each conclusion."
- **Change the brief, not the output**: when results repeatedly fail to meet the bar, revise the prompt and rerun; only hand-editing the output leaves no reusable improvement.
- **Leave an exit**: allow AI to say "insufficient information" or "no problems found," avoiding forced padding just to deliver.
- **Control length**: by default keep only content that affects the result; when the user wants a long prompt, add by structure, not filler.

## Insufficient depth

Read [Deep rewrite](references/deepen.md). First answer four things: the extra step an expert would take, the most original primary materials, specific methods and tools, and independent verification; then write these four into the prompt. Deepening raises the density of method and evidence; it does not add features, length, or deliverables.

## Missing terminology

Read [Terminology reframe](references/reframe.md). Disambiguate first, then extract terms from the user's own files, code, and words, verify the sources, and rewrite the original description with those terms. Do not work backward from secondhand summaries, and do not invent terms or sources from model memory.

## Adjacent skills

- For verbal alignment only: `gets-me`.
- For a formal requirement brief: `requirement-brief`.
- For a technical proposal: `design`.
- For compressing material only: `plain-summary`.
- For direct execution: hand off to the corresponding execution skill; this skill does not execute the task.

## Delivery

Give the rewritten prompt first, then briefly explain the diagnosis, changes, and missing items:

```text
Status: rewritten / partially rewritten / insufficient information
Diagnosis: vague expression / insufficient depth / missing terminology (select all that apply)

[Rewritten prompt]
...

[Changes]
- Added audience and acceptance criteria
- Removed the unverifiable "premium feel"
- Location of primary materials still to be added

[To confirm]
- Should the delivery format be Markdown or PPT?
```

When information is sufficient, give the result directly; when key information is missing and would affect direction, ask only one most critical question at a time.