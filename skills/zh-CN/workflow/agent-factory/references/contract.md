# 合同与运行记录

由[技能入口](../SKILL.md)在起草、确认、发布、领取或恢复 run 时读取。

## 合同模板

```markdown
# <标题>

## 目标
<用户要的最终结果>

## 范围
- 仓库：<仓库名>
- 基线：<分支或 SHA>
- 涉及模块：<模块/目录>

## 非目标
- <本次明确不做的事>

## 验收清单
- [ ] A1 <可观察的完成条件>
- [ ] A2 <构建、测试或回归条件>

## 构建与验证
- 构建：`<命令>`
- 验证：`<命令或检查>`

## 依赖
- <issue、服务、环境；没有写“无”>

## 合并策略
- PASS + 构建/CI 通过后自动合并
- 合并方式：squash / merge commit / fast-forward
- 关闭条件：验收清单全部通过 + 合并读回成功

## Factory
- Run ID: <run id>
- Contract-Version: 1
```

验收项必须用 `A1`、`A2` 编号，Reviewer 只对照这些编号和构建命令。详细测试矩阵、边界用例、环境说明放 manifest 或运行记录，不塞进 issue。

## issue 内容

只放合同，不放讨论记录、角色扮演、推理过程或未经验证的假设。

- 标题：取合同一级标题；没有时取目标第一行。
- 正文：合同 + `## Factory` 元数据。
- 标签：默认 `factory`。
- 一个 issue 只对应一个仓库；跨仓库拆成多个 issue/run。
- `created_at` 表示合同冻结，不表示需求开始；需求开始时间在 manifest。

## manifest 字段

```json
{
  "version": 1,
  "run_id": "factory-20261212-101500-a1b2",
  "parent_run": null,
  "mode": "intake",
  "status": "draft",
  "requirement": "...",
  "created_at": "...",
  "updated_at": "...",
  "contract": {
    "path": ".../contract.md",
    "version": 1,
    "sha256": "...",
    "confirmed_at": "..."
  },
  "repo": {
    "path": "/abs/repo",
    "name": "repo",
    "base": "main",
    "branch": null,
    "worktree": null
  },
  "issue": null,
  "timeline": {
    "requirement_started_at": "...",
    "plan_confirmed_at": null,
    "issue_created_at": null,
    "started_at": null,
    "verified_at": null,
    "merged_at": null
  },
  "acceptance": [{"id": "A1", "text": "..."}],
  "verdicts": [],
  "merge": {"status": "pending", "sha": null, "readback": null},
  "notes": []
}
```

`contract.sha256` 是 `contract.md` 文件字节的真实 SHA-256；`publish` 时把摘要写进 issue 的 `## Factory` 段。issue 被编辑后 hash 不匹配，按 `BLOCKED` 处理。

## 确认与版本

- `draft` 首次 `confirm` 为 v1。
- 未发布时对 `confirmed` 再执行 `confirm --force` 会升一个版本，并重算 hash。
- 发布后合同冻结；修改合同必须新建 run，不在原 issue 上改。
- issue 已存在时，`confirm` 拒绝，避免合同和已发布快照漂移。

## 状态

```text
draft → confirmed → published → running → verified → merge_ready → merged → closed
                         ↘ blocked ↗
```

- `draft`：合同草案，等待补全。
- `confirmed`：用户确认，合同冻结。
- `published`：issue 已创建，或已有 issue 已导入。
- `running`：worktree 已建，Builder 执行中。
- `verified`：Reviewer 给 PASS，尚未完成 CI/patch-id/合并检查。
- `merge_ready`：所有合并前闸门通过，等待合并。
- `merged`：合并并读回成功。
- `blocked`：证据不足、合同缺陷、环境或权限阻塞。
- `closed`：issue 已关闭，run 结束。

## 拆分规则

只有满足以下条件才拆：

- 每个部分有独立验收清单。
- 每个部分可以独立合并，失败不破坏其他部分。
- 依赖关系清楚，能按顺序合并。

不为并行、文件分层或角色分工而拆。跨仓库但必须原子合并时，建一个协调 issue 和多个 PR，按依赖顺序合，不把同一变更拆成两个看似独立、实际必须同时上的 issue。

## 时间线

`issue.created_at` 只是合同冻结时间。需求开始、计划确认、领取、开工、验收、合并分别写 manifest 的 `timeline`；已有 issue 的原始创建时间来自 issue 提供方，领取时间写 `claimed_at`。