# 合并闸门

由[技能入口](../SKILL.md)在代码交付需要合并或落地时读取。只在用户明确授权合并时使用；读本文件不授权提交、推送、合并或部署。

## 输入

- 原始目标、验收标准和允许的检查范围。
- 独立 Reviewer 的 `PASS` verdict，已通过 `acceptance` 技能包内 `scripts/validate_verdict.py` 校验。
- verdict 对应的 revision（commit SHA 或未提交差异范围）。
- 当前 head、目标分支和合并方式。
- 决策日志路径（如有）。

## 顺序

1. **确认独立性**：Reviewer 没有参与被检查代码的编写或修改；自检、同一执行者换视角和会话自报都不算独立 verdict。
2. **校验 verdict**：检查 `verdict / object / scope / revision / evidence`；PASS 至少有一条可复核证据，代码 verdict 必须有 revision。校验失败或证据缺口按 `BLOCKED` 处理，不进入合并。
3. **核对补丁**：rebase、retarget 或冲突解决后，比较已验收 revision 与当前 head 的 patch-id。单个 commit 用 SHA，多 commit 用 `<base>..<head>` 范围：
   ```sh
   python3 scripts/patch_id.py compare --verified <verified-rev> --head <head-rev>
   ```
   也可直接使用 git：
   ```sh
   git show <verified-rev> | git patch-id --stable
   git show <head-rev> | git patch-id --stable
   ```
   patch-id 相同只说明补丁内容相同；基线移动、测试或配置变化、冲突解决仍需重跑受影响检查。patch-id 不同视为新补丁，重新验收，不沿用旧 PASS。
4. **逐个合并**：栈从最下面一个开始，一次只合并一个；只改必要的 base/retarget。force-push 只用 `--force-with-lease`，且只推自己的分支。
5. **合并后读回**：读取目标分支或 PR 的实际状态，确认合并提交包含已验收补丁。排队中、已请求自动合并或 CI 绿色都不等于完成。
6. **失败处理**：合并失败、目标分支变化或读回不一致时，回到第 3 步；不把“已排队”写成“已合并”。

## 外部 Reviewer

需要独立会话时，可显式调用 `agent-session` 启动一个未参与实现的代理：

- 交接原始目标、验收标准、revision、允许范围和 verdict 输出路径。
- 要求它只输出 `PASS / ISSUES / BLOCKED`，证据指向 SHA、`file:line`、命令结果或 artifact。
- 只接受通过 `validate_verdict.py` 的 verdict 文件或结构化结果；会话里的自报不算 verdict。
- 外部代理不能写文件时，由 Leader 原样转录到 verdict JSON 再校验；转录不改变内容，也不把转录者当作 Reviewer。

任务里至少写清：

```text
目标：<原始目标>
Revision：<sha 或未提交范围>
验收标准：<可测量标准>
允许范围：<可运行的检查和可读文件>
禁止：修改被检查对象
输出：<path>/verdict.json，字段按 validate_verdict.py
```

把这段作为 `agent-session` 的 `--task` 内容，并给它独立的可写输出目录。

## 记录

Leader 把 verdict、revision、patch-id 结果和合并读回写入决策日志，evidence 列写实际指针（SHA、PR、`file:line` 或 artifact 路径），不写“已检查”之类的结论。