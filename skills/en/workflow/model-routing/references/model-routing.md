# Role model routing reference

This file supplements the configuration format, merge rules, and host mapping. For the execution entry point and output requirements, see [SKILL.md](../SKILL.md); for built-in defaults, see [assets/roles.json](../assets/roles.json); for a copyable template, see [assets/roles.example.json](../assets/roles.example.json).

## Configuration location

- Project level: `<project root>/.agent-team/roles.json`. Affects only the current project; you may write only the fields that need overriding.
- Built-in default: [assets/roles.json](../assets/roles.json). Overwritten when the skill is upgraded; do not edit directly.

Global role configuration is not read. When cross-project defaults are needed, copy the common fields into each project's `.agent-team/roles.json`. When the configuration file does not exist, use the built-in default normally without error.

## Configuration format

Use standard JSON only; comments are not supported. Top-level fields:

| Field | Description |
| --- | --- |
| `version` | Currently `1`; missing is treated as `1`, and a value greater than `1` is reported with the built-in default used. |
| `roles` | Role defaults, keyed by `leader`, `designer`, `builder`, `reviewer`. |
| `complexity` | Overrides role values by `small` / `medium` / `large`. |

A role object has only two fields:

| Field | Allowed values |
| --- | --- |
| `model` | A string or `inherit`; the concrete model name is validated by the host. |
| `reasoning_effort` | `inherit`, `low`, `medium`, `high`, `xhigh`, `max`. |

Example:

```json
{
  "version": 1,
  "roles": {
    "designer": { "model": "opus", "reasoning_effort": "high" },
    "builder": { "model": "sonnet", "reasoning_effort": "medium" },
    "reviewer": { "model": "opus", "reasoning_effort": "high" }
  },
  "complexity": {
    "large": {
      "designer": { "reasoning_effort": "xhigh" },
      "builder": { "reasoning_effort": "high" },
      "reviewer": { "reasoning_effort": "xhigh" }
    }
  }
}
```

Configuration merges by field, not by whole-section override; overriding only `reasoning_effort` does not lose the same role's `model`.

Project configuration stores only generic values. When the same project is used across hosts with different model names, substitute per host at dispatch time or specify explicitly in the conversation; do not stuff multiple hosts' model names back into the configuration file. Example model names are written for Claude Code; for Codex, replace them with names that host supports or write `inherit`.

## Merge order

Each field is looked up independently, first match wins:

1. Explicit specification by the user in the conversation.
2. Project `complexity.<level>.<role>.<field>`.
3. Project `roles.<role>.<field>`.
4. Built-in `complexity.<level>.<role>.<field>`.
5. Built-in `roles.<role>.<field>`.
6. `inherit`.

Only an omitted field falls through to the next level; writing `inherit` means handing it to the host to inherit and no longer falling through. Use `inherit` only when the field is missing in all configuration layers.

## Built-in defaults

All models default to `inherit`; `roles` is the base value for `medium`, and `small` and `large` override only the reasoning effort:

| Complexity | Leader | Designer | Builder | Reviewer |
| --- | --- | --- | --- | --- |
| `small` | inherit | medium | medium | medium |
| `medium` | inherit | high | medium | high |
| `large` | inherit | xhigh | high | xhigh |

Judgment roles (Designer, Reviewer) are one tier higher than execution roles (Builder); as complexity rises, everything shifts up. The Leader is usually the main thread, so the configuration may not apply.

## Complexity

Follows `agent-team`'s judgment:

| Tier | Applicable scenario |
| --- | --- |
| `small` | Clear goal, local scope, no key trade-offs, low risk. |
| `medium` | Involves multiple files/modules interacting, requires plan trade-offs, or has clear acceptance criteria. |
| `large` | Cross-system, high risk, high uncertainty, or requires multi-party parallel collaboration. |

When the user has specified complexity, adopt it strictly and do not silently downgrade because "the change looks small"; when on-site facts clearly conflict with the specification, first explain the facts and impact and let the user confirm whether to adjust.

## Host mapping

### Claude Code

| Item | Rule |
| --- | --- |
| Invocation parameter `model` | Accepts only the four aliases `sonnet`, `opus`, `haiku`, `fable`; does not accept full model IDs or `inherit`. Omitting the parameter means inherit. |
| agent definition `model` | The frontmatter of `.claude/agents/<role>.md` supports aliases, full model IDs, and `inherit`. |
| Reasoning effort | Both the field and the invocation parameter are `effort`, supporting `low`, `medium`, `high`, `xhigh`, `max`. Do not write `reasoning_effort` or `thinking`. |
| Inheritance | Write `model: inherit` / `effort: inherit` in the agent definition; the invocation parameter can only be omitted. |
| Override and fallback | `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` ignores the models in agent definitions and invocation parameters; `fork` ignores model/effort; an allowlist may trigger a host fallback. |

### Codex CLI

| Item | Rule |
| --- | --- |
| agent definition | `~/.codex/agents/*.toml` or `.codex/agents/*.toml`; fields include `model` and `model_reasoning_effort`. |
| Inheritance | Omit the field and do not use the `inherit` keyword. |
| Reasoning effort | `model_reasoning_effort`, commonly `low`, `medium`, `high`, `xhigh`. |
| Version differences | Support for passing model/effort per spawn varies by version; the stable surface is per-agent TOML. Check host capabilities before dispatch. |

### Other hosts

- When per-role model/effort is supported, apply it with the corresponding parameters and check the actual schema.
- When only a global model or global tier is supported, report "global only" and do not claim per-role effect.
- When it is not supported at all, use `inherit`, report once, and do not block other work.

## Failures and reporting

- **Configuration missing**: use the built-in default and continue normally.
- **Invalid configuration**: report the specific path and key; pause dispatch for affected roles while other independent work can continue.
- **Host does not support the specified value**: report the specific model or tier, source, and reason for lack of support; do not silently swap models or downgrade.
- **Environment variable override**: report "configuration not in effect", for example `CLAUDE_CODE_EFFORT_LEVEL` or `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`.
- **Full model ID cannot be applied via invocation parameters**: look for an agent definition; when none exists, report it and do not create files automatically.
- **Role sharing**: when the same executor serves multiple roles, execute at the higher reasoning tier; on a model conflict, report it and let the Leader choose.
- **Host confirmation**: state the planned value, actually submitted value, and host-confirmed value separately; when the host does not return confirmation, write "submitted, unconfirmed".

## Manual checks

1. `assets/roles.json` and `assets/roles.example.json` are valid JSON, and the default table matches this document.
2. The relative links from `SKILL.md`, this document, and `assets/` are reachable.
3. The merge order and `inherit` semantics do not contradict each other.
4. The field names for Claude Code and Codex are not mixed: Claude Code uses `effort`; Codex uses `model_reasoning_effort`.
5. Verify actual host behavior in a new session; a file existing or configuration being readable does not mean the host has executed according to the route.