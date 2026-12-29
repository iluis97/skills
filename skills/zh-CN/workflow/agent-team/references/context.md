# 任务上下文

每个任务使用唯一共享目录，向各 worktree 提供同一绝对路径。spec.md 保存用户原文、硬约束、验收与授权来源，design.md 保存适用规格与方案。current 指向 snapshots/ 中的当前冻结记录，只有基线脚本可写。消息只传引用和变化。

## 信息归属

- Orchestrator 独写 context.md，引用当前冻结标识，记录所有者、已用/可用修复批次、候选 revision、核销证据、移交与待决事项。接续继承计数。正文不重复规格或方案，版本和摘要以 current 对应记录为准。
- Orchestrator 在每个代理会话创建后，将可打开或恢复该会话的宿主标识写入 context.md 的 `sessionid` 列，并记录代理宿主/运行框架 `agent_harness`，供恢复和追溯。每个会话一行，另记录成员名、角色、任务、状态、最近进度/下一步及成果引用/交接去向；主动报告到达、状态变化、等待、完成、释放、关闭或换人时更新。复用同一会话处理新任务/版本时更新原行中的任务和状态，不沿用上一任务的 `released` 状态；新建会话新增行，已结束记录保留。宿主不提供稳定 ID 时，`sessionid` 写明 unavailable，另记宿主名称、可用定位引用和 ID 缺失原因；不得把访问令牌等凭据写入索引。
- 名册 `members.tsv` 列为 name、role、task、state、note、token_hash，经 `python3 scripts/roster.py` 维护：Orchestrator 负责建行与 released（释放、换人），成员持派发下发的行令牌只改自己一行的 working、waiting，waiting 的 note 必写原因，released 的 note 写移交去向。脚本以文件锁串行化并发、按令牌哈希拒绝跨行修改；无法运行脚本的成员按原渠道回报，由 Orchestrator 代写。多名任务建目录时创建；状态事件应同步更新，无法同步时立即向 Orchestrator 报告原因，不得把旧名册状态当作当前状态。
- 成员各自维护获准的成果，如 `test-report.md`、`review.md` 或 `verdict.json`。多人并行按模块或实例分开文件。已有方案、代码差异或报告直接引用。只读成员返回内容，由 Orchestrator 原样保存必要记录。
- 决策历史沿用 `.audit/<task-id>.tsv`。运行记录默认不随业务代码提交，正式交付文档按委托路径处理。

## 接续

交接时提供原始目标、当前有效决定、已完成成果与版本、进行中的工作及写入所有权、阻塞和下一步，并引用交出与接手会话的 `sessionid`。更换执行者前停止原实例对移交范围的写入；先检查并保留交接时的最新产物。新成员只读取职责相关材料，默认接续或核对现有产物。旧结论需对应当前成果版本，未完成项和证据缺口随任务移交。

context.md 会话索引格式：

| sessionid | agent_harness | 成员 | 角色 | task | 状态与原因 / 最近进度与下一步 | 成果引用 / 接手会话 sessionid |
| --- | --- | --- | --- | --- | --- |
