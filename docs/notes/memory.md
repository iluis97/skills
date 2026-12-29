# 记忆系统（mem）

跨宿主共用的轻量记忆系统：零依赖单文件命令 `scripts/mem.py`（软链 `~/.local/bin/mem`）+ 两层 Markdown 目录 + 全局指令 5 行。

## 存储

数据位于 `$AGENT_DATA_HOME/data/memory/`（默认 `~/agent-data`）：

- `shared/`：跨项目可复用的 `user` 偏好、`feedback` 纠正。
- `projects/<项目路径编码>/`：当前项目专属的 `project` 决策与 `reference` 外部资料；编码是把绝对路径中的 `/` 替换为 `-`（如 `/Users/luis/code/my-app` → `-Users-luis-code-my-app`）。

每个目录维护一个 `MEMORY.md` 索引（≤200 行、≤25 KiB）和 `<slug>.md` 主体文件：

```text
---
name: eval-out-of-repo
description: 评测报告只在对话交付，夹具放 /tmp
metadata:
  type: feedback
---

正文一句事实或背景。

**Why:** 原因。
**How to apply:** 适用条件与做法。
```

- `type` 取 `user` / `feedback` / `project` / `reference`。
- `feedback`、`project` 必须包含非空的 `**Why:**` 与 `**How to apply:**` 行，且 `Why` 在前。
- 索引行格式：`- [标题](slug.md) — 一句钩子`。
- 相对日期在写入前换算为绝对日期；只存无法从代码或 Git 推导、对未来有用的信息，不存一次性细节、未验证猜测或凭据。

## 命令

```bash
mem recall [--cwd PATH]     # 打印 shared + 当前项目索引；首行带 [mem-recall]，空目录静默
mem read <slug> [--scope shared|project] [--cwd PATH]
mem save --scope shared|project --type user|feedback|project|reference \
  --name <slug> --title "标题" --desc "一句摘要" [--body 正文]  # 省略 --body 时读 stdin
mem rm <slug> [--scope shared|project] [--cwd PATH]           # 同时清理索引指针
mem check [DIR] [--all]     # 校验格式与索引一致性；ERROR 非零退出
```

`mem save` 原子完成写文件、更新 `MEMORY.md` 指针行和格式校验；校验失败时回滚并报错，不留下半成品。所有宿主统一调用该命令维护记忆，不直接手改记忆目录。

## 宿主接入

各宿主只要读取全局 `AGENTS.md` / `CLAUDE.md` 并允许执行命令即可使用同一份记忆，不依赖特定 Hook（完整全局指令备份见 [global-agents.md](../../configs/global-agents.md)）：

```markdown
## 记忆（mem）

- 会话首次调用工具时，若上下文尚未注入 `mem recall` 输出的记忆索引块，顺带执行 `mem recall` 加载共享与当前项目记忆索引；相关条目用 `mem read <slug>` 按需读取，采纳路径或命令前先核实仍存在。
- 发现对未来会话有价值且无法从代码或 Git 历史推导的信息（`user` 偏好、`feedback` 纠正、`project` 决策、`reference` 外部资料），或用户要求记住时，用 `mem save` 保存（跨项目放 `shared`，单项目放 `project`；相对日期换算为绝对日期）。
- 统一通过 `mem save` / `mem rm` 维护记忆，不手改记忆目录，也不往宿主私有 memory 目录双写。
```

支持 `SessionStart` Hook 的宿主可按需配置启动时自动执行 `mem recall`；未配置的宿主按上面的通用规则在首回合顺带执行。

仓库维护时运行 `python3 scripts/mem.py check --all` 或 `bash scripts/check.sh`（含单元测试）。
