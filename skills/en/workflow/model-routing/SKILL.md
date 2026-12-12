---
name: model-routing
description: Resolves each role's model and reasoning effort for multi-role workflows by task complexity, outputting a routing table from project configuration and built-in defaults.
disable-model-invocation: true
---

# Model Routing

After explicit invocation, resolve the model and reasoning effort for this round's task for the Leader, Designer, Builder, and Reviewer of a multi-role workflow (such as `agent-team`), and output an executable routing table. The routing result only determines dispatch parameters for enabled roles; it does not decide which roles to enable, how to schedule, or how to divide work.

## Applicability

- Applies: resolving routing before dispatch in a multi-role workflow, or re-resolving routing for later dispatch after the task has started.
- Does not apply: single-role tasks, changing role responsibilities or scheduling, or treating the routing result as a token/cost quota.

## Usage

```text
$model-routing $agent-team Complete this requirement: ...
```

First resolve routing and output the routing table as the basis for the model and reasoning effort when the host / Leader dispatches each role; the host can just follow the table, and `agent-team` or other skills do not need any built-in routing hooks. It can also be invoked separately after the task has started to re-resolve routing for later dispatch. When not explicitly invoked, this skill does not intervene; the host decides on its own or inherits.

## Reading and resolving

1. Read [assets/roles.json](assets/roles.json) as the built-in default; when `.agent-team/roles.json` exists in the project root, read the project override. Without a project file, use the built-in default directly.
2. Confirm the task complexity `small` / `medium` / `large`. Adopt it when the user specifies it; otherwise judge by `agent-team`'s complexity definition and record the rationale. When different workflows have different complexity, resolve them separately.
3. Merge each field independently, first match wins:
   1. Explicit specification in the conversation;
   2. Project configuration `complexity.<level>.<role>.<field>`;
   3. Project configuration `roles.<role>.<field>`;
   4. Built-in default `complexity.<level>.<role>.<field>`;
   5. Built-in default `roles.<role>.<field>`;
   6. `inherit`.
   Only an omitted field falls through to the next level; writing `inherit` means handing it to the host to inherit and no longer falling through.
4. Output the routing table, indicating each value's source and host limitations; when needed, hand it to the host adaptation layer to apply.

Configuration uses only the three top-level fields `version`, `roles`, and `complexity`; do not create a global configuration, nor `hosts` or `defaults` sections. Host field differences are mapped by reference at dispatch time and are not written into the routing configuration. For the detailed format, built-in defaults, host mapping, and failure handling, see [references/model-routing.md](references/model-routing.md).

## Key constraints

- **No silent substitution**: when the host does not support the specified model or tier, the configuration is invalid, or an environment variable overrides it, report the specific value, source, and impact, and do not swap models, downgrade tiers, or ignore overrides without authorization. When the user has authorized an alternative configuration, explain the change.
- **Check the host schema first**: Claude Code's invocation parameter `model` accepts only aliases; full IDs and `inherit` require an agent definition; the reasoning effort field is `effort`, not `reasoning_effort`. Codex's stable surface is per-agent TOML, with the field `model_reasoning_effort`. Pass values per the actual schema and do not guess parameters.
- **Do not change responsibilities or scheduling**: the routing table does not enable or disable roles and does not change the complexity judgment, parallel method, write ownership, or review independence. The role combination is still decided by `agent-team` / the host.
- **Review independence**: the reviewer should use a different model or provider from the builder where possible; when only the same source is possible, report the limitation and do not treat a same-source self-review as independent review.
- **Do not write host configuration automatically**: do not create or modify `.claude/agents/*.md`, `~/.codex/agents/*.toml`, or user configuration without authorization; when a host definition is needed, report it and provide a template or ask the user for authorization.
- **Routing gives tiers, not cost**: this refers to model tier and reasoning effort caps, not a token/cost quota; the host's own limits such as `maxEffortLevel` still apply, and the lower of the two wins.

## Delivery

```text
Status: fully resolved / partially resolved / unconfirmed
Complexity: medium (rationale: ...)
leader:   model=inherit, effort=inherit (main thread, not applicable)
designer: model=inherit, effort=high (project roles)
builder:  model=sonnet,  effort=medium (project complexity.medium)
reviewer: model=inherit, effort=high (built-in roles)
```

List only the roles actually enabled; explain why roles that are unused or not applicable are omitted. State the planned value, the actually submitted value, and the host-confirmed value separately; when the host does not return confirmation, write "submitted, unconfirmed" and the conclusion is "partially resolved" or "unconfirmed", which does not count as a complete delivery.