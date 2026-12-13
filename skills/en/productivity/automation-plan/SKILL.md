---
name: automation-plan
description: Design a recurring daily process as a rollback-capable automation plan, making observable goals, the current state, implicit rules, human fallbacks, and verification explicit. Use when designing an automation process; not for writing scripts directly, building tools, performing irreversible operations, or technical design for a software feature; use `design` for software design.
---

# Automation Design

After invocation, design first; do not rush to write scripts or build tools. The goal is to let AI take over repetitive work while preserving necessary human judgment and rollback-capable boundaries.

## Applicability

- Applies: work repeated daily or weekly with relatively fixed steps and checkable results, such as sorting email, appointment registration, report aggregation, data entry, sending notifications, and file archiving.
- Does not apply: one-off tasks, tasks whose goals are still being explored, high-risk decisions that cannot be reviewed by a human, or technical design for a software feature. Complex software development follows the `code-like-me` or `agent-team` process.
- Human confirmation is kept by default: irreversible or externally visible actions such as outbound sending, payments, deletion, and changing production data must be decided by a human.

## Four-step process

### 1. Set the goal first, not the steps

- Clarify who should ultimately get what result, how often it happens, how large the volume is, and what an error costs; describe the goal as an observable outcome, such as "no customer appointment is missed or duplicated, and the confirmation letter goes out within 10 minutes of booking," rather than "open the spreadsheet every day and copy three columns."
- When the user cannot explain clearly, AI interviews in reverse: ask one most critical question at a time, gradually filling in the result, frequency, subjects, and consequences of failure, rather than throwing out a string of questions at once.

### 2. Hand over the old way, lock it down before starting

- Have the user describe in their own words exactly how they do it now, allowing disordered order and many details; AI only records and asks follow-ups, without judging, designing, or starting implementation. Organize the old process as "trigger → steps → judgment → output → exceptions," marking what the user explicitly said and what AI inferred. First do it manually once end to end, recording the real inputs, outputs, and time taken as a baseline; do not write the process from memory alone.
- After organizing, first confirm "this is the current state," then move to the next step; before confirmation, do not write scripts, choose tools, or give a plan.

### 3. One question at a time, uncover implicit experience

- People who are proficient at something make many subconscious judgments, such as which source to trust when times conflict, when to leave a buffer, and which customers need special handling. Ask only one question at a time, the one that most affects the result; prioritize: how to handle exceptions, how to choose between conflicts, when work must stop and ask a human, and which steps are mere historical leftovers.
- Stop when "asking further would not change the process"; do not pursue exhaustiveness. Add the answers to the current state and mark them as implicit rules.

### 4. Challenge in reverse, upgrade rather than copy

- Based on the goal and implicit rules, point out steps in the old process that can be deleted, merged, or parallelized, and subtract first. Separate into three categories: suitable for full automation, suitable for AI first drafts plus human confirmation, and must be done by humans; do not automate for automation's sake.
- When presenting the new process, explain: trigger conditions, who does each step, how failures are detected, how to roll back, and which data must not be sent externally. Implement only after the user approves the plan; when code is needed, explain the implementation boundaries and handle it according to the user's authorization.

## Operation and iteration

- Run the new process in draft mode first: prepare only, do not perform irreversible actions; only after 10 consecutive human approvals consider unattended operation.
- For each run, record human corrections, repeated requests, and manual rework; periodically propose changes to memory or the process, write them to a pending-approval file, and do not directly change the live process.
- Connect tools one at a time, read-only first, and verify with a small task after connecting; put credentials only in a tool vault or password manager, never in chat, scripts, or configuration.

## Boundaries

- Old steps are only the current state, not a design that must be preserved; exceptions and human fallbacks must be written clearly, and do not write the automation plan as a universal process.
- Do not connect external accounts, send messages, or modify production data without authorization; obtain explicit authorization first when credentials, customer data, or external sending are involved.
- Do not promise "fully automatic with no errors"; state the verification sample, coverage, and places that may still go wrong.

## Delivery

```text
Conclusion: plan pending confirmation / confirmed / implemented
Goal: <observable result, frequency, volume>
Current state: <trigger → steps → judgment → output → exceptions>
Implicit rules: <trade-offs, buffers, exceptions added by the user>
Proposed process: <steps after deletion, merging, and parallelization>
Division of labor: <full automation / AI first draft + human confirmation / must be manual>
Risks and rollback: <failure detection, retries, human fallback, data boundaries>
Verification: <real samples, criteria, coverage gaps>
Operating mode: <draft / human confirmation / automatic; graduation conditions>
Review: <record location, approval method for proposed changes>
Unconfirmed: <exceptions, authorizations, or data boundaries to be added>
```

Do not move to implementation before the plan is confirmed; when the user asks to proceed directly, advance within the authorized scope.