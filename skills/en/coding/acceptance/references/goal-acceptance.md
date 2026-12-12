# Goal acceptance rules

This file is read conditionally by [`SKILL.md`](../SKILL.md): use it when accepting validation goals, acceptance criteria, metric definitions, or validation methods.

## Object of acceptance

Requirement goals, acceptance criteria, metric definitions, baselines, thresholds, validation methods, and failure conditions.

## Checks

- The goal is consistent with user requirements, business outcomes, and constraints; means are not mistaken for goals.
- Acceptance criteria are measurable and reproducible, and clearly define success, failure, and unconfirmed conditions.
- Metrics measure the right object: excluding cache hits, unexecuted code, noise, and measuring the wrong environment.
- Quantitative goals have a baseline, run count, same-environment comparison, and variance range.
- The validation method can prove the goal: tests cover the requirements, benchmarks represent real scenarios, and samples and conditions are reproducible.
- Boundaries, exceptions, and counterexamples are stated; goals that cannot be measured or verified are marked.
- If the goal does not hold, report it; do not rewrite requirements or acceptance criteria on your own.

## Acceptance criteria and scoring design

- Write criteria as 3–6 yes/no check items, each drawn from a failure actually observed; do not use a 1–5 scale, because scores do not indicate what to change.
- The judge is independent of the author; use a different model or different people when conditions allow. Calibrate first on 10 human-judged samples, and rewrite check items where judgments diverge.
- For subjective outputs (writing, design), use blind A/B evaluation: give the old and new versions together without saying which is new, and ask which is better and why.
- Run the same object repeatedly and use the distribution; do not conclude from a single result. Record cost and time, and avoid paying too high a price for a small improvement.

## Completion judgment

- `PASS`: goal, criteria, definitions, and validation method all hold, and evidence is reproducible.
- `ISSUES`: the goal conflicts with requirements, criteria are not measurable, metrics measure the wrong object, or the validation method cannot prove the goal.
- `BLOCKED`: baseline, definitions, samples, or critical conditions are missing, so judgment is impossible.

## Prohibitions

- **Unmeasurable goals**: never treat phrases such as "better, faster, more stable" without definitions as acceptance criteria.
- **Conclusions without a baseline**: never judge a quantitative goal achieved without a baseline, run count, or variance range.
- **Measuring the wrong object**: never use cache hits, unexecuted code, noise, or non-real scenarios to prove a goal.
- **Substituting tests for goals**: never use passing tests in place of the requirement goal and acceptance criteria holding.
- **Changing criteria on your own**: never modify the goal or acceptance criteria during acceptance to accommodate results.