---
name: model-routing
description: 为多角色工作流按任务复杂度解析每个角色的模型与思考强度，按项目配置和内置默认输出路由表。
disable-model-invocation: true
---

## 适用

- 适用：多角色工作流派发前解析路由，或在任务启动后为后续派发重新解析路由。
- 不适用：单角色任务、需要改变角色职责或调度、把路由结果当作 token/费用配额。
- 路由结果只决定已启用角色的派发参数，不决定启用哪些角色、如何调度或如何分工。使用方式如 `$model-routing $agent-team 完成这个需求：……`；未显式调用时本技能不介入，宿主自行决定或继承。

## 约束

### 读取与解析

- 读取 [assets/roles.json](assets/roles.json) 作为内置默认；项目根存在 `.agent-team/roles.json` 时读取项目覆盖，不存在则使用内置默认。
- 确认任务复杂度 `small` / `medium` / `large`：用户指定时采用；未指定时按 `agent-team` 的复杂度定义判断并记录依据；不同工作流复杂度不同时分别解析。
- 每个字段独立合并，先命中者胜：对话明确指定 → 项目 `complexity.<level>.<role>.<field>` → 项目 `roles.<role>.<field>` → 内置 `complexity.<level>.<role>.<field>` → 内置 `roles.<role>.<field>` → `inherit`。省略字段才继续向下回退；写 `inherit` 表示交给宿主继承，不再回退。
- 输出路由表，标明每个值的来源和宿主限制；需要时交给宿主适配层应用。
- 配置只使用 `version`、`roles`、`complexity` 三个顶层字段，不建全局配置，也不建 `hosts` 或 `defaults` 段；宿主字段差异在派发时按参考映射，不写进路由配置。

### 约束

- 不静默替换：宿主不支持指定模型或档位、配置无效或环境变量覆盖时，报告具体值、来源和影响，不擅自换模型、降档或忽略覆盖；用户已授权替代配置时说明变化。
- 先核对宿主 schema：Claude Code 调用参数 `model` 只接受别名，完整 ID 和 `inherit` 需要 agent 定义；思考强度字段是 `effort`，不是 `reasoning_effort`。Codex 的稳定面是 per-agent TOML，字段为 `model_reasoning_effort`；按实际 schema 传值，不猜参数。
- 不改变职责与调度：路由表不启用或禁用角色，不改变复杂度判断、并行方式、写入所有权或审查独立性。reviewer 尽量使用与 builder 不同的模型或供应商，只能同源时报告限制，不把同源自评当作独立审查。
- 不自动写宿主配置：不擅自创建或修改 `.claude/agents/*.md`、`~/.codex/agents/*.toml` 或用户配置；需要宿主定义时报告并提供模板或请用户授权。
- 路由给的是模型档位和思考强度上限，不是 token/费用配额；宿主自己的 `maxEffortLevel` 等限制仍然生效，二者取较低值。

## 参考

- 配置格式、内置默认值、复杂度档位、宿主映射和失败处理见 [角色模型路由资料](references/model-routing.md)。

## 交付

```text
状态：完整解析 / 部分解析 / 未确认
复杂度：medium（依据：……）
leader:   model=inherit, effort=inherit（主线程，不适用）
designer: model=inherit, effort=high（项目 roles）
builder:  model=sonnet,  effort=medium（项目 complexity.medium）
reviewer: model=inherit, effort=high（内置 roles）
```

只列实际启用的角色；未使用或不适用的角色说明原因。分别说明计划值、实际提交值和宿主确认值；宿主不返回确认时写“已提交，未确认”，结论为“部分解析”或“未确认”，不算完整交付。