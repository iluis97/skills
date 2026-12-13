---
name: plain-summary
description: Compress long articles, reports, meeting notes, code, or conversations into a plain-language conclusion and a few key points. Use when a material must be understood quickly; not for formal reports, decision records, work logs, or cases that require preserving the original text verbatim.
---

# Plain-Language Summary

After invocation, summarize directly without asking questions first. The goal is to let people understand with the fewest words: what the conclusion is, what the basis is, and what to do next.

## Applicability

- Applies: articles, reports, meeting notes, chat logs, long conversations, code changes, and investigation conclusions; when the user specifies a file, link, or paragraph, read only the specified scope.
- Does not apply: cases requiring verbatim quotation, the full meaning of legal or contract clauses, or recording work logs or timesheets; cases requiring making a decision for the user or writing a new plan. Keep key clauses in the original text; it is recommended to indicate them in a separate paragraph.
- The default reader has not read the source but understands the business; do not assume familiarity with the source's terminology.
- When the user does not specify materials, summarize the conclusions, decisions, and to-dos already confirmed in the current conversation; do not write plans or discussions as completed.
- Summarize only what is in the materials. When the materials are insufficient, contradictory, or a key conclusion cannot be confirmed, point this out in one sentence; do not fill in guesses.
- When the user asks for evaluation, suggestions, or an action plan, state it separately; do not mix it into the summary.

## Default output

Output in this order, merging where possible; length depends on the complexity of the material:

1. **One sentence**: what this content most wants to convey; give the result or judgment directly.
2. **Key points**: a small number of items, one sentence each, keeping only information that affects understanding, decisions, or action.
3. **To do**: write only when the materials contain clear action items, one per line in the form "who, does what, when."

When the user specifies word count, audience, or format, follow it. When they only say "more detail," add key evidence and necessary background, but still do not retell paragraph by paragraph.

## How to write

- **Speak plainly**: replace terminology with everyday words; for professional terms that must be kept, explain them in plain language the first time they appear.
- **Conclusion before basis**: put the most important thing first; delete background, process, and secondary details where possible.
- **Keep key numbers and conditions**: quantities, times, scope, and premises that affect the conclusion must be kept; decorative numbers may be omitted.
- **Be specific**: write "login time dropped from 3 seconds to 1 second," not "optimized performance"; write "submit the quote by Friday," not "advance related work."
- **Stay faithful to the source**: do not add causes, evaluations, or suggestions not in the source; distinguish facts, the author's views, and your own inferences, and label inferences.
- **Distinguish background from audience**: keep the background, constraints, and internal discussion that help you judge; put only information the audience needs into the summary, omitting irrelevant background and content the user would not share externally.
- **Remove the AI flavor**: use concrete actions, numbers, and conditions; delete sentences that could be pasted unchanged into any summary; do not use formulaic transitions to prop up the structure.

## Different materials

- **Articles, reports**: first find the core claims and supporting evidence, then find conclusions useful to the reader; do not retell in the order of the source's sections.
- **Meetings, chats**: prioritize decisions, to-dos, owners, deadlines, and open questions; omit pleasantries and repeated discussion.
- **Code, technical changes**: state what changed, why, and who is affected; do not explain syntax line by line.
- **Long conversations**: organize by goal, conclusion, and pending items; do not keep a chronological log by speaker order.

## Boundaries

- Do not make decisions for the user or turn the summary into a new plan; when suggestions are needed, ask first or mark them in a separate paragraph as "Suggestions."
- When the source's views are wrong or the evidence is insufficient, point it out honestly; do not endorse them just because this is "only a summary."
- When the user requests verbatim quotation, or the material consists of legal, compliance, or contract clauses, keep key clauses in the original text and do not rewrite them in plain language.

## Delivery

- Default output is the delivery: a one-sentence conclusion + a few key points + action items (if any).
- When materials are insufficient, contradictory, or a key conclusion cannot be confirmed, first explain in one sentence; do not fill in guesses.
- Before delivery, check: the conclusion has support in the materials, key numbers and conditions are retained, and there is no empty talk that could fit into any summary.