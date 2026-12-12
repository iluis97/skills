---
name: ops-java
description: Diagnose issues in a running Java service such as slow responses, unresponsiveness, abnormal resource usage, and steadily growing memory, attributing the cause layer by layer from host resources and runtime environment limits to the JVM and application code; prefer Arthas, fall back to native JDK tools when unavailable, and support conclusions with reviewable evidence.
disable-model-invocation: true
---

# Java Diagnostics

Proceed in the order "establish the scope → symptom characteristics → layered attribution → summarize conclusions". Conclusions are evidence-driven, each problem is analyzed on its own merits, and no causal direction is presupposed.

## Applicability

- Applies: a running Java service exhibits issues such as slow responses, unresponsiveness, abnormal resource usage, or steadily growing memory.
- Does not apply: the service has exited, restarts repeatedly, or fails immediately on startup. In these cases Arthas cannot attach, and the evidence lies in container exit codes, restart records, and startup logs; instead analyze logs with `$ops-log` and check the container exit status, and when the user specifies both, chain them in order.

First confirm the deployment form: directly on the host or in a Docker container. The form only affects the observation entry point and limit checks, not the attribution approach.

## 1. Scope and Symptom Characteristics

- First establish the service and instance (for Docker, the container), the anomaly time window (including time zone), and the affected scope; the time window is the anchor for all subsequent time judgments, so determine it first.
- Reconstruct the actual behavior, not just the user's wording: is it all requests, a few endpoints, or a single request that is affected; is it continuous, intermittent, or sudden; is it accompanied by rising resource usage, GC changes, error-rate changes, or an abnormal process state; is it related to a traffic peak or specific input. The behavior determines which layer to inspect first; do not run all checks in a fixed order.

## 2. Layered Attribution

Narrow from outside inward based on evidence; descend or step back to another layer only when each layer has evidence:

- **Host resources**: CPU load and steal, memory and swap, disk IO (iowait, write rate), network (latency, retransmission, bandwidth). Compare metrics from the anomaly period against a normal period.
- **Runtime environment limits**: for Docker deployments only—check the container CPU/memory limits against actual usage to confirm whether CPU throttling occurs or memory approaches the limit and triggers frequent GC; note differences in how the JVM perceives container limits. When resources are sufficient but the service is still abnormal, focus on this layer. Skip it for direct host deployments.
- **JVM layer**: when Arthas is available, prefer it to observe threads, GC, and memory; only when Arthas is unavailable, use native JDK tools (jcmd/jstack/jstat/jmap) for equivalent observation, and do not install Arthas just for diagnosis. For attachment methods, symptom-to-command mapping, and production safety requirements, see [references/diagnostics.md](references/diagnostics.md). Choose commands by symptom; do not run the full set item by item.
- **Code and dependencies**: use trace or stack traces to locate the specific method segment, and use the code to explain the symptom; verify the time spent in external dependencies (DB, cache, HTTP, etc.) separately to distinguish a slow service from a slow dependency.
- **Numbers and baselines**: every resource or performance conclusion carries a baseline, observation duration, number of runs, and fluctuation range; first confirm that the metric measures the target work, then judge whether it is abnormal. Differences smaller than the fluctuation, a single sample, or inconsistent measurement definitions are not taken as evidence.
- Fallbacks, retries, swallowed exceptions, and truncated values may mask the root cause: handling the problem at such a place counts as a fix only when the state that triggers the problem is itself valid; otherwise keep tracing to where it is produced.

## 3. Change Correlation

Only when a deployment or commit exists near the anomaly start time, or the symptom has newly appeared, compare recent changes: identify the suspect commit, check whether the diff touches the hot path, and use the pre-change behavior as a counter-check; when it is unrelated to the change, give the counter-evidence rather than forcing an attribution.

## 4. Operational Boundaries

- Read-only first: Arthas `trace`/`watch`/`profiler` has runtime overhead, so use it briefly and run `stop` when done, and do not keep it attached for long during peak hours; heapdump is a full snapshot, so first confirm disk headroom and user authorization.
- Do not change JVM parameters or restart the service; hand tuning and remediation suggestions to the user for decision.
- When log-side evidence is needed, prompt the user to explicitly call `$ops-log`; do not proactively load other skills.

## 5. Delivery

Lead with the conclusion, distinguishing observed facts, inferred causes, and unverified items. Key conclusions must have reviewable evidence: metrics state the source, values, baseline, and fluctuation range; JVM observations state the command and a summary of its output; code citations state the file and line.

Organize by problem complexity, omitting parts with no content:

```text
Conclusion: confirmed / partially confirmed / unconfirmed — <current state, root cause, and degree of certainty>
Scope and coverage: <service and instances; deployment form; anomaly time window and time zone; layers checked and limits>
Key findings: <facts, with evidence sources and values>
Timeline: <symptoms, first occurrence, related change points; provide only when it helps explain the course>
Root cause: <the smallest cause that explains all symptoms and its evidence chain>
Unconfirmed: <missing evidence and its impact>
Recommendations: <next verification or handling direction>
```

- An unconfirmed item does not count as an established conclusion; when evidence is missing, state it explicitly and do not fill it in with conjecture.
