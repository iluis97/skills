---
name: agent-factory
description: 把用户需求整理成 issue 合同，在独立 worktree 中交给 agent-team 执行，按验收清单独立验收并在 PASS 后合并；支持 GitHub、GitLab 和本地工单。
disable-model-invocation: true
---

# Agent 工厂

合同层和调度层：把需求变成可执行合同，发布成 issue，开隔离 worktree，交给 `agent-team`，守住验收和合并闸门。角色执行、验收方法和合并细节分别由 `agent-team`、`acceptance` 和合并闸门负责；本技能不另造一套。

## 适用与不适用

- 适用：用户给出一个需要端到端交付的需求，希望创建工单、隔离执行、独立验收并在通过后自动合并。
- 适用：已有 GitHub/GitLab issue，需要校验合同后领取执行。
- 适用：一个需求涉及多个仓库；每个仓库独立验收、独立合并。
- 不适用：纯问答、只做方案、只改一个文件且不需要工单或合并的局部任务；直接用对应技能。
- 不适用：用户未授权推送、合并或创建 issue；先取得授权。
- 不适用：需要人工逐行验收，或仓库策略要求人工合并；走 `agent-team`，停在 `merge_ready`。

## 两个入口

- `intake`：用户没有 issue。Lead 起草合同，用户确认一次，再发布 issue。
- `claim`：issue 已存在。校验合同字段后领取，不重新发明需求。
- 自己创建的 issue 用 `start`；已有 backlog issue 用 `claim`。`claim` 只用于已有 issue。
- Lead 按复杂度决定自己决策，或让 Designer/Builder/Reviewer 参与；讨论写决策日志，不强制每次都开会。

## 合同、issue 与 manifest

- `contract.md`：可执行合同，包含目标、范围、非目标、验收清单、构建/验证、依赖、合并策略。
- `issue`：合同冻结后的发布版本；`created_at` 是合同冻结时间，不是需求开始时间。
- `manifest.json`：唯一运行事实源，记录需求、合同 hash、issue、worktree、verdict、patch-id、CI、合并读回和时间线。
- 默认目录：run 在 `$AGENT_DATA_HOME/state/agent-factory/runs/`，worktree 在 `$AGENT_DATA_HOME/work/agent-factory/worktrees/`，运行日志在 `$AGENT_DATA_HOME/logs/agent-factory/`。`FACTORY_HOME` 只覆盖 run 根目录；`--work-home`、`--log-home` 分别覆盖 worktree 和日志目录。
- 合同变更走新版本；发布后合同冻结，改合同必须新建 run；未发布时可用 `confirm --force` 升版本。
- issue 被改导致 hash 不匹配时 `BLOCKED`，不静默接受。
- 讨论和关键取舍用 `agent-team` 的决策日志记录；本技能不另造日志格式。
- 详细模板、字段和拆分规则见[合同与运行记录](references/contract.md)。

## 执行

1. `plan` 创建 run、合同草案和 manifest；Lead 补全合同。
2. 向用户出示确认卡：目标、仓库/基线、验收清单、拆分、合并策略；确认即授权按该合同创建 issue、推送和合并。用户确认后 `confirm`。
3. `publish` 创建 issue；已有 issue 用 `claim` 导入。
4. `start` 为每个 issue 建独立 worktree 和分支，交给 `agent-team`。
5. Builder 实现；Reviewer 只按 issue 的验收清单和构建命令独立验收，返回 `PASS / ISSUES / BLOCKED`。
6. `PASS` 后核对 revision、patch-id、CI 和可合并性，按合并闸门合并并读回；`ISSUES` 回到 Builder，最多两轮；`BLOCKED` 交用户或 Lead。
7. 合并后关闭 issue，写 verdict、合并 SHA 和读回证据。

命令和参数以 `python3 scripts/factory.py --help` 为准；脚本负责 run 目录、合同 hash、issue 发布、worktree 和状态卡。

## 验收与合并

- Reviewer 不得新增验收项；清单遗漏记 `BLOCKED(contract_gap)`，由 Lead 决定是否改合同；改合同涉及范围变化才再找用户确认。
- 自动合并条件：PASS + 每个验收项有证据 + 构建/CI 通过 + patch-id 与已验收 revision 一致 + 可合并 + 合并读回成功。
- 分支保护不允许自动合并、或需要人工 review 时，停在 `merge_ready`，不绕过。
- 一次只合并一个；base 移动导致 patch-id 变化时重新验收。
- 合并细节按 `agent-team` 的合并闸门执行；本技能不重复规则。

## 多仓库与拆分

- 默认一个 issue、一个 run。
- 只有独立验收、独立合并、失败不影响其他部分时才拆。
- 每个仓库一个 run/issue；用 `--parent-run` 关联同一需求。
- 跨仓库必须原子合并时，建协调 issue + 多个 PR，按依赖顺序合，不拆成假独立 issue。

## 边界

- 用户只在合同确认时出现一次；之后验收和合并不需要用户。安全边界除外：删除数据、密钥/权限、生产发布、越界修改、force-push 等仍需用户明确授权。
- 不为了并行而拆，不自动创建 issue 草案，不做 scheduler、dashboard 或队列。
- 不修改 `agent-team`、`acceptance` 的规则；本技能只调用。
- 不把 issue 当讨论记录；讨论写决策日志。
- 不无证据 PASS，不把“已排队/CI 绿”写成“已合并”。

## 交付

```text
结论：已合并 / 待合并 / 阻塞 / 未开始
Run：...
模式：intake / claim
合同：v... / hash... / 已确认 / 未确认
Issue：provider #id url（每个仓库一行）
Worktree：路径 / 分支（每个仓库一行）
验收：PASS / ISSUES / BLOCKED + 证据
合并：已读回 <sha> / merge_ready / 阻塞
下一步：...
```