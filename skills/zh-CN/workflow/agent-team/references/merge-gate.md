# 合并闸门

## 输入与顺序

Orchestrator 核对授权、独立性及验收结论。由指定 Builder 或 Integrator 核对实际补丁、执行获授权的合并并返回读回证据。由 Reviewer 复核受影响的变更。

输入：原始目标、验收标准和允许的检查范围；独立 Reviewer 的 `PASS` verdict（已经本包内 `scripts/validate_verdict.py` 校验）；verdict 对应的 revision（commit SHA 或未提交差异范围）；当前 head、目标分支和合并方式；决策日志路径（如有）。

1. **核对检查者与对象**：确认 Reviewer 未参与编写被审对象。
2. **校验 verdict**：用 check --file <报告> --task <共享目录> --object code --merge --revision <验收快照> 校验绑定，确认 code 结论覆盖全部必验项，拒绝跨版或仅局部 PASS；PASS 至少有一条可复核证据，代码 verdict 必须有 revision。校验失败或证据缺口按 `BLOCKED` 处理，不进入合并。
3. **核对补丁**：rebase、retarget 或冲突解决后比较已验收 revision 与当前 head 的 patch-id；单 commit 用 SHA，多 commit 用 `<base>..<head>`，在技能包目录运行时，`TARGET_REPO` 指向目标项目或 worktree 的绝对路径，`VERIFIED` 和 `HEAD_REV` 分别为验收与候选版本的 SHA 或范围。
   ```sh
   python3 scripts/patch_id.py compare --repo "${TARGET_REPO:?}" --verified "${VERIFIED:?}" --head "${HEAD_REV:?}"
   ```
   单提交也可在目标仓库内用 `git show <rev> | git patch-id --stable` 对比。patch-id 相同只说明按该算法得到的补丁标识相同，基线移动、测试或配置变化、冲突解决仍需重跑受影响检查；patch-id 不同视为新补丁，重新验收，不沿用旧 PASS。
4. **逐个合并**：栈从最下面一个开始，一次只合并一个，只改必要的 base/retarget；force-push 只用 `--force-with-lease` 且只推自己的分支。
5. **合并后读回**：读取目标分支或 PR 的实际状态，确认合并提交包含已验收补丁；排队中、已请求自动合并或 CI 绿色都不等于完成。
6. **失败处理**：合并失败、目标分支变化或读回不一致时回到第 3 步；不把“已排队”写成“已合并”。

## 外部 Reviewer

需要独立会话时可交给一个未参与实现的独立代理，交由其原始目标、验收标准、revision、允许范围和 verdict 输出路径；要求它只输出 `PASS / ISSUES / BLOCKED`，证据指向 SHA、`file:line`、命令结果或 artifact。只接受通过 `validate_verdict.py` 的 verdict 文件或结构化结果，会话里的自报不算 verdict；外部代理不能写文件时由 Orchestrator 原样转录到 verdict JSON 再校验，转录不改变内容，转录者不被当作 Reviewer。

任务至少写清：

```text
目标：<原始目标>
基线：<共享目录、spec_version、design_version、spec_sha256、design_sha256>，Revision：<sha 或带内容摘要的差异>
验收标准：<可测量标准>
允许范围：<可运行的检查和可读文件>
禁止：修改被检查对象
输出：<path>/verdict.json，字段按 validate_verdict.py
```

把这段作为独立代理的任务内容，并给它独立的可写输出目录。

## 记录

Orchestrator 把 verdict、revision、patch-id 结果和合并读回写入决策日志，evidence 列写实际指针（SHA、PR、`file:line` 或 artifact 路径），不写“已检查”之类的结论。
