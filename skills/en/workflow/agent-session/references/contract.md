# Session backend contract

The skill itself only describes "opening a visible or attachable agent session and delivering a task". How this is implemented is decided by the session backends registered by the implementation layer; the skill definition is unaware of backend names, commands, or environment variables.

## Selection

- Explicit: when the caller provides a backend name, use that backend directly.
- Automatic: call each backend's `detect(env, which)` in turn; return the backend with the highest priority. If priorities are equal, the first registered wins.
- If no backend is available, raise an error; do not silently degrade to an invisible session.

Automatic selection depends only on general process availability and environment markers; the same skill can be loaded by different hosts, and host identity does not participate in the decision.

## Request

The core passes a uniform request to each backend:

| Field | Meaning |
| --- | --- |
| `agent` | Target agent name or executable name; not restricted to a fixed agent set |
| `agent_argv` | Launch argv for a new or resumed session; can be overridden by the caller's `--argv` / `--resume-argv` |
| `task` | First task message; may be empty |
| `cwd` | Working directory |
| `name` | Session name |
| `resume` | Whether to continue the previous session |
| `focus` | Whether to switch focus after creation; default `false` |
| `options` | Backend-private options, from repeatable `--option key=value` |
| `env` | Environment variables at call time |

The core does not interpret backend-private options; a backend reads only the keys it declares, and the core rejects unknown keys. `task` is appended by the backend to the end of `agent_argv`; therefore the agent must accept the first task as the last positional argument.

A backend uses an outermost container as the isolation unit, such as a window, workspace, session, or terminal. When the caller passes no target, the backend must create a new isolation unit and must not use the "currently selected", "most recently used", or caller's existing container. The key in `options` that specifies an existing target is the only reuse entry point; only when the caller passes it explicitly may the backend put the task into an existing container.

## Result

| Field | Meaning |
| --- | --- |
| `provider` | Backend identifier actually used |
| `session` | Session identifier; may be empty |
| `placement` | Placement for this call: `new` (new isolated session) / `existing` (reuse an explicit target) / empty (no session created) |
| `state` | Currently perceivable state: `working` / `done` / `blocked` / `error` / `idle` / `unknown`; empty means unknown or not queried |
| `wait` | A wait command that can be run once; lets the user or host wait until the current turn ends or the process exits |
| `poll` | Poll command for when there is no wait capability or waiting cannot confirm |
| `enter` | How the user enters the session; may be empty |
| `delivery` | Task status: `delivered` / `unconfirmed` / `failed` / empty |
| `status` | Runtime status reported by the backend; may be empty |
| `screen_tail` | Screen tail when delivery failed or is unconfirmed, for diagnosis |
| `command` | Used only for preview or command-only results |
| `details` | Backend-private information; the core only passes it through |

An empty `delivery` means no task was delivered this time. `unconfirmed` is not a failure but must be explicit in the result; `failed` means the backend explicitly reported that the task was not delivered.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Session created; task delivered or delivery unconfirmed |
| `2` | Parameter or option error |
| `3` | Launch failed; no session created |
| `4` | Session created, but the task was explicitly not delivered |

## Capability markers

Backends describe themselves with capability markers for the implementation layer to display and extend:

- `visible`: the session appears in a visible terminal;
- `attachable`: the user can enter it through a command or UI;
- `persistent`: the session remains after the caller exits;
- `command`: does not start a session, only returns a command.

## Invariants

1. Keep the current focus by default; switch only when explicitly requested.
2. Do not start a hidden session without an entry path; when only a command can be returned, return only the command.
3. When a task is not delivered or cannot be confirmed, do not blindly resend; preserve diagnostic information and hand it to the user.
4. Do not automatically handle trust prompts, logins, or other interactions, and do not end the user's existing sessions.
5. Skill definition files do not contain concrete backend names; adding a backend changes only the implementation layer and tests.
6. Create a new isolated session by default; do not implicitly use the currently selected, most recently used, or caller's existing container.
7. Reuse an existing session only when the caller explicitly specifies a target; a failed creation does not degrade to reuse, and when creation cannot be confirmed treat it as a failure or return only the command.
8. The result must indicate `placement`; reusing an existing session must not be disguised as a new one.
9. When `wait` exists, run it only once; if it returns that the session is still running or cannot confirm, then use `poll`. The skill itself does not write polling loops or guess completion from screen text.
10. The result must be enough for the user to perceive the session: location, entry method, state, and how to wait or poll.

## Extension

Implementing a backend requires providing a name, capability markers, private options and descriptions, a reuse target, automatic detection logic, and session-opening logic, then registering it with the implementation layer. The core CLI and skill contract do not change with the number of backends. Concrete commands and options are given by the implementation-layer script's `--help` and `--list-backends`.