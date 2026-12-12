# JVM Diagnostic Tool Reference

Read only when entering JVM-layer diagnostics. Choose commands according to the symptom characteristics determined in the main skill; do not run the full set of checks item by item.

## Tool Selection

- **Arthas available → prefer it**: non-invasive attachment with complete command coverage. Inside Docker, enter the container with `docker exec` and then run `java -jar arthas-boot.jar` to select the target JVM process; for a host deployment, run it directly. With multiple containers or processes, confirm the target first; do not guess.
- **Arthas unavailable → use native JDK tools**: run directly on the host, or inside Docker via `docker exec`; do not install Arthas just for diagnosis.

## Symptom → Command Mapping

Choose the corresponding direction and commands by symptom; do not run everything line by line:

| Symptom | Direction | Arthas (preferred) | Native JDK (fallback) |
| :--- | :--- | :--- | :--- |
| All requests slow, CPU high | Hot threads/methods | `thread -n` to find high-CPU threads; after `profiler start`, `profiler stop --format html` to generate a flame graph | `top -H -p <pid>` to find threads, convert the thread id to hexadecimal and compare against `jstack <pid>` |
| All requests slow, CPU low | Lock contention/blocking | `thread --state BLOCKED`; `thread -b` to check for deadlocks | `jstack <pid>` sampled multiple times to compare BLOCKED/WAITING |
| Intermittent pauses | GC pauses | `dashboard` to view GC count and duration; use `memory` to view heap pressure | `jstat -gcutil <pid> 1000` for continuous observation; check the enabled GC log |
| A single endpoint/method slow | Per-segment method timing | `trace <class-name> <method-name>` to locate the slow segment layer by layer; `watch` to observe inputs and return values | No direct equivalent; may request attaching async-profiler (requires authorization) |
| Steadily growing memory | Heap and object distribution | `memory` to view usage of each region; `heapdump /tmp/heap.hprof` to export a snapshot | `jmap -histo <pid>` to view object distribution; `jcmd <pid> GC.heap_dump /tmp/heap.hprof` to export |
| Abnormally growing thread count | Thread state distribution | `thread` to view all threads; `thread -n` and state statistics | `jcmd <pid> Thread.print` sampled multiple times for comparison |

## Docker Environment Additions

When host resources are sufficient but the service inside the container is still abnormal, check the container limits before entering the JVM layer:

```bash
# Real-time resource usage
docker stats <container>

# CPU throttling (a persistently non-zero value means throttling is happening)
# First confirm the cgroup version: cgroup2fs is v2, tmpfs is usually v1
stat -fc %T /sys/fs/cgroup
# cgroup v2 (newer systems)
cat /sys/fs/cgroup/cpu.stat | grep throttled
# cgroup v1 (older systems)
cat /sys/fs/cgroup/cpu/cpu.stat | grep throttled

# Memory limit
docker inspect <container> --format '{{.HostConfig.Memory}}'
```

JVM awareness of container CPU cores: before JDK 8u191, the thread pool and GC thread counts were computed from the host's core count by default, which could cause resource contention; check the JVM version and the `-XX:ActiveProcessorCount` setting.

## Production Safety

- `trace`/`watch`/`profiler` has runtime overhead: observe briefly, run `stop` when done, and do not keep it attached for long during peak hours.
- `heapdump` is a full heap snapshot: first confirm disk headroom and user authorization; there is a brief STW during export.
- Arthas does not change JVM parameters or restart the service; after diagnosis, confirm that `stop` exits to avoid leaving a residual agent.
- Native JDK tools (`jstack`/`jmap`) also carry a brief pause risk, so use them cautiously during peak hours; a single snapshot suits a point-in-time observation, and sampling at intervals is recommended to improve the hit rate.
