# Personal Skills

个人技能库，维护中文包（`zh-CN`）。技能包按需安装。

## 技能

| 分类 | 技能 | 用途 | 调用 |
| --- | --- | --- | --- |
| coding | `code-like-me` | 按项目规范与习惯完成代码需求，默认最小充分改动 | 自动 |
| coding | `code-mentor` | 从需求推导设计，结合代码和图示探讨实现原理与工程取舍 | 手动 |
| workflow | `agent-factory` | 需求变成 issue 合同、隔离执行、独立验收与合并 | 手动 |
| workflow | `agent-session` | 把外部 CLI 代理任务放进可见或可进入的会话并确认送达 | 手动 |
| workflow | `agent-team` | Orchestrator 运行时组队，按子任务选择模型与思考强度，支持直接沟通和共享上下文。[设计文档](docs/workflow/agent-team/design.md) | 手动 |
| workflow | `gets-me` | 对齐目标、问题、范围 | 手动 |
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
| productivity | `memory` | 把跨会话项目背景与工作方式写入记忆目录，支持查找整理与校验 | 手动 |
| productivity | `work-log` | 整理每日工作记录 | 手动 |

## 安装

1. 在 `skills/zh-CN/<分类>/` 选择完整技能文件夹。
2. 复制到宿主技能目录，保持文件夹名称不变。

## 维护

运行 `bash scripts/check.sh`（验证器与单元测试）。结构、命名、调用策略、全仓链接与锚点、索引表由验证器检查；人工判断描述是否准确、主流程是否可执行。
