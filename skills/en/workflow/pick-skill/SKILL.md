---
name: pick-skill
description: Explains which skill to use for the current task, why, and how to invoke it, plus what information is still needed; makes choices and recommendations only and does not execute on the user's behalf.
disable-model-invocation: true
---

# Pick a Skill

After invocation, first determine which category of work the task belongs to, then give a skill recommendation. Do not automatically invoke the recommended skill, and do not read other skills' content in place of the user's invocation; the user invokes it explicitly after confirming.

## Applicability

- Applies: the user is unsure which skill to use, or wants to understand what existing skills can do and how to combine them.
- Does not apply: the user has already specified a skill; the task itself needs no skill and is handled as ordinary Q&A or a development process.

## Skill overview

| Category | Skill | Best for |
|---|---|---|
| coding | `acceptance` | Independent acceptance of a goal, design plan, or code change |
| coding | `code-like-me` | Feature implementation, bug fixes, refactoring, performance optimization; requires actually writing or changing code |
| coding | `design` | Create or revise a technical plan based on the project's current state, covering trade-offs, implementation boundaries, and a verification plan |
| workflow | `agent-factory` | End-to-end delivery where the user submits a requirement and needs issue creation, isolated execution, independent acceptance, and automatic merge |
| workflow | `agent-session` | Put external CLI agent tasks into a visible or joinable session and confirm delivery |
| workflow | `agent-team` | Coordinate roles invoking design, coding, and acceptance skills for software development delivery |
| workflow | `gets-me` | Larger tasks, possible direction drift, or vague requirements where understanding of the goal, problem, and this round's scope needs checking |
| workflow | `model-routing` | Resolve each role's model and reasoning effort before dispatch in a multi-role workflow |
| workflow | `pick-skill` | This navigation skill |
| git | `git-commit` | When the workspace has uncommitted changes that need grouping into purpose-based commits |
| git | `git-rewrite` | Clean up local commit history by splitting, squashing, reordering, or rewriting messages |
| operations | `ops-java` | A running Java service is slow, unresponsive, or has memory or resource anomalies |
| operations | `ops-log` | Logs are accessible and a service problem needs to be located from logs and code |
| operations | `ops-ssh` | Connect to a server by nickname or address and perform remote operations within the authorized scope |
| tools | `axure-read` | Read Axure or Axhub prototype links and organize requirements |
| tools | `mqtt` | Manage MQTT configuration, publish, subscribe, and forward between brokers |
| productivity | `automation-plan` | Design recurring daily processes into a reversible automation plan |
| productivity | `plain-summary` | Compress long articles, reports, meetings, or conversations into plain-language conclusions and key points |
| productivity | `prompt-deepen` | When a task stays superficial and needs expert methods, primary material, and verification added without expanding scope |
| productivity | `prompt-refine` | Upgrade a vague prompt into an executable, verifiable task description |
| productivity | `prompt-reframe` | When the user cannot explain what they are doing and needs the problem and direction restated in expert terminology |
| productivity | `work-summary` | Organize daily work records against the full requirement and save them as Markdown |

## How to recommend

1. First look at the final result the user wants: create a technical plan, write code, review, commit, troubleshoot, read a prototype, summarize, design automation, or revise a prompt. When only a plan is needed, recommend `design`; when a complete team delivery is needed, recommend `agent-team` and explain the skill packages the actual roles require.
2. Then judge whether multiple roles or goal alignment first are needed: when scope is large, risk is high, or requirements are vague, prefer `gets-me` or `agent-team` first, then connect the specific execution skill.
3. Recommend only one primary skill; when there is a real ordering dependency, list them in order and explain each step's inputs and outputs.
4. When the user has not specified a skill, give one directly copyable invocation example; when information is needed, list only the key items that actually affect the choice.
5. When no skill matches, state directly that it is handled as an ordinary process rather than forcing one.

## Delivery

```text
Conclusion: match / partial match / no match
Recommendation: <skill name>; list in order when there are dependencies
Reason: <how the task characteristics map to the skill's responsibilities>
Invocation example: <directly copyable $skill-name + task description>
Information needed: <key information that affects the choice or execution; write "none" if there is none>
```

- A recommendation is not execution; do not begin the recommended skill's work before the user explicitly invokes it.
- Do not expand the task scope because of a recommendation, and do not package multiple skills into one implicit invocation.
