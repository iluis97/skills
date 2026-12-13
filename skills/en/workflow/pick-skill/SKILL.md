---
name: pick-skill
description: Use when a task starts, the user is unsure which skill to choose, or a task spans stages and needs orchestration; choose skills, order, and invocation from the decision tree. Not for a single obvious skill, pure Q&A, or direct execution.
---

# Pick a Skill

## Applicability

- Applies: task start or the user is unsure which skill to use; a task spans requirement, design, implementation, and acceptance stages; several skills match and priority and handoff order must be decided.
- Does not apply: the user has already named a skill; the task has a single activity with an obvious matching skill, so use that skill directly; pure Q&A or tasks that need no skill.
- Boundary: only choose and orchestrate; do not execute in place of the chosen skill. Manual skills still require explicit user invocation or confirmation; a recommendation does not expand authorization.

## Decision tree

```text
Task arrives
├─ Goal, scope, or direction unclear, align first ─────→ gets-me
├─ Define what to build, acceptance criteria, boundaries → requirement-brief
├─ Requirements exist, decide technical approach ───────→ design
├─ Requirement brief or specification exists, break into tasks → task-breakdown
├─ Change code
│  ├─ Reproducible defect ──────────────────────────────→ code-bugfix
│  ├─ Behavior-preserving structural change ────────────→ code-refactor
│  ├─ Metric, baseline, or performance regression ──────→ code-perf
│  └─ New feature, behavior change, or accepted proposal → code-like-me
├─ Review code quality before acceptance ───────────────→ code-audit
├─ Independently judge a goal, proposal, or code ───────→ acceptance
├─ Prepare a launch, canary, or rollback ───────────────→ release-readiness
├─ Diagnose a running service ──────────────────────────→ ops-java / ops-log
├─ Commit, branch, organize history, or release ────────→ git-workflow (manual)
├─ Connect to a server for remote operations ───────────→ ops-ssh (manual)
├─ Publish, subscribe, or forward MQTT ─────────────────→ mqtt (manual)
├─ Hand a task to an external CLI agent ────────────────→ agent-session (manual)
├─ Contract, issue, isolated execution, and merge ──────→ agent-factory (manual)
├─ Multi-role design, implementation, and acceptance ───→ agent-team (manual)
├─ Resolve role models and reasoning effort ────────────→ model-routing (manual)
├─ Read Axure or Axhub prototypes ──────────────────────→ axure-read
├─ Summarize, revise a prompt, or design automation ────→ plain-summary / prompt-* / automation-plan
└─ Record the current work ─────────────────────────────→ work-summary
```

## Skill overview

| Category | Skill | Best for |
|---|---|---|
| coding | `acceptance` | Independent acceptance of a goal, design proposal, or code change |
| coding | `code-audit` | Review code quality across correctness, readability, architecture, security, and performance |
| coding | `code-bugfix` | Reproducing and fixing a defect with a failing test and regression coverage |
| coding | `code-like-me` | New features, behavior changes, or implementing an accepted proposal |
| coding | `code-perf` | Performance optimization with a metric and baseline |
| coding | `code-refactor` | Behavior-preserving restructuring, deduplication, and caller migration |
| coding | `design` | Technical proposal when requirements or a specification already exist |
| coding | `requirement-brief` | Turning a vague requirement into goals, scope, acceptance criteria, and boundaries |
| coding | `task-breakdown` | Breaking a requirement or specification into dependent, verifiable tasks |
| workflow | `agent-factory` | End-to-end delivery with contract, issue, isolated execution, independent acceptance, and merge |
| workflow | `agent-session` | Putting external CLI agent tasks into a visible or joinable session |
| workflow | `agent-team` | Multi-role delivery across design, implementation, and independent acceptance |
| workflow | `gets-me` | Aligning on the goal, problem, and this round's scope |
| workflow | `model-routing` | Resolving models and reasoning effort for multi-role workflows |
| workflow | `pick-skill` | This navigation skill |
| git | `git-workflow` | Commit by change unit, branches and worktrees, pre-commit checks, history and releases |
| operations | `ops-java` | Diagnosing a running Java service |
| operations | `ops-log` | Locating a service problem from logs and code |
| operations | `ops-ssh` | Connecting to a server and performing authorized remote operations |
| operations | `release-readiness` | Checking launch, canary, monitoring, and rollback conditions |
| tools | `axure-read` | Reading Axure or Axhub prototypes and organizing requirements |
| tools | `mqtt` | Managing MQTT configuration, publishing, subscribing, and forwarding between brokers |
| productivity | `automation-plan` | Designing a rollback-capable automation plan for a recurring process |
| productivity | `plain-summary` | Compressing long articles, reports, meetings, or conversations into plain language |
| productivity | `prompt-deepen` | Making a task deeper rather than bigger |
| productivity | `prompt-refine` | Upgrading a vague prompt into an executable description |
| productivity | `prompt-reframe` | Restating a problem and direction in expert terminology |
| productivity | `work-summary` | Organizing and saving a work record from the current conversation |

## Conflicts and composition

1. **Explicit user choice wins**: when the user names a skill, follow it; if it does not apply or involves unauthorized operations, explain why and offer an alternative instead of silently switching.
2. **Narrowest activity wins**: `code-bugfix`, `code-refactor`, and `code-perf` take precedence over the general `code-like-me`; `requirement-brief`, `design`, and `task-breakdown` divide "what to build → how to build it → how to break it down" and do not replace each other. `code-audit` reports quality findings only; `acceptance` issues a verdict only; neither replaces the other.
3. **Exclude on a non-applicability match**: when a candidate's "does not apply" describes the current task, move to the next candidate; do not force a familiar skill.
4. **Order stages by dependency**: the common chain is `gets-me → requirement-brief → design → task-breakdown → code-* → code-audit → acceptance`; list only the stages the task actually needs, and do not impose the full chain on a simple task.
5. **Separate automatic and manual**: automatic skills may be entered directly under their trigger conditions; manual skills (marked "manual") require explicit user invocation or confirmation before execution. A recommendation is not authorization.
6. **When still unsure, ask one key question**: list two candidates and their difference, and ask one question that would change the choice; do not start several skills at once or package multiple skills into one implicit invocation.
7. **One-way routing and loop prevention**: this skill is used once at the task entrance, never lists itself as a recommendation, and must not be called back by another skill mid-task. Each skill may be entered at most once per task; when a handoff target has already run in this task, stop and report instead of invoking it again. Return upstream gaps to the requester instead of automatically rerunning earlier stages. `agent-factory` requires explicit user invocation; `agent-team` is invoked explicitly by the user or by `agent-factory` inside a confirmed contract.

## Delivery

```text
Choice: <skill name>; write "no match" when none applies
Order: list skills in dependency order when multiple are needed, otherwise "single skill"
Reason: how task characteristics map to the skill's responsibilities
Boundary: which skills are manual and need user confirmation; what is out of scope
Loop: whether a handoff would return to a skill already used; if so, write "stop and report"
Information needed: key information affecting the choice; write "none" if there is none
```

- When an automatic skill is chosen, continue under that skill's contract; when a manual skill is chosen, explain why and wait for explicit user invocation or confirmation.
- A recommendation does not expand task scope; when the user changes the goal, scope, or constraints, choose again.
- If the next handoff would return to a skill already used in this task, stop and report instead of forming a loop.