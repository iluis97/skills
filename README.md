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
| workflow | `gets-me` | 对齐目标、问题、范围、成功度量与关键取舍 | 手动 |
| workflow | `handoff` | 把工作移交给下一位执行者、新会话或接手者时提供一页交接 | 手动 |
| operations | `ops-ssh` | 连接服务器并执行远程操作 | 手动 |
| tools | `axure-read` | 读取原型并整理需求 | 手动 |
| tools | `mqtt` | 管理 MQTT 配置，发布、订阅并在 Broker 间转发 | 手动 |
| productivity | `artifact-publish` | 把内容做成自包含可交互单页 HTML 并在局域网发布访问 | 手动 |
| productivity | `work-log` | 整理每日工作记录 | 手动 |

本仓库另维护跨宿主记忆基建 `scripts/mem.py`（软链为 `mem` 命令），不在技能目录内。用法与存储约定见 [记忆系统](docs/notes/memory.md)，跨宿主全局常驻指令备份见 [全局指令](configs/global-agents.md)。

## 安装

1. 在 `skills/zh-CN/<分类>/` 选择完整技能文件夹。
2. 复制到宿主技能目录，保持文件夹名称不变。
3. 需要使用记忆系统时，在每台机器上创建 `mem` 命令软链（确保 `~/.local/bin` 在 `PATH` 中），以下命令在仓库根目录执行：

```bash
mkdir -p ~/.local/bin
ln -sf "$(pwd)/scripts/mem.py" ~/.local/bin/mem
```

## 维护

运行 `bash scripts/check.sh`（验证器与单元测试）。结构、命名、调用策略、全仓链接与锚点、索引表由验证器检查；人工判断描述是否准确、主流程是否可执行。
