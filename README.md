# Personal Skills

个人技能库，当前维护中文包（`zh-CN`）。每个技能包可独立安装；同一技能的不同语言包使用相同名称。

## 技能

| 分类 | 技能 | 使用说明 |
| --- | --- | --- |
| coding | `design-plan` | [说明](docs/coding/design-plan/README.md) |
| coding | `code-like-me` | [说明](docs/coding/code-like-me/README.md) |
| coding | `acceptance` | [说明](docs/coding/acceptance/README.md) |
| workflow | `agent-team` | [说明](docs/workflow/agent-team/README.md) |
| workflow | `agent-model-routing` | [说明](docs/workflow/agent-model-routing/README.md) |
| workflow | `gets-me` | [说明](docs/workflow/gets-me/README.md) |
| workflow | `ask-me` | [说明](docs/workflow/ask-me/README.md) |
| git | `commit-rewrite` | [说明](docs/git/commit-rewrite/README.md) |
| git | `commit-group` | [说明](docs/git/commit-group/README.md) |
| operations | `java-troubleshooting` | [说明](docs/operations/java-troubleshooting/README.md) |
| operations | `log-troubleshooting` | [说明](docs/operations/log-troubleshooting/README.md) |
| operations | `ssh-ops` | [说明](docs/operations/ssh-ops/README.md) |
| tools | `mqtt-publisher` | [说明](docs/tools/mqtt-publisher/README.md) |
| productivity | `axure-reader` | [说明](docs/productivity/axure-reader/README.md) |
| productivity | `plain-summary` | [说明](docs/productivity/plain-summary/README.md) |
| productivity | `routine-automation` | [说明](docs/productivity/routine-automation/README.md) |
| productivity | `prompt-refine` | [说明](docs/productivity/prompt-refine/README.md) |
| productivity | `reframe` | [说明](docs/productivity/reframe/README.md) |
| productivity | `sharpen` | [说明](docs/productivity/sharpen/README.md) |
| productivity | `work-summary` | [说明](docs/productivity/work-summary/README.md) |

归档技能在 `skills/zh-CN/_archive/`，不参与安装与索引。

## 架构

能力地图、技能契约、调用模型、单一事实来源和术语表见[技能架构](docs/skill-architecture.md)。新增或调整技能前先阅读该文，避免重复职责和触发冲突。

## 安装

1. 在 `skills/zh-CN/<分类>/` 选择完整技能文件夹。
2. 复制到宿主技能目录，保持文件夹名称不变。
3. 在新会话按名称显式调用；是否允许自动触发以该技能的 `agents/openai.yaml` 为准。

每个宿主默认只安装同一技能的一种语言；切换语言时更新同一安装位置，避免并存同名技能。

使用 `agent-team` 完成代码交付时，同时安装 `design-plan`、`code-like-me` 和 `acceptance` 的完整包。团队负责为角色显式调用这些技能；三个专业技能也可独立使用。局部任务仅需本次实际使用的技能。

## 维护

运行 `python3 scripts/validate_skills.py .` 与 `python3 -m unittest discover -s tests`。结构、命名、调用策略、链接、索引和双语配对由验证器检查；人工判断描述是否准确、主流程是否可执行。
