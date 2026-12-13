---
name: prompt-refine
description: Upgrade a user's vague prompt into an executable task description: align it with primary materials and objective acceptance criteria, and remove pleasantries, empty talk, and guesses. Use when a prompt is vague; not for changing the original intent, expanding scope, or executing the task.
---

# Prompt Upgrade

After invocation, rewrite the prompt the user gave so it is clearer and more verifiable, not longer. Preserve the user's intent and constraints, adding only information that affects the result.

## Applicability

- Applies: prompts for coding, product work, proposal writing, analysis, everyday office work, and similar scenarios; when the user gives a requirement, a sentence, or a draft, rewrite it directly.
- Does not apply: when the user asks to execute the task directly and does not need the prompt rewritten; when the original text is already complete and only needs polishing, make only necessary deletions and acceptance additions.
- When the user has no draft, first ask the user to describe the goal and current state in plain language.
- Do not invent facts, data, sources, or business rules for the user; for missing information that affects the result, ask one key question at a time or mark it as to be added.

## What to capture when rewriting

1. **Goal**: what result is ultimately needed, who it is for, and what decision it will support.
2. **Primary materials**: which raw data, documents, code, logs, interviews, or samples are available; do not let AI guess from secondhand summaries.
3. **Deliverable**: what to produce, including format, length, language, and structure; when style is sensitive, attach one example you like and one you dislike.
4. **Acceptance criteria**: what counts as done, which checkable conditions must be met, and which situations count as failure.
5. **Boundaries**: what cannot be changed, what must not be touched, what must be preserved, and which authorizations are involved; list approaches already tried and failed.
6. **What to do when uncertain**: whether to ask, mark assumptions, or stop when information is missing.

## How to revise

- **Delete first**: pleasantries, stacked role-play, repeated requirements, unverifiable adjectives ("more professional," "premium feel," "as perfect as possible"), and repeated emphasis with no added meaning ("extremely important," "be sure to check again carefully"); keep actual constraints and necessary review requirements.
- **Then align**: change "help me write a plan" into "for whom, solving what problem, delivering what, and how it will be accepted."
- **Leave execution space**: explain the reason behind the goal so AI can choose methods within the boundaries; keep fixed steps only when order or completeness affects the result, and do not additionally force step-by-step reasoning output or delegation to subagents. Keep processes the user explicitly requires; when there is a conflict, point out the impact.
- **Authorize questions**: state in the prompt that unclear points should be asked about before starting, at most N; do not let the model fill gaps by guessing.
- **Add evidence**: prioritize primary materials; when external information must be cited, require the source and date, and do not treat model memory as fact.
- **Define acceptance**: replace "write it better" with checkable conditions, such as "cover three exception paths and provide run logs" or "list the basis for each conclusion."
- **Change the brief, not the output**: when results repeatedly fail to meet the bar, revise the prompt and rerun; only hand-editing the output leaves no reusable improvement.
- **Leave an exit**: allow AI to say "insufficient information" or "no problems found," avoiding forced padding just to deliver.
- **Control length**: by default keep only content that affects the result; when the user wants a long prompt, add by structure, not filler.

## Boundaries

- Do not change the user's goals or authorization scope; do not rewrite content the user explicitly asks to keep.
- Do not write the prompt as a multi-thousand-word long specification; clarity and verifiability matter more than completeness.
- Do not promise "this prompt will definitely produce good results"; a prompt reduces ambiguity but does not replace checking the result.
- For high-risk content such as legal, medical, or financial matters, keep human review requirements and do not treat AI output as the final conclusion.

## Delivery

Give the rewritten prompt first, then briefly explain what changed and what is still missing:

```text
Status: rewritten / partially rewritten / insufficient information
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
