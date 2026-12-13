# Personal Skills

个人技能库，维护中文包（`zh-CN`）和英文包（`en`）。每个技能包可独立安装；同一技能的不同语言包使用相同名称。

## 技能

| 分类 | 技能 | 用途 | 调用 |
| --- | --- | --- | --- |
| coding | `acceptance` | 独立验收目标、方案或代码 | 自动 |
| coding | `code-audit` | 按五个维度审查代码质量，输出问题等级和修复方向 | 自动 |
| coding | `code-bugfix` | 复现并修复缺陷，补失败测试和回归 | 自动 |
| coding | `code-like-me` | 新功能、行为变更或接受方案后写代码 | 自动 |
| coding | `code-perf` | 有指标和基线的性能优化 | 自动 |
| coding | `code-refactor` | 行为不变的结构调整 | 自动 |
| coding | `design` | 制定或修订技术方案 | 自动 |
| coding | `requirement-brief` | 把模糊需求整理成目标、范围、验收标准和边界 | 自动 |
| coding | `task-breakdown` | 把需求拆成有依赖、可验证的任务 | 自动 |
| workflow | `agent-factory` | 需求变成 issue 合同、隔离执行、独立验收与合并 | 手动 |
| workflow | `agent-session` | 把外部 CLI 代理任务放进可见或可进入的会话并确认送达 | 手动 |
| workflow | `agent-team` | 多角色组织设计、实现与检查 | 手动 |
| workflow | `gets-me` | 对齐目标、问题、范围 | 自动 |
| workflow | `model-routing` | 解析多角色模型与思考强度 | 手动 |
| workflow | `pick-skill` | 选择技能、组合顺序与调用方式 | 自动 |
| git | `git-workflow` | 提交分组、分支与 worktree、历史整理与版本发布 | 手动 |
| operations | `ops-diagnose` | 按日志、宿主资源、容器限额、JVM 和代码逐层排查运行中服务的问题 | 自动 |
| operations | `ops-ssh` | 连接服务器并执行远程操作 | 手动 |
| operations | `release-readiness` | 检查上线、灰度、监控和回滚条件 | 自动 |
| tools | `axure-read` | 读取原型并整理需求 | 自动 |
| tools | `mqtt` | 管理 MQTT 配置，发布、订阅并在 Broker 间转发 | 手动 |
| productivity | `automation-plan` | 设计日常流程自动化 | 自动 |
| productivity | `plain-summary` | 大白话总结 | 自动 |
| productivity | `prompt-refine` | 诊断提示词问题并改写成可执行说明 | 自动 |
| productivity | `work-log` | 整理每日工作记录 | 自动 |

`ops-diagnose` 另有人读命令速查：[Java](docs/operations/ops-diagnose/java-commands-cheatsheet.md)、[日志](docs/operations/ops-diagnose/logs-commands-cheatsheet.md)。

原 `prompt-deepen`、`prompt-reframe` 已合并为 `prompt-refine`；原 `ops-java`、`ops-log` 已合并为 `ops-diagnose`；`work-summary` 已改名为 `work-log`（旧数据目录 `data/work-summary/` 需迁移到 `data/work-log/`）。

## 架构

上方[技能表](#技能)是唯一的技能描述入口。技能契约写在各技能的 `SKILL.md`，新增或修改技能时按[技能契约](docs/contract.md)检查；调用模型、单一事实来源、术语与治理见[维护与治理](docs/maintenance.md)。

## 安装

1. 在 `skills/<语言>/<分类>/` 选择完整技能文件夹。
2. 复制到宿主技能目录，保持文件夹名称不变。
3. 自动技能按 `description` 的触发条件进入；手动技能在新会话按名称显式调用。

每个宿主默认只安装同一技能的一种语言；切换语言时更新同一安装位置，避免并存同名技能。

使用 `agent-team` 完成代码交付时，同时安装 `requirement-brief`、`design`、`task-breakdown`、四个 `code-*` 技能和 `acceptance` 的完整包。团队负责为角色显式调用这些技能；专业技能也可独立使用。局部任务仅需本次实际使用的技能。

## 维护

运行 `python3 scripts/validate_skills.py .` 与 `python3 -m unittest discover -s tests`。结构、命名、调用策略、全仓链接与锚点、索引表、双语配对由验证器检查；人工判断描述是否准确、主流程是否可执行。
