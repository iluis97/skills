---
name: prompt-reframe
description: Starting from the user's own files, code, and descriptions, teach the expert terminology for what they are building; borrow terms from adjacent fields that have solved similar problems, then rewrite the original description with those terms so the requirements and direction are stated more precisely.
disable-model-invocation: true
---

# Terminology Reframe

After invocation, first read the user's own files, code, and original words, and extract expert terminology from them. Do not work backward from secondhand summaries, and do not invent terms or sources from model memory.

## Applicability

- Applies: the user cannot clearly explain what they are doing and can only describe symptoms; the description may refer to several problems at once; before making a request to an agent, the user wants to state the direction, boundaries, and acceptance accurately.
- Does not apply: when only wording needs polishing or acceptance criteria need adding, use `prompt-refine`; when the user already has a clear plan and only needs execution; when only a summary is wanted, use `plain-summary`.
- When the user provides no materials, first ask for files, code, or their original words; do not teach based on guesses.
- Terminology is only used to name problems the user already faces; do not use it to create new needs or expand scope for the user.

## Disambiguate first

If the user's description may refer to more than one problem:

1. List 2–3 problems it may refer to.
2. For each problem, give one term that can name it and one signal that distinguishes them.
3. Choose the most likely one, explain why, and then teach terms for only this direction.

## How to teach

1. **Give terms by impact**, with the number chosen to cover the core problem. For each term, state clearly:
   - the term itself;
   - a plain-language definition;
   - which part of the description it corresponds to;
   - a real project, paper, or system that uses it this way, with a link;
   - what the user can ask an agent for after learning the term.
2. **Borrow from adjacent fields**: choose 2–3 fields that have solved similar problems under other names. For each, explain what can be transferred, where the analogy breaks, and which terms can be brought back.
3. **Point out things not mentioned but worth caring about**: premises, constraints, failure modes, or costs the user overlooked.
4. **Rewrite the original description**: rewrite the user's original words with the new terms, preserving their goals, constraints, and tone, without expanding the requirements.

## Citation verification

- Actually open every link and confirm that it really uses the term in this sense.
- Delete citations that cannot be confirmed; do not replace them with vague statements like "I heard" or "some research suggests."
- Prefer primary sources: project documentation, original papers, system descriptions; use secondhand interpretations only to help find primary materials.
- No padding: do not write terms, analogies, or explanations with no content; better to give fewer terms.

## Delivery

Output in the following order; when the user's materials are insufficient, first give "Needed additions" and stop.

```text
Conclusion: <the most likely problem, and why>

Terms
1. <term>: <one-line definition>
   Corresponds to: <which part of the description>
   Source: <project/paper/system> <link>
   Can ask the agent for: <specific request>

Adjacent fields
- <field>: transferable <...>; analogy breaks <...>; terms to bring back <...>

You may not have mentioned, but should care about
- <premise/constraint/failure mode/cost>

Rewritten description
<the user's original words rewritten with the new terms>

Needed additions: <materials affecting the judgment; write "none" if there are none>
```

- Terms are ordered by impact, not alphabetically or by familiarity.
- The rewrite only replaces formulations; it does not decide goals, scope, or authorization for the user.
- Write links only after verifying them; for terms without a verifiable source, downgrade the explanation or delete it.