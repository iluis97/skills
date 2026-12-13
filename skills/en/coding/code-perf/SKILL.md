---
name: code-perf
description: Optimize performance after defining the metric, workload, and baseline; locate the bottleneck first, make the change, then re-measure in the same environment and report variance. Use for slow responses, high resource usage, or insufficient throughput; not for speculative optimization without measurement, feature changes, or running-service diagnosis; use `ops-diagnose` for production triage.
---

# Performance Optimization

## Applicability

- Applies: optimization with an explicit performance goal or an observable regression, including latency, throughput, memory, CPU, I/O, query, and frontend load performance.
- Does not apply: speculative optimization without a metric or baseline, adding features or changing business behavior, behavior-preserving restructuring, defect fixes, or running-service diagnosis; the requester selects the corresponding skill by activity.
- Invocation basis: the user sets a performance goal, or measurement evidence shows a regression; "it might be faster" is not grounds for invocation.
- Boundary: change only paths related to the located bottleneck; do not change business contracts or observable behavior. Whether to accept the result is for the user or acceptance step to decide.
- Handoff: when a defect fix, new feature, behavior-preserving refactor, or independent acceptance is needed, the requester or orchestrator chooses the corresponding skill; this skill does not automatically invoke other skills.

## Optimization method

1. **Define the metric**: state the metric, workload, data size, environment, baseline, target, run count, and acceptable variance.
2. **Locate the bottleneck**: use profiling, sampling, query plans, flame graphs, or segment timing to find the dominant cost; separate the real bottleneck from measurement noise.
3. **Make the minimal change**: optimize one bottleneck at a time, preserving parameter, return, exception, transaction, and side-effect contracts; do not sacrifice readability for micro-optimization.
4. **Re-measure in the same environment**: rerun with the same load, data, and environment; report before/after results, run count, and variance. When there is no improvement or a regression appears, revert and explain.
5. **Verify correctness**: run tests and regression checks for the affected scope to confirm behavior is unchanged; report actual evidence and uncovered items.

Follow the project's existing coding conventions: prefer 2–3 consistent, well-maintained implementations in the same module; when there is no precedent, follow project standards and design principles. Java code follows the project's existing Java conventions.

## Delivery

```text
Metric: metric, load, data size, environment, baseline, and target
Bottleneck: the located cost source and its evidence
Change: the actual optimization and its impact scope
Re-measurement: before/after results, run count, variance, and correctness checks
Not covered: unmeasured scenarios, environment differences, or remaining limitations
```

- Do not treat a single run, a local timing, or "it looks faster" as an optimization conclusion; when there is no same-environment comparison, say so.
- Optimization must not change business outcomes; when a behavior change is needed, split it into a separate task and obtain authorization.