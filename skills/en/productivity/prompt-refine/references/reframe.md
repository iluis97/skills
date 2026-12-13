# Terminology Reframe

Read when the user cannot explain the problem or direction clearly. First read the user's own files, code, and original words, and extract expert terminology from them. Do not work backward from secondhand summaries, and do not invent terms or sources from model memory.

Terminology is only used to name problems the user already faces; do not use it to create new needs or expand scope for the user.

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

## Completion criteria

- Terms are ordered by impact, not alphabetically or by familiarity.
- The rewrite only replaces formulations; it does not decide goals, scope, or authorization for the user.
- For terms without a verifiable source, downgrade the explanation or delete it.