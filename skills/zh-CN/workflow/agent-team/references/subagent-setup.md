# 子代理生成

本文件说明角色 subagent 文件的生成方式；入口与输出要求见 [SKILL.md](../SKILL.md)。角色的模型别名与思考强度只写在项目根 `.agent-team/roles.json`，角色指令只写在技能 `assets/roles/<角色>.md`；脚本负责把两者渲染为每个宿主、每个角色单独的 subagent 文件。

## 配置文件

- 项目首次生成时，脚本会把技能内默认配置复制为 `<项目根>/.agent-team/roles.json`，此后以项目配置为准，可只改需要覆盖的角色。
- `model_aliases` 把别名映射到各宿主模型名：键为别名（如 `inherit`、`fast`、`deep`），值为 `{codex, claude}` 两组；`null` 表示该宿主省略模型字段并继承会话模型。`codex` 值写 Codex 账号可用的模型名，`claude` 值只写别名 `sonnet`、`opus`、`haiku`、`fable` 或 `inherit`。
- `roles` 键为四个角色：`leader`、`designer`、`builder`、`reviewer`。每个角色是 `{model, effort}`：`model` 引用 `model_aliases` 的别名，`effort` 支持 `low`、`medium`、`high`、`xhigh`、`max`（实际可用档位由宿主校验），`null` 表示省略并继承。
- 想完全手工管理宿主文件时，删除项目的 `.agent-team/roles.json` 后直接编辑 `.codex/agents/` 与 `.claude/agents/`，脚本不会再生成；两种模式不要混用。

## 生成脚本

```bash
python skills/zh-CN/workflow/agent-team/scripts/generate_subagents.py --project <项目根>
# 可选：--host codex|claude、--force 覆盖不一致文件、--dry-run 只打印计划
```

- Codex 写 `<项目根>/.codex/agents/<角色>.toml`（`name`、`description`、`model`、`model_reasoning_effort`、`developer_instructions`）。
- Claude Code 写 `<项目根>/.claude/agents/<角色>.md`（frontmatter `name`、`description`、`tools`、`model`、`effort`，正文为角色指令）。
- 已存在文件内容一致则跳过；不一致默认报告差异并跳过、退出码非 0，`--force` 才覆盖；脚本幂等，重复运行无副作用。

## 失败与报告

- `roles.json` 缺失时脚本生成默认配置后继续；显式 `--roles` 指向的文件缺失时报错退出，不生成。
- 配置缺少某角色的宿主组、JSON 无效或字段类型错误时报告具体键，受影响角色不生成，其他角色可继续。
- 生成成功不等于宿主已加载：派发前确认宿主能识别对应目录的文件；宿主不支持 subagent 时报告限制，主会话按角色职责自行兼任。
