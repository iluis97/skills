# Scenario methods

Read by the [skill entry](../SKILL.md) according to the task scenario; apply only content relevant to the current goal. Combine across scenarios according to actual dependencies, without expanding the scope.

## Magnitude judgment

First judge the target magnitude: 2x/5x is usually optimization within the same structure; 10x requires re-checking whether the plan, data shapes, and interfaces still hold; 100x usually requires changing the product, architecture, or way of collaboration. Magnitude is a judgment tool, not a commitment; expanding the goal or scope is still the user's decision.

## Feature change

- Implement user behavior and business rules at entry points, data, state, interfaces, and normal/failure paths, explaining callers, permissions, and necessary linkages.
- When the existing model cannot naturally carry the requirement, compare the cost of local extension versus reorganizing core relationships; recommend a sufficient and maintainable structure within the authorized scope.
- Make compatibility requirements for external contracts explicit. When internal interface adjustments have no external compatibility need, migrate related callers in the same batch and avoid leaving useless parallel paths.

## Defect fix

- Explain the root cause with reproduction, call chain, logs, or other direct evidence, distinguishing confirmed and to-be-verified parts. When the root cause is unclear, investigate further first and do not write a guess as a definite fix plan.
- Limit the fix location to paths supported by evidence; handle the problem there only when the problematic state itself is legitimate, otherwise trace back to where the illegal state was produced.
- Give before/after re-verification under the same conditions and the regression method for affected paths. List independent refactoring or unrelated cleanup separately as suggestions and do not mix them into the fix scope.

## Refactoring

- Make the observable behavior, parameter/return values, exceptions, side effects, and data contracts to preserve explicit, as well as the responsibilities, dependencies, or state ownership to improve.
- List the timing for migrating callers and deleting old paths, and explain how to prove behavior preservation with characterization tests, equivalence comparison, and real entry-point checks.
- Record known defects in a large migration separately; whether to fix them is determined by the task authorization, and do not quietly change behavior during the move.

## Performance optimization

- Pin down the metric, magnitude, data distribution, environment, run count, and variance, and first confirm that what is measured is indeed the target work, avoiding cache hits, unexecuted code, or environment noise.
- Derive algorithm, data structure, batching, caching, or concurrency options from evidence-based bottlenecks, explaining resource usage, invalidation strategy, consistency, and complexity costs.
- For the benefits of structural changes, express them as expectations before actual measurement; give same-definition before/after comparisons and functional regression methods, and do not promise unmeasured improvement multiples.

## Integration and migration

- For cross-system work, first define protocols, identity and permissions, data mapping, error semantics, timeouts and retries, idempotency, and side-effect boundaries.
- Define switch conditions, compatibility windows, data validation, canary rollout, and recovery methods; introduce dual writes or dual reads only when the migration genuinely requires them, and state the exit conditions.
- For irreversible data changes, write down the recovery source, recoverable scope after failure, and manual intervention points, and do not assume an application rollback will automatically undo data and external side effects.
