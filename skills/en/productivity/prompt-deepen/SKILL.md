---
name: prompt-deepen
description: Make a task deeper rather than bigger: first compare it against domain experts' practices, primary materials, specific methods, and independent verification, then rewrite the prompt around these four points; leave choices that experiments can settle to prototypes and observation, and preference choices to the user.
disable-model-invocation: true
---

# Deepen the Task

After invocation, do not expand the requirements first; instead find the deeper layer of the task, then rewrite the prompt according to that layer. Deepening means increasing the density of method and evidence, not adding features, length, or deliverables.

## Applicability

- Applies: the task description stops at "make an X"; you worry that the prompt only drives surface output; you want the agent to start from primary materials like a domain expert; you need to define verification before starting.
- Does not apply: when the task is already clear and only the wording needs polishing, use `prompt-refine`; when goals and scope need confirmation first, use `gets-me`; when the user only wants to add features or requirements.
- When the user has not provided the original task, first ask for the original prompt and existing materials.
- Do not increase scope for the user: deepening does not change the goal, deliverables, or authorization.

## Answer four things first

Before rewriting, explain each item:

1. **The extra step an expert would take**: what top practitioners in this field would do here that the user did not request.
2. **The most original materials**: which primary materials an expert would start from, rather than conclusions, summaries, or secondhand retellings already digested by others.
3. **Specific methods and tools**: which nameable methods, tools, and checks they would use, not vague phrases like "in-depth analysis."
4. **Independent verification**: besides the user or the model itself, what can prove the result is correct, such as experiments, data, upstream sources, reproducible run results, or third-party checks.

## Rewrite the prompt

- Write the four points above into the rewritten prompt; what it asks for is these four things, not more tasks.
- Choices that experiments can settle: ask the agent to build a minimal prototype, recommend an option based on actually observed results, and explain what was observed.
- Product or preference choices that experiments cannot settle: explicitly leave them to the user; do not let the agent decide on the user's behalf.
- Keep the user's original goals, constraints, delivery format, and authorization; do not use "deepening" to expand scope or add deliverables.
- When a key item among the four cannot be determined from the materials, mark the gap; do not invent expert practices, method names, or verification sources.
- After the plan or first draft is out, ask one follow-up: if this project were your own, what would you do? What did I miss? Add the worthwhile parts to the prompt.
- When the agent says it cannot do something, first ask for three alternative approaches, then decide whether to accept it; do not treat the first refusal as the conclusion.

## Delivery

```text
Before deepening: <where the original task stopped at the surface>
After deepening: <where it is deeper, not bigger>

Four things
1. Extra expert step: <...>
2. Primary materials: <...>
3. Methods and tools: <...>
4. Independent verification: <...>

Rewritten prompt
<full prompt, including constraints on prototypes and who owns choices>

Needed additions: <key materials affecting deepening; write "none" if there are none>
```

- Give the judgment on the four things first, then the rewritten prompt; when the user only wants the result, give the prompt first, then the judgment.
- Do not measure depth by length; delete sentences that cannot change the approach or verification.
- For choices that cannot be settled by experiments, explicitly write "your call"; do not choose for the user.