# 决策日志

由[入口](../SKILL.md)在中大型、多执行者或跨会话任务中读取；小任务可内联，不要求单独建日志。

## 用法

在技能包目录运行时，`TARGET_REPO` 取目标项目或 worktree 的绝对路径，`TASK_ID` 取当前任务的文件名标识。日志保存在目标项目的 `.audit/` 下。

```sh
log="${TARGET_REPO:?}/.audit/${TASK_ID:?}.tsv"
python3 scripts/decision_log.py start --path "$log"
python3 scripts/decision_log.py append --path "$log" \
  --phase design --decision "选择增量迁移" --why "保留回滚" \
  --evidence "design.md:42" --result chosen
python3 scripts/decision_log.py check --path "$log"
```

## 记录

- 文件是追加式 TSV，列为 `ts / phase / decision / why / evidence / result`。
- `start` 为一次 run 写起始行；返回的 `run:` 标识用于区分并行或恢复的会话。`append` 记录决策、检查点和返工原因，不记录每个工具调用；`evidence` 写可复核指针（commit SHA、`file:line`、命令结果或 artifact 路径）。
- 历史不编辑，纠正错误用新的覆盖行；`check` 校验表头、列数、时间戳和空字段。
- Leader 负责写入；Reviewer 在存在日志时读取关键决策和证据，但日志不替代实际检查。决策日志不是验收 verdict，不证明任务完成；结论仍按 `PASS / ISSUES / BLOCKED`。交付时给出日志路径，没有日志则说明记录方式。