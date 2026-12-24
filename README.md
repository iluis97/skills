# Personal Skills

个人技能库，维护中文包（`zh-CN`）。技能包按需安装。

## 技能

| 分类 | 技能 | 用途 | 调用 |
| --- | --- | --- | --- |
| coding | `code-like-me` | 按项目规范与习惯完成代码需求，默认最小充分改动 | 自动 |
| coding | `code-mentor` | 从需求推导设计，结合代码和图示探讨实现原理与工程取舍 | 手动 |
| workflow | `agent-factory` | 需求变成 issue 合同、隔离执行、独立验收与合并 | 手动 |
| workflow | `agent-session` | 把外部 CLI 代理任务放进可见或可进入的会话并确认送达 | 手动 |
| workflow | `agent-team` | 多角色组织设计、实现与检查，按配置解析模型与思考强度 | 手动 |
| workflow | `gets-me` | 对齐目标、问题、范围 | 手动 |
| workflow | `model-routing` | 解析多角色模型与思考强度 | 手动 |
| workflow | `only-plan` | 先给可评审和交接的设计方案 | 手动 |
| workflow | `pick-skill` | 选择技能、组合顺序与调用方式 | 手动 |
| workflow | `handoff` | 把工作移交给下一位执行者、新会话或接手者时提供一页交接 | 手动 |
| git | `git-workflow` | 提交分组、分支与 worktree、历史整理与版本发布 | 手动 |
| operations | `ops-diagnose` | 根据运行时证据定位服务异常 | 手动 |
| operations | `ops-ssh` | 连接服务器并执行远程操作 | 手动 |
| operations | `release-readiness` | 检查上线、灰度、监控和回滚条件 | 手动 |
| tools | `axure-read` | 读取原型并整理需求 | 手动 |
| tools | `mqtt` | 管理 MQTT 配置，发布、订阅并在 Broker 间转发 | 手动 |
| productivity | `artifact-publish` | 把内容做成自包含可交互单页 HTML 并在局域网发布访问 | 手动 |
| productivity | `work-log` | 整理每日工作记录 | 手动 |

`ops-diagnose` 另有人读命令速查：[Linux 生产排查](docs/operations/ops-diagnose/linux-commands-cheatsheet.md)、[Java](docs/operations/ops-diagnose/java-commands-cheatsheet.md)、[日志](docs/operations/ops-diagnose/logs-commands-cheatsheet.md)。

原 `acceptance`、`design`、`plain-summary`、`automation-plan`、`prompt-refine` 已移除，相关能力直接由当前模型完成；原 `code-refactor` 已并入 `code-like-me`，统一沿用通用编码规范；原 `code-bugfix`、`code-perf` 已下沉为其专项细则。原 `ops-java`、`ops-log` 已合并为 `ops-diagnose`；`work-summary` 已改名为 `work-log`（旧数据目录 `data/work-summary/` 需迁移到 `data/work-log/`）。英文包已移除，当前只维护 `zh-CN`。

## 架构

上方[技能表](#技能)是唯一的技能描述入口。技能契约写在各技能的 `SKILL.md`，新增或修改技能时按[技能契约](docs/contract.md)检查；调用模型、单一事实来源、术语与治理见[维护与治理](docs/maintenance.md)。

## 安装

1. 在 `skills/zh-CN/<分类>/` 选择完整技能文件夹。
2. 复制到宿主技能目录，保持文件夹名称不变。
3. 仅 `code-like-me` 按 `description` 的触发条件自动进入；其余技能在新会话按名称显式调用或确认后执行。

`agent-team` 自包含设计、实现与检查角色，并在派发前调用 `model-routing` 解析角色模型与思考强度，默认继承宿主，安装时需一并安装 `model-routing`；其他技能按任务需要独立安装。

## 维护

运行 `bash scripts/check.sh`（验证器与单元测试）。结构、命名、调用策略、全仓链接与锚点、索引表由验证器检查；人工判断描述是否准确、主流程是否可执行。
