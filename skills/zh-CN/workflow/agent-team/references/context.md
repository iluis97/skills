# 任务上下文

每个任务使用唯一共享目录，向各 worktree 提供同一绝对路径。spec.md 保存用户原文、硬约束、验收与授权来源，design.md 保存适用规格与方案。current 指向 snapshots/ 中的当前冻结记录，只有基线脚本可写。消息只传引用和变化。

## 信息归属

- Orchestrator 独写 context.md，引用当前冻结标识，记录所有者、已用/可用修复批次、候选 revision、核销证据、移交与待决事项。接续继承计数。正文不重复规格或方案，版本和摘要以 current 对应记录为准。
- 名册 `members.tsv` 列为 name、role、task、state、note、token_hash，经 `python3 scripts/roster.py` 维护：Orchestrator 负责建行与 released（释放、换人），成员持派发下发的行令牌只改自己一行的 working、waiting，waiting 的 note 必写原因，released 的 note 写移交去向。脚本以文件锁串行化并发、按令牌哈希拒绝跨行修改；无法运行脚本的成员按原渠道回报，由 Orchestrator 代写。多名任务建目录时创建，更新允许滞后。
- 成员各自维护获准的成果，如 `test-report.md`、`review.md` 或 `verdict.json`。多人并行按模块或实例分开文件。已有方案、代码差异或报告直接引用。只读成员返回内容，由 Orchestrator 原样保存必要记录。
- 决策历史沿用 `.audit/<task-id>.tsv`。运行记录默认不随业务代码提交，正式交付文档按委托路径处理。

## 接续

交接时提供原始目标、当前有效决定、已完成成果与版本、进行中的工作及写入所有权、阻塞和下一步。更换执行者前停止原实例对移交范围的写入。新成员只读取职责相关材料。旧结论需对应当前成果版本，未完成项和证据缺口随任务移交。
