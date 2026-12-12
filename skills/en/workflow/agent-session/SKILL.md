---
name: agent-session
description: Place a task assigned to an external CLI agent into a visible or attachable session and confirm delivery; use only when explicitly invoked, not for internal sub-agents, read-only queries, or requests for silent background execution.
disable-model-invocation: true
---

# Agent Session

Hand tasks for external CLI agents to observable, attachable sessions. The host can be any agent that can execute commands; see [Session backend contract](references/contract.md) for the abstract contract and extension method; concrete commands and options are given by the implementation-layer script's `--help` and `--list-backends`.

## Applicability

- Applies: handing a coding, investigation, modification, or verification task to an external CLI agent when the user needs to see or take over the session.
- Applies: placing an external agent's session in a visible terminal or an attachable persistent terminal, or returning only the command when a session cannot be started.
- Applies: the host is any agent that can execute scripts; the skill depends only on general process availability and terminal markers, not host identity.
- Does not apply: the host modifies code directly; its own coding skill handles that.
- Does not apply: internal sub-agents, read-only queries, asking only about agent command usage, or when the user explicitly requests silent background execution.
- Does not apply: the user only wants a launch command and does not need a session created; just give the command.

## Input

- Required: the target agent command name (any CLI executable) and the task description; when the task is empty, only open a session.
- Optional: working directory, session name, whether to resume the previous session, launch/resume argv overrides, backend override, backend-private options, whether to switch focus.
- Optional: an explicit target; pass it only when the user explicitly asks to put the task into an existing session.
- Known agents have built-in launch/resume commands; other agents launch by default as an executable of the same name. Override complex commands with `--argv` and resume commands with `--resume-argv`; both can be passed repeatedly as tokens.
- The working directory defaults to the current directory; the session name defaults to the agent name plus a timestamp and a short random suffix.
- Add `--log` when a record is needed; logs are written to `$AGENT_DATA_HOME/logs/agent-session/YYYY-MM-DD.jsonl`; `--log-file` can specify a path. Logs contain only the backend, session, state, and delivery result, not the task body.
- Task text is passed as the last argv item; do not put passwords, tokens, or other credentials in it.

## Execution

1. Confirm that the task really needs to go to an external CLI agent; do not use this skill for the host's internal sub-agents.
2. Call this package's `scripts/open_session.py`; do not assemble implementation-layer commands directly:

   ```bash
   python3 scripts/open_session.py --agent my-agent --task "Task description" --cwd /path/to/repo
   ```

   Any CLI agent can be passed directly by its command name; when a subcommand or extra parameters are needed, override the argv:

   ```bash
   python3 scripts/open_session.py \
     --agent my-agent \
     --argv my-agent --argv run \
     --task "Task description" --cwd /path/to/repo
   ```

3. Create a new isolated session by default; the backend defaults to `auto`, chosen by the implementation layer for the current environment, and callers must not judge environment variables themselves or assume a particular terminal; keep the current focus by default, and add `--focus` when the session must be viewed immediately. Pass backend target options only when the user explicitly asks to enter an existing session; if creation fails, do not retry with an existing session.
4. Read the script result and report: backend identifier, session identifier, placement, state, entry method, wait/poll method, and whether the task was delivered. Do not repeat the full task text in the result.
5. When the task result is needed, run the wait command from the result once; if it is still running or cannot be confirmed, run the poll command. Do not write loops, and do not guess completion from screen text.
6. When the task was not delivered or not confirmed, do not blindly resend; preserve the screen tail and note that it may be a trust prompt, login, or launch failure, and hand it to the user. If the result contains only a command, explain that the session was not started and give the command to the user to run.
7. Resume and overrides: add `--resume` to continue the previous conversation; for other agents use `--resume-argv` to specify the full resume argv, and it must be combined with `--resume`. Use `--option key=value` uniformly for backend-private parameters; see `--list-backends` for concrete keys, and do not write them into the skill contract; specifying an existing session target also goes here. Resuming a conversation does not change the isolation rules.
8. When continuing or handing off, have the agent produce a one-page handoff per [Handoff format](references/handoff-format.md), and report the path or a summary with the result.

## Boundaries

- This skill only starts sessions and delivers tasks; it does not implement the agent's work content and does not replace the host's code-modification skill.
- Create a new isolated session by default; do not automatically put the task into the user's existing session; reuse an existing session only when the user explicitly asks.
- When a wait command exists, run it only once; when there is no wait capability, check with the poll command, without loops or guessing completion.
- Do not automatically accept the agent's trust prompts, restart terminal applications, or end the user's existing sessions.
- Do not start an invisible background session without an entry path; when only a command can be returned, return only the command.
- When delegating to an external agent, do not layer the host's own coding skill on top just because the task is coding; use that coding skill only when the host itself modifies code.
- Which host loads the skill does not affect behavior; do not assume the main session must be started by a particular agent.
- Skill definition files do not contain concrete agent or backend names; agent presets, concrete implementations, commands, and environment detection live only in the implementation layer.

## Delivery

```text
Conclusion: started / started but delivery unconfirmed / not started
Backend: backend identifier returned by the implementation layer
Session: session identifier returned by the implementation layer
Isolation: new / reused existing / no session
State: working / idle / done / blocked / error / unknown
Enter: entry method returned by the implementation layer
Wait: wait command returned by the implementation layer (may be empty)
Poll: poll command returned by the implementation layer (may be empty)
Task: delivered / unconfirmed / not delivered (reason)
Handoff: path or summary (when needed)
```
