---
name: agent-factory
description: 把用户需求整理成 issue 合同，在独立 worktree 中交给 agent-team 执行，按验收清单独立验收并在 PASS 后合并；支持 GitHub、GitLab 和本地工单。
disable-model-invocation: true
---

## 适用

- 用户需要端到端交付一个需求，包括创建工单、隔离执行、独立验收并在通过后自动合并；或已有 GitHub/GitLab issue 需校验合同后领取执行；或一个需求涉及多个仓库，每个仓库独立验收、独立合并。

## 约束

- 需要人工逐行验收或仓库要求人工合并时，交由 `agent-team` 协作并停在 `merge_ready`。

### 入口与角色

- `intake`：用户没有 issue，Orchestrator 起草合同，用户确认一次后发布。`claim`：issue 已存在，校验合同字段后领取，不重新发明需求。自己创建的 issue 用 `start`，已有 backlog issue 用 `claim`。
- Orchestrator 按复杂度决定自己决策或让 Designer/Builder/Reviewer 参与；讨论写决策日志，不强制每次开会。

### 合同与运行记录

- 合同包含目标、范围、非目标、验收清单、构建/验证、依赖与合并策略；`manifest.json` 是唯一运行事实源；模板、字段与时间含义见[合同与运行记录](references/contract.md)。
- 默认路径：run 在 `$AGENT_DATA_HOME/state/agent-factory/runs/`，worktree 在 `$AGENT_DATA_HOME/work/agent-factory/worktrees/`，日志在 `$AGENT_DATA_HOME/logs/agent-factory/`；`FACTORY_HOME` 只覆盖 run 根目录，`--work-home`、`--log-home` 分别覆盖 worktree 和日志目录。
- 发布后合同冻结，改合同必须新建 run；确认、升版本与 hash 校验规则见[合同与运行记录](references/contract.md)。讨论和关键取舍使用 `agent-team` 的决策日志，不另造格式。

### 执行与验收

- 流程：`plan` 创建 run、合同草案和 manifest → 向用户出示确认卡（目标、仓库/基线、验收清单、拆分、合并策略），确认即授权按该合同创建 issue、推送和合并 → `confirm` → `publish` 创建 issue 或用 `claim` 导入 → `start` 为每个 issue 建独立 worktree 和分支并交给 `agent-team`，显式提供已冻结的 manifest.json 路径，按合同原文建立 spec.md，由独立于 Builder 的 Designer 编写 design.md，完成双文件冻结后再实施。合并前核对原合同与当次 code PASS 的双文件绑定 → Builder 实现，Reviewer 按 issue 验收清单和构建命令检查，也可报告已证实的安全、正确性和回归问题，但不得自行新增需求或验收项，并返回 `PASS / ISSUES / BLOCKED` → `PASS` 后核对 revision、patch-id、CI 和可合并性，按合并闸门合并并读回；ISSUES 按 agent-team 的整版预算集中裁决，超限未通过交用户或 Orchestrator，不自动重派或合并，`BLOCKED` 交用户或 Orchestrator → 合并后关闭 issue，写 verdict、合并 SHA 和读回证据。
- 在技能包目录运行 `python3 scripts/factory.py --help` 查看命令和参数；脚本负责 run 目录、合同 hash、issue 发布、worktree 和状态卡。
- Reviewer 不得新增验收项；清单遗漏记 `BLOCKED(contract_gap)`，由 Orchestrator 决定是否改合同，范围变化才再找用户确认。
- 自动合并条件：PASS + 每个验收项有证据 + 构建/CI 通过 + patch-id 与已验收 revision 一致 + 可合并 + 合并读回成功。分支保护不允许自动合并或需要人工 review 时停在 `merge_ready`，不绕过；一次只合并一个，base 移动导致 patch-id 变化时重新验收；合并细节按 `agent-team` 合并闸门执行。

### 多仓库与授权边界

- 默认一个执行 issue 对应一个仓库和一个 run。跨仓库仅在各部分可独立验收、独立合并且失败互不影响时拆分，用 `--parent-run` 关联。需要协调时用协调 issue 关联各仓库 PR，明确依赖、兼容窗口和失败恢复方式。
- 多个 PR 顺序合并无法保证跨仓库原子性。要求原子合并却无跨仓库事务支持，或要求原子生效却无可验证的统一切换机制时，在首次合并前报告 `BLOCKED`，不自行改为分批交付。
- 用户只在合同确认时出现一次；删除数据、密钥/权限、生产发布、越界修改、force-push 等安全边界仍需用户明确授权。
- 不自动创建 issue 草案，不做 scheduler、dashboard 或队列；不修改 `agent-team` 规则；不把 issue 当讨论记录；不无证据 PASS，不把“已排队/CI 绿”写成“已合并”。

## 参考

- 起草、确认、发布、领取或恢复 run 时，读取 [合同与运行记录](references/contract.md)。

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
