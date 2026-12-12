# Personal Skills

个人技能库，当前维护中文包（`zh-CN`）。每个技能包可独立安装；同一技能的不同语言包使用相同名称。

## 技能

| 分类 | 技能 | 用途 | 调用 |
| --- | --- | --- | --- |
| coding | `acceptance` | 独立验收目标、方案或代码 | 手动 |
| coding | `code-like-me` | 功能实现、缺陷修复、重构、性能优化 | 自动 |
| coding | `design` | 制定或修订技术方案 | 手动 |
| workflow | `agent-factory` | 需求变成 issue 合同、隔离执行、独立验收与合并 | 手动 |
| workflow | `agent-session` | 把外部 CLI 代理任务放进可见或可进入的会话并确认送达 | 手动 |
| workflow | `agent-team` | 多角色组织设计、实现与检查 | 手动 |
| workflow | `gets-me` | 对齐目标、问题、范围 | 手动 |
| workflow | `model-routing` | 解析多角色模型与思考强度 | 手动 |
| workflow | `pick-skill` | 选择技能与调用方式 | 手动 |
| git | `git-commit` | 按变更单元分组提交 | 手动 |
| git | `git-rewrite` | 整理提交历史 | 手动 |
| operations | `ops-java` | 排查 Java 服务问题 | 手动 |
| operations | `ops-log` | 从日志定位问题 | 手动 |
| operations | `ops-ssh` | 连接服务器并执行远程操作 | 手动 |
| tools | `axure-read` | 读取原型并整理需求 | 手动 |
| tools | `mqtt` | 管理 MQTT 配置，发布、订阅并在 Broker 间转发 | 手动 |
| productivity | `automation-plan` | 设计日常流程自动化 | 手动 |
| productivity | `plain-summary` | 大白话总结 | 手动 |
| productivity | `prompt-deepen` | 把任务做深而不是做大 | 手动 |
| productivity | `prompt-refine` | 把模糊提示词改成可执行说明 | 手动 |
| productivity | `prompt-reframe` | 用专家术语重新描述问题 | 手动 |
| productivity | `work-summary` | 整理每日工作记录 | 手动 |

`ops-java` 和 `ops-log` 另有人读命令速查：[ops-java](docs/operations/ops-java/commands-cheatsheet.md)、[ops-log](docs/operations/ops-log/commands-cheatsheet.md)。

## 架构

上方[技能表](#技能)是唯一的技能描述入口。技能契约写在各技能的 `SKILL.md`，新增或修改技能时按[技能契约](docs/contract.md)检查；调用模型、单一事实来源、术语与治理见[维护与治理](docs/maintenance.md)。

## 安装

1. 在 `skills/zh-CN/<分类>/` 选择完整技能文件夹。
2. 复制到宿主技能目录，保持文件夹名称不变。
3. 在新会话按名称显式调用；是否允许自动触发以该技能的 `agents/openai.yaml` 为准。

每个宿主默认只安装同一技能的一种语言；切换语言时更新同一安装位置，避免并存同名技能。

使用 `agent-team` 完成代码交付时，同时安装 `design`、`code-like-me` 和 `acceptance` 的完整包。团队负责为角色显式调用这些技能；三个专业技能也可独立使用。局部任务仅需本次实际使用的技能。

## 维护

运行 `python3 scripts/validate_skills.py .` 与 `python3 -m unittest discover -s tests`。结构、命名、调用策略、全仓链接与锚点、索引表、双语配对由验证器检查；人工判断描述是否准确、主流程是否可执行。
