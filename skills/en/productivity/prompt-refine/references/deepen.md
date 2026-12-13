# Deep Rewrite

Read when a prompt stays at the surface. The goal is deeper, not bigger; do not add features, length, or deliverables, and do not change the user's goals, scope, or authorization.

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

## Completion criteria

- Do not measure depth by length; delete sentences that cannot change the approach or verification.
- For choices that cannot be settled by experiments, explicitly write "your call"; do not choose for the user.
- Deep rewriting changes only the density of method and evidence, not the user's goals, deliverables, or authorization.