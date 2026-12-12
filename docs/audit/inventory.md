# 代理文字盤點（2026-12-05 快照）

> 歷史快照：記錄 2026-12-05 的倉庫狀態；之後的提交已改變檔案與行數，不作當前事實源。

機器可讀版本：[inventory.json](inventory.json)。位元組為檔案大小；行數為換行數。

範圍：掃描 repo 內所有非 `.git` 檔案。未發現 `.cursor` 規則；架構／規格文件集中在 `docs/_archive/dev-flow/` 與 `docs/_archive/dev-workflow/`，均歸為 `archive`。`docs/audit/` 是本次稽核證據，不進入代理執行期。位元組為產生報表時的快照。

## 摘要

| 類別 | 檔案數 | 位元組 | 行數 | 執行期成本 |
| --- | ---: | ---: | ---: | --- |
| archive | 54 | 369,809 | 8,050 | 0（不發布） |
| audit-artifact | 10 | 63,715 | 1,339 | 0 |
| code-or-data | 9 | 47,428 | 1,183 | 僅執行/調用時 |
| conditional-reference | 15 | 58,944 | 914 | 符合條件才讀 |
| config | 1 | 730 | 55 | 0 |
| enforced | 3 | 28,116 | 725 | 僅 CI |
| human-data | 2 | 17,778 | 632 | 有人打開才讀 |
| human-doc | 16 | 77,729 | 1,104 | 有人打開才讀 |
| index | 1 | 2,242 | 38 | 有人打開才讀 |
| instruction | 1 | 133 | 3 | 每次載入 |
| metadata | 16 | 3,148 | 75 | 調用/安裝時 |
| skill-entry | 16 | 70,407 | 920 | 僅調用時 |
| **合計** | **144** | **740,179** | **15,038** | |

## 全檔案清單

| 檔案 | 位元組 | 行數 | 類別 | 執行期 |
| --- | ---: | ---: | --- | --- |
| `.github/workflows/validate.yml` | 400 | 18 | enforced | CI only |
| `.gitignore` | 730 | 55 | config | never |
| `AGENTS.md` | 133 | 3 | instruction | always (system prompt) |
| `README.md` | 2,242 | 38 | index | on-demand |
| `docs/_archive/dev-flow/README.md` | 2,624 | 41 | archive | never (not distributed) |
| `docs/_archive/dev-flow/lean-workflow-proposal.md` | 33,050 | 369 | archive | never (not distributed) |
| `docs/_archive/dev-workflow/README.md` | 9,969 | 98 | archive | never (not distributed) |
| `docs/_archive/dev-workflow/acceptance.md` | 10,611 | 74 | archive | never (not distributed) |
| `docs/_archive/dev-workflow/design.md` | 7,205 | 68 | archive | never (not distributed) |
| `docs/_archive/dev-workflow/roadmap.md` | 4,967 | 58 | archive | never (not distributed) |
| `docs/audit/inventory.json` | 15,884 | 721 | audit-artifact | never (evidence) |
| `docs/audit/inventory.md` | 18,255 | 195 | audit-artifact | never (evidence) |
| `docs/audit/pre-registration.md` | 6,672 | 130 | audit-artifact | never (evidence) |
| `docs/audit/raw/grok_task1.json` | 1,917 | 0 | audit-artifact | never (evidence) |
| `docs/audit/raw/grok_task2.json` | 1,496 | 0 | audit-artifact | never (evidence) |
| `docs/audit/raw/mapping.json` | 1,910 | 109 | audit-artifact | never (evidence) |
| `docs/audit/raw/qwen_task1.json` | 2,197 | 0 | audit-artifact | never (evidence) |
| `docs/audit/raw/qwen_task2.json` | 1,762 | 0 | audit-artifact | never (evidence) |
| `docs/audit/raw/read_audit_final.txt` | 3,675 | 60 | audit-artifact | never (evidence) |
| `docs/audit/scorecard.md` | 9,947 | 124 | audit-artifact | never (evidence) |
| `docs/coding/code-like-me/README.md` | 13,943 | 117 | human-doc | on-demand |
| `docs/git/commit-group/README.md` | 3,875 | 62 | human-doc | on-demand |
| `docs/git/commit-rewrite/README.md` | 3,504 | 58 | human-doc | on-demand |
| `docs/operations/java-troubleshooting/README.md` | 3,775 | 52 | human-doc | on-demand |
| `docs/operations/java-troubleshooting/commands-cheatsheet.md` | 9,598 | 367 | human-data | on-demand |
| `docs/operations/log-troubleshooting/README.md` | 3,011 | 38 | human-doc | on-demand |
| `docs/operations/log-troubleshooting/commands-cheatsheet.md` | 8,180 | 265 | human-data | on-demand |
| `docs/operations/ssh-ops/README.md` | 2,516 | 39 | human-doc | on-demand |
| `docs/productivity/axure-reader/README.md` | 1,886 | 34 | human-doc | on-demand |
| `docs/productivity/plain-summary/README.md` | 3,588 | 80 | human-doc | on-demand |
| `docs/productivity/prompt-refine/README.md` | 3,679 | 73 | human-doc | on-demand |
| `docs/productivity/routine-automation/README.md` | 4,745 | 82 | human-doc | on-demand |
| `docs/productivity/work-summary/README.md` | 6,789 | 89 | human-doc | on-demand |
| `docs/tools/mqtt-publisher/README.md` | 1,885 | 26 | human-doc | on-demand |
| `docs/workflow/agent-model-routing/README.md` | 9,382 | 149 | human-doc | on-demand |
| `docs/workflow/agent-team/README.md` | 9,506 | 104 | human-doc | on-demand |
| `docs/workflow/ask-me/README.md` | 2,072 | 42 | human-doc | on-demand |
| `docs/workflow/gets-me/README.md` | 3,573 | 59 | human-doc | on-demand |
| `scripts/validate_skills.py` | 19,220 | 507 | enforced | CI only |
| `skills/zh-CN/_archive/dev-flow/SKILL.md` | 8,290 | 192 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/agents/openai.yaml` | 189 | 5 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/assets/devflow.defaults.yaml` | 2,816 | 95 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/assets/roles.json` | 1,599 | 63 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/assets/stage-contracts.json` | 10,256 | 390 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/assets/stage-result.schema.json` | 2,422 | 132 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/assets/sub-developer-prompt.md` | 1,265 | 46 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/assets/workflow-state-template.json` | 4,272 | 168 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/adapters/codex.md` | 4,127 | 80 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/checklists/gate-code-review.md` | 1,705 | 52 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/execution-reporting.md` | 6,566 | 89 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/host-adapters.md` | 2,584 | 42 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/knowledge-capture.md` | 2,326 | 81 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/requirement-clarification.md` | 2,772 | 100 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/roles/architect.md` | 4,445 | 144 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/roles/code-reviewer.md` | 4,203 | 143 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/roles/developer.md` | 5,066 | 160 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/roles/knowledge-engineer.md` | 2,981 | 113 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/roles/leader.md` | 2,426 | 92 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/roles/solo-developer.md` | 4,157 | 140 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/roles/test-engineer.md` | 3,972 | 136 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/architect.md` | 974 | 31 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/code-review.md` | 1,457 | 35 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/developer.md` | 1,326 | 34 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/global.md` | 2,785 | 64 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/knowledge-engineer.md` | 748 | 21 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/lang-golang.md` | 1,434 | 42 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/leader.md` | 687 | 17 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/sql-standard.md` | 1,171 | 45 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/rules/tester.md` | 1,070 | 27 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/stage-contracts.md` | 3,207 | 118 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/start-workflow.md` | 9,314 | 282 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/references/workflow-state-spec.md` | 7,741 | 244 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/scripts/role_registry.py` | 12,341 | 326 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/scripts/tests/test_workflow.py` | 35,538 | 926 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-flow/scripts/workflow.py` | 75,849 | 1,953 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/SKILL.md` | 5,691 | 64 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/agents/openai.yaml` | 346 | 6 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/assets/roles.json` | 435 | 24 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/assets/task-record.md` | 1,738 | 31 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/references/clarification.md` | 4,817 | 42 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/references/playbooks.md` | 5,705 | 65 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/references/progression.md` | 19,571 | 188 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/references/roles.md` | 8,243 | 83 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/references/scale.md` | 3,861 | 41 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/references/task-record.md` | 5,006 | 48 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/references/tasks-and-delegation.md` | 7,061 | 75 | archive | never (not distributed) |
| `skills/zh-CN/_archive/dev-workflow/references/verification.md` | 4,828 | 47 | archive | never (not distributed) |
| `skills/zh-CN/coding/code-like-me/SKILL.md` | 7,876 | 87 | skill-entry | on-invoke |
| `skills/zh-CN/coding/code-like-me/agents/openai.yaml` | 171 | 3 | metadata | on-invoke |
| `skills/zh-CN/coding/code-like-me/references/design.md` | 7,257 | 62 | conditional-reference | conditional |
| `skills/zh-CN/coding/code-like-me/references/java.md` | 4,783 | 59 | conditional-reference | conditional |
| `skills/zh-CN/coding/code-like-me/references/verification.md` | 4,076 | 34 | conditional-reference | conditional |
| `skills/zh-CN/git/commit-group/SKILL.md` | 4,620 | 68 | skill-entry | on-invoke |
| `skills/zh-CN/git/commit-group/agents/openai.yaml` | 202 | 5 | metadata | on-invoke |
| `skills/zh-CN/git/commit-group/references/commands.md` | 2,223 | 105 | conditional-reference | conditional |
| `skills/zh-CN/git/commit-rewrite/SKILL.md` | 3,742 | 56 | skill-entry | on-invoke |
| `skills/zh-CN/git/commit-rewrite/agents/openai.yaml` | 205 | 5 | metadata | on-invoke |
| `skills/zh-CN/git/commit-rewrite/references/commands.md` | 3,176 | 135 | conditional-reference | conditional |
| `skills/zh-CN/operations/java-troubleshooting/SKILL.md` | 4,782 | 60 | skill-entry | on-invoke |
| `skills/zh-CN/operations/java-troubleshooting/agents/openai.yaml` | 181 | 5 | metadata | on-invoke |
| `skills/zh-CN/operations/java-troubleshooting/references/diagnostics.md` | 2,961 | 45 | conditional-reference | conditional |
| `skills/zh-CN/operations/log-troubleshooting/SKILL.md` | 3,766 | 51 | skill-entry | on-invoke |
| `skills/zh-CN/operations/log-troubleshooting/agents/openai.yaml` | 196 | 5 | metadata | on-invoke |
| `skills/zh-CN/operations/log-troubleshooting/references/docker.md` | 1,317 | 8 | conditional-reference | conditional |
| `skills/zh-CN/operations/ssh-ops/SKILL.md` | 4,187 | 54 | skill-entry | on-invoke |
| `skills/zh-CN/operations/ssh-ops/agents/openai.yaml` | 209 | 5 | metadata | on-invoke |
| `skills/zh-CN/operations/ssh-ops/references/commands.md` | 8,774 | 121 | conditional-reference | conditional |
| `skills/zh-CN/productivity/axure-reader/SKILL.md` | 3,480 | 37 | skill-entry | on-invoke |
| `skills/zh-CN/productivity/axure-reader/agents/openai.yaml` | 205 | 5 | metadata | on-invoke |
| `skills/zh-CN/productivity/axure-reader/references/troubleshooting.md` | 1,513 | 8 | conditional-reference | conditional |
| `skills/zh-CN/productivity/axure-reader/scripts/axhub/LICENSE` | 1,065 | 21 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/productivity/axure-reader/scripts/axhub/SOURCE.md` | 474 | 2 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/productivity/axure-reader/scripts/axhub/extract.mjs` | 22,924 | 595 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/productivity/axure-reader/scripts/axhub/routing.mjs` | 1,696 | 57 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/productivity/axure-reader/scripts/read-prototype.mjs` | 7,319 | 118 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/productivity/plain-summary/SKILL.md` | 3,665 | 55 | skill-entry | on-invoke |
| `skills/zh-CN/productivity/plain-summary/agents/openai.yaml` | 192 | 4 | metadata | on-invoke |
| `skills/zh-CN/productivity/prompt-refine/SKILL.md` | 3,232 | 60 | skill-entry | on-invoke |
| `skills/zh-CN/productivity/prompt-refine/agents/openai.yaml` | 189 | 4 | metadata | on-invoke |
| `skills/zh-CN/productivity/routine-automation/SKILL.md` | 3,947 | 58 | skill-entry | on-invoke |
| `skills/zh-CN/productivity/routine-automation/agents/openai.yaml` | 184 | 4 | metadata | on-invoke |
| `skills/zh-CN/productivity/work-summary/SKILL.md` | 7,128 | 83 | skill-entry | on-invoke |
| `skills/zh-CN/productivity/work-summary/agents/openai.yaml` | 226 | 5 | metadata | on-invoke |
| `skills/zh-CN/productivity/work-summary/references/format.md` | 1,411 | 46 | conditional-reference | conditional |
| `skills/zh-CN/productivity/work-summary/references/location-and-date.md` | 1,275 | 19 | conditional-reference | conditional |
| `skills/zh-CN/productivity/work-summary/references/save-and-verify.md` | 1,441 | 14 | conditional-reference | conditional |
| `skills/zh-CN/productivity/work-summary/references/time-rules.md` | 4,908 | 27 | conditional-reference | conditional |
| `skills/zh-CN/tools/mqtt-publisher/SKILL.md` | 2,717 | 35 | skill-entry | on-invoke |
| `skills/zh-CN/tools/mqtt-publisher/agents/openai.yaml` | 198 | 5 | metadata | on-invoke |
| `skills/zh-CN/tools/mqtt-publisher/references/commands.md` | 2,542 | 42 | conditional-reference | conditional |
| `skills/zh-CN/tools/mqtt-publisher/scripts/mqtt_publish.py` | 11,627 | 264 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/tools/mqtt-publisher/scripts/requirements.txt` | 33 | 2 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/workflow/agent-model-routing/SKILL.md` | 4,020 | 51 | skill-entry | on-invoke |
| `skills/zh-CN/workflow/agent-model-routing/agents/openai.yaml` | 214 | 5 | metadata | on-invoke |
| `skills/zh-CN/workflow/agent-model-routing/assets/roles.example.json` | 1,384 | 76 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/workflow/agent-model-routing/assets/roles.json` | 906 | 48 | code-or-data | on-invoke/conditional |
| `skills/zh-CN/workflow/agent-model-routing/references/model-routing.md` | 11,287 | 189 | conditional-reference | conditional |
| `skills/zh-CN/workflow/agent-team/SKILL.md` | 7,217 | 65 | skill-entry | on-invoke |
| `skills/zh-CN/workflow/agent-team/agents/openai.yaml` | 184 | 5 | metadata | on-invoke |
| `skills/zh-CN/workflow/ask-me/SKILL.md` | 3,478 | 56 | skill-entry | on-invoke |
| `skills/zh-CN/workflow/ask-me/agents/openai.yaml` | 202 | 5 | metadata | on-invoke |
| `skills/zh-CN/workflow/gets-me/SKILL.md` | 2,550 | 44 | skill-entry | on-invoke |
| `skills/zh-CN/workflow/gets-me/agents/openai.yaml` | 190 | 5 | metadata | on-invoke |
| `tests/test_validate_skills.py` | 8,496 | 200 | enforced | CI only |

## 主張分類

分類代碼：**D** = 重述程式碼／型別／既有文件（刪除）；**M** = 可機械化強制（轉成驗證器、測試、CI 後刪除散文）；**J** = 無法化約的判斷（僅在簡潔時保留）；**A** = 歸檔、不進入執行期；**R** = 條件性參考資料。

| 文件／群組 | 主張 | 分類 | 處置 |
| --- | --- | --- | --- |
| `AGENTS.md`（133 B） | 跑驗證器與測試 | M（指向執行入口） | 保留 3 行 |
| `README.md`（2,242 B） | 技能索引、安裝、維護入口 | M（索引由驗證器檢查）＋J（安裝取捨） | 保留人類導覽，刪除規則與技能摘要 |
| `scripts/validate_skills.py`、`tests/`、`.github/` | 結構、命名、欄位、章節、連結、索引、雙語、密鑰 | M 的執行形式 | CI 執行 |
| `skills/*/*/*/SKILL.md`（16 個） | 範圍、流程、交付模板 | M（章節／欄位／連結／大小）＋J（領域流程、授權邊界、失敗處理） | 保留 J；結構由驗證器接管 |
| `skills/*/*/*/references/*.md` | 條件性細節 | R | 保留；只在調用且符合條件時讀 |
| `skills/*/*/*/agents/openai.yaml` | 宿主元數據 | M | 保留，由驗證器檢查 |
| `docs/<分類>/<技能>/README.md`（16 份） | 人類使用說明 | D（重複 SKILL.md 的執行規則）＋J（導覽、FAQ） | 保留導覽；重複規則為後續清理候選 |
| `docs/operations/*/commands-cheatsheet.md` | 命令速查 | R／資料 | 保留，按需打開 |
| `docs/_archive/**`、`skills/**/_archive/**` | 已退役流程與規格 | A | 不發布、不索引、執行期 0 |
| `docs/audit/**` | 本次稽核證據與計分卡 | 稽核產物 | 不進入執行期 |

## 執行期上下文結論

- 常駐成本只剩 `AGENTS.md` 的 133 bytes（加上宿主注入的 RTK 指示）。`README.md`、`docs/`、`references/` 與技能 `SKILL.md` 都不會自動進入上下文。
- 任務 1 的 A 條件中，`work-summary`、`plain-summary`、`skill-guide` 被實際打開；其餘 13 個技能從未進入上下文。任務 2 全部 16 個技能都未被打開。未打開的技能成本為 0。
- `_archive/` 共 54 個檔案、369,809 bytes，不參與安裝與索引；成本是倉庫體積，不是上下文視窗。
