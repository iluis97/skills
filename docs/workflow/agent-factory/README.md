# agent-factory

把需求变成 issue 合同，在独立 worktree 中交给 `agent-team` 执行，按合同独立验收，PASS 后合并。执行规则见[技能入口](../../../skills/zh-CN/workflow/agent-factory/SKILL.md)。

## 什么时候用

适合“给一个需求，希望从工单到合并跑完”的任务：需要创建 issue、隔离工作区、独立验收和自动合并。只做方案、只改局部文件或需要人工逐行验收时，直接用 `agent-team` 或其他对应技能。

## 依赖

需要安装 `agent-team` 及其角色使用的 `design`、`code-like-me`、`acceptance` 完整包。`agent-factory` 只负责合同、issue、worktree 和状态，不重复实现角色、验收或合并规则。

## 两个入口

- `intake`：还没有 issue。Lead 先写合同，用户确认一次，再创建 issue。
- `claim`：issue 已经存在。校验目标、验收清单和构建命令后领取。

自己创建的 issue 用 `start`；已有 backlog issue 用 `claim`。

## 快速开始

以下命令在技能包目录内运行；安装后按实际技能路径调用。

```bash
# 1. 创建合同草案和 run
python3 scripts/factory.py plan \
  --requirement "为订单查询增加 CSV 导出，保留当前权限范围" \
  --repo /path/to/repo

# 2. 补全合同后向用户确认，再冻结
python3 scripts/factory.py confirm --run factory-20261212-101500-a1b2

# 3. 创建 issue；没有远程仓库时用 local
python3 scripts/factory.py publish \
  --run factory-20261212-101500-a1b2 --provider github

# 4. 创建独立 worktree 和分支
python3 scripts/factory.py start --run factory-20261212-101500-a1b2

# 5. 查看状态
python3 scripts/factory.py status --run factory-20261212-101500-a1b2
```

已有 issue 时跳过 `plan/confirm/publish`，用 `claim` 导入：

```bash
python3 scripts/factory.py claim \
  --repo /path/to/repo \
  --issue https://github.com/owner/repo/issues/123
```

离线或 GitLab CLI 输出不方便时，可以把 issue 正文保存成 Markdown 再导入：

```bash
python3 scripts/factory.py claim \
  --repo /path/to/repo --issue-file /tmp/issue.md
```

## 合同里写什么

合同至少包含：目标、范围、非目标、验收清单、构建与验证、依赖、合并策略。验收项用 `A1`、`A2` 编号，Reviewer 只对照这些编号和构建命令，不自行增加检查项。

合同 hash 是 `contract.md` 文件的实际 SHA-256；发布时会把摘要写进 issue 的 Factory 元数据。发布后合同冻结，改合同要新建 run。

模板、manifest 字段、状态机和拆分规则见[合同与运行记录](../../../skills/zh-CN/workflow/agent-factory/references/contract.md)。

## 多仓库

V1 一个 run 对应一个仓库/issue。多仓库需求拆成多个 run，用 `--parent-run` 关联；每个仓库独立验收、独立合并。跨仓库必须原子合并时，建一个协调 issue 和多个 PR，按依赖顺序合。

## 验收与合并

Reviewer 返回 `PASS / ISSUES / BLOCKED`。PASS 后还要核对 revision、patch-id、CI、可合并性和合并读回；分支保护不允许自动合并时停在 `merge_ready`，不绕过保护。合并细节沿用 `agent-team` 的合并闸门。合并后用 `gh issue close` 或 `glab issue close` 关闭 issue，再运行 `mark --status closed`。

可以用脚本记录 verdict 和合并读回：

```bash
python3 scripts/factory.py mark --run <run> \
  --verdict PASS --revision <sha> --evidence "pytest: 12 passed"

python3 scripts/factory.py mark --run <run> --status merge_ready

python3 scripts/factory.py mark --run <run> \
  --merge-sha <sha> --readback "git log origin/main 包含 <sha>"
```

## 常见问题

- **issue 为什么在确认后才创建？** 因为 issue 是合同快照，不是讨论记录。需求开始时间在 manifest，合同冻结时间才是 issue 的 `created_at`。
- **用户还要参与验收吗？** 不需要。合同确认一次后，验收和合并按合同执行；只有 `BLOCKED` 或删除数据、密钥、生产发布等安全边界才回到用户。
- **Reviewer 发现清单漏了怎么办？** 记 `BLOCKED(contract_gap)`，由 Lead 决定是否改合同；Reviewer 不临时加检查项。改合同涉及范围变化时再找用户确认。
- **分支保护要求人工 review 怎么办？** 停在 `merge_ready` 并报告，不绕过分支保护。
- **一个需求涉及多个仓库怎么办？** 每个仓库一个 run/issue，用 `--parent-run` 关联；不要为了并行把原子变更拆成假独立 issue。
- **合并后 worktree 怎么清理？** 用 `git -C <repo> worktree remove <path>`；V1 不自动删除，保留现场便于复核。
- **运行数据放在哪里？** run 在 `$AGENT_DATA_HOME/state/agent-factory/`，worktree 在 `$AGENT_DATA_HOME/work/agent-factory/`，日志在 `$AGENT_DATA_HOME/logs/agent-factory/`。
- **脚本会替我调用 agent-team 吗？** 不会。脚本负责合同、issue、worktree 和状态；实际角色执行由宿主调用 `agent-team`。

## 验证

```bash
python3 scripts/factory.py --help
python3 scripts/factory.py status --run <run>
python3 scripts/factory.py check --run <run>
```

结构校验和单测不能证明真实仓库的 issue、CI、合并权限都可用；首次使用先用 `--dry-run` 或 local provider 走一遍。