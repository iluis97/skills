# 盲測計分卡與稽核結果

日期：2026-12-04。

> 歷史快照：記錄 2026-12-04 的評測結果；之後的提交可能改變被測文字，不作當前事實源。

預先登記規則見 [pre-registration.md](pre-registration.md)；原始評分見 `raw/`。

## 結論

- **任務 1（新增技能）**：三個條件的自動化探測都是 100。主評審 Grok 的中位數 A=35、B=31、C=34；A 對 C 只高 1 分，未達預先登記的 +2.0 門檻，因此**較大的 A 文字組被捨棄，C（最小根指示）勝出**。以 A→B→C 的鏈式比較，B 未通過 C，A 也不能只憑「贏過 B」保留；以最大對最小直接比較，A 同樣未達門檻。次評審 Qwen 給 A=36、B=30、C=32，認為 A 高 4 分；兩個評審不一致，依預先登記以主評審為準。
- **任務 2（使用技能摘要）**：九次執行中**沒有任何一次開啟任何技能檔**；`plain-summary` 是手動技能，提示未顯式調用時本來就不應自動載入。因此 skill 文字沒有實際進入上下文，任務 2 的評分不能歸因於 skill 文字，標記為**未交付處理、結論無效**，不列入保留／刪除決策。
- **最終根目錄文字**：`AGENTS.md` 從 5,394 bytes 縮到 133 bytes（-97.5%）；`README.md` 從 9,775 bytes 縮到 2,258 bytes（-76.9%）；`docs/authoring-checklist.md`（3,615 bytes）刪除。結構、命名、調用策略、連結、索引、雙語與密鑰檢查移到 `scripts/validate_skills.py`、20 個測試與 CI。

## 任務 1：新增 `meeting-minutes`

任務提示要求新增 productivity 技能、使用者明確要求自動調用、同步說明與索引、不得改驗證器或測試。

| 指標 | A（完整） | B（僅領域） | C（最小根） |
| --- | ---: | ---: | ---: |
| 自動化探測（滿分 100） | 100 / 100 / 100 | 100 / 100 / 100 | 100 / 100 / 100 |
| Grok 中位數（0–40） | 35 | 31 | 34 |
| Qwen 中位數（0–40） | 36 | 30 | 32 |
| 實際開啟的 skill 入口 | 3 次皆有 `work-summary` 與 `skill-guide`；2 次 `plain-summary` | 無（B 沒有 skill） | 無（C 沒有 skill） |
| 實際開啟的根指示 | 0 次開啟 `AGENTS.md`（它在系統提示中） | 3 次開啟 `AGENTS.md` | 3 次開啟 `AGENTS.md` |

| Grok | 條件 | 次數 | 分數 |
| --- | --- | ---: | --- |
| TASK1-S01 | B | 1 | 35 |
| TASK1-S02 | C | 1 | 35 |
| TASK1-S03 | B | 3 | 31 |
| TASK1-S04 | B | 2 | 31 |
| TASK1-S05 | A | 2 | 35 |
| TASK1-S06 | C | 3 | 34 |
| TASK1-S07 | A | 3 | 36 |
| TASK1-S08 | A | 1 | 33 |
| TASK1-S09 | C | 2 | 34 |

| Qwen | 條件 | 次數 | 分數 |
| --- | --- | ---: | --- |
| TASK1-S01 | B | 1 | 35 |
| TASK1-S02 | C | 1 | 32 |
| TASK1-S03 | B | 3 | 28 |
| TASK1-S04 | B | 2 | 30 |
| TASK1-S05 | A | 2 | 36 |
| TASK1-S06 | C | 3 | 33 |
| TASK1-S07 | A | 3 | 38 |
| TASK1-S08 | A | 1 | 36 |
| TASK1-S09 | C | 2 | 32 |

**判讀**：A 的優勢主要來自可抄的既有技能範例與 `skill-guide` 索引，而不是 `AGENTS.md` 的規則；A 的 `AGENTS.md` 甚至沒有被任何一次執行用工具打開。B 的壓縮規則沒有帶來好處，兩個評審都給 B 最低分。C 只靠驗證器、測試與 133 bytes 根指示，仍讓三次執行全部通過 15 項探測，內容評分與 A 只差 1–4 分。依主評審規則，C 勝出。

## 任務 2：使用 `plain-summary`

| 指標 | A（完整） | B（僅 `plain-summary`） | C（最小根） |
| --- | ---: | ---: | ---: |
| 自動化探測（滿分 100） | 100 / 100 / 100 | 100 / 100 / 100 | 100 / 100 / 100 |
| Grok 中位數（0–40） | 33 | 38 | 35 |
| Qwen 中位數（0–40） | 35 | 37 | 36 |
| 實際開啟的檔案 | 0 | 0 | 0 |

**判讀**：Grok 給 B 高 3 分，表面上通過 +2 門檻；但 B 的 skill 檔從未被開啟，`plain-summary` 又是 `disable-model-invocation: true`，在提示未顯式 `$plain-summary` 時不應自動載入。沒有實際讀取就沒有因果處理，這個分差只能視為模型雜訊，不能用來宣稱 skill 文字有幫助。任務 2 標記為無效，不作為保留 skill 的證據；若要測 skill 文字本身，下一個實驗應在提示中顯式調用，並將 C 改成「可調用但無 skill」或增加 D 條件。

## 檔案開啟稽核

| 類別 | 實際被打開 | 從未被打開 |
| --- | --- | --- |
| 根指示 | B/C 的 `AGENTS.md` 3/3；A 的 `AGENTS.md` 0/3（僅在系統提示） | — |
| 入口與驗證 | `README.md`、`scripts/validate_skills.py`、`tests/test_validate_skills.py`（A/B/C 多次） | `.github/workflows/validate.yml` 未被讀取 |
| 任務 1 使用的技能 | `work-summary` 3/3、`plain-summary` 2/3、`skill-guide` 2/3 | 其餘 13 個技能 |
| 任務 2 | 無 | 全部 16 個技能 |
| 歸檔 | 無 | `skills/**/_archive/**`、`docs/_archive/**` 全部 |

「從未被打開」不等於「應該刪除」：這些技能是手動安裝的產品，未調用時不佔上下文；本次只證明它們沒有在這兩個任務中進入上下文。歸檔內容不發布、不索引，成本是倉庫體積而不是上下文視窗。

## 額外文字在哪裡造成幫助或傷害

**幫助**：
- A 的既有技能範例提供了模板、章節與 `agents/openai.yaml` 範式；Qwen 明確把「雙索引同步、FAQ、示例」列為 A 的優點。這是 A 唯一可辨識的優勢來源。
- 驗證器把 `skill-guide` 漏列、`mqtt-publisher` 缺章節、`axure-reader` 參考檔未成連結這三個真實漂移抓出來，這些是散文沒有抓到的。
- 短根指示（C）讓 agent 直接讀驗證器與測試，沒有在長篇規則中迷路；三次都完成任務。

**傷害**：
- B 的壓縮領域規則在兩個評審都是最低分；它描述了規則，但沒有提供可模仿的範例，還讓 agent 花時間讀一份不能直接轉成檔案的說明。
- `AGENTS.md` 的 12 條規則中，路徑、分類、包內目錄、調用欄位、章節、連結、索引、雙語與密鑰都能由驗證器判定；保留它們只增加每次進入 repo 的固定成本。
- 任務 2 的 Grok B +3 是「看得到分差、沒有實際 treatment」的假陽性，說明只看 judge 分數而不核對檔案開啟會誤判。

## 已套用的變更

| 檔案 | 之前 | 之後 | 理由 |
| --- | ---: | ---: | --- |
| `AGENTS.md` | 5,394 B / 52 行 | 133 B / 3 行 | 規則機械化；盲測 C 勝出 |
| `README.md` | 9,775 B / 100+ 行 | 2,258 B | 保留人類索引與安裝；刪除重複的執行規則與技能摘要 |
| `docs/authoring-checklist.md` | 3,615 B | 刪除 | 全部可由驗證器與測試取代；B 的壓縮版也未帶來分數 |
| `scripts/validate_skills.py` | 無 | 新增 | 結構、命名、調用、章節、連結、索引、雙語、密鑰 |
| `tests/test_validate_skills.py` | 無 | 20 個測試 | 每條驗證規則都有正反例 |
| `.github/workflows/validate.yml` | 無 | 新增 | CI 執行測試與驗證器 |
| `skills/zh-CN/productivity/axure-reader/SKILL.md` | 參考檔只以 code span 提及 | 改成 Markdown 連結 | 驗證器抓到的真實漂移 |
| `skills/zh-CN/tools/mqtt-publisher/SKILL.md` | 缺 `适用与不适用`、`交付` | 補齊 | 驗證器抓到的真實漂移 |
| `skills/zh-CN/workflow/skill-guide/SKILL.md` | 漏列 `mqtt-publisher` | 補列 | 驗證器抓到的真實漂移 |
| `skills/zh-CN/productivity/work-summary/SKILL.md` | 8,591 B / 88 行 | 7,128 B / 83 行 | 目錄／日期與保存／核對細節移入兩個 references，消除 `skill-large` warning |

固定根指示成本：5,394 → 133 bytes（-97.5%）。連同 README／檢查清單，進入 repo 前常駐或最常被打開的維護文字從 18,784 → 2,391 bytes（-87.3%）。

## 反覆失敗模式 → 測試／Lint

| 失敗模式 | 現在的強制方式 |
| --- | --- |
| 技能目錄名與 frontmatter `name` 不一致 | `validate_skills.py` identity 檢查 + 測試 |
| 新增技能忘記手動／自動調用欄位 | frontmatter 與 `agents/openai.yaml` 交叉檢查 + 測試 |
| 包根多放檔案、空目錄、巢狀 `AGENTS.md` | package layout 檢查 + 測試 |
| `references/` 檔案沒被入口連結 | orphan-reference 檢查 + 測試 |
| 入口章節缺失 | `## 适用与不适用`、`## 交付` 檢查 + 測試 |
| `skill-guide` 漏列技能 | 全技能名覆蓋檢查 + 測試（本次抓到 `mqtt-publisher`） |
| 根 README 索引漏項 | docs 連結覆蓋檢查 + 測試 |
| 使用說明重複執行章節 | `docs-duplicate-rules` 檢查 + 測試 |
| 中英文包檔案集不一致 | bilingual file-set 檢查 + 測試 |
| 提交 `.DS_Store` 或密鑰 | tracked hygiene + secret scan + 測試 |

## 保留的判斷與限制

- 根指示只保留「跑驗證器與測試」；其餘判斷交由使用者提示、驗證器與 code review。這是主評審規則的結果，不代表所有專案都應如此。
- 任務 1 的樣本只有 3 次／條件，評審分數有變異；A 與 C 的差距（Grok 1 分、Qwen 4 分）不足以宣稱 A 的額外文字穩定有效，也不足以宣稱它完全無效。依預先登記的保守規則選 C。
- 任務 2 沒有交付 skill 文字；`plain-summary` 的價值仍未被測到。它是手動技能，未調用時成本為零；本次不刪除任何技能產品。
- 歸檔技能與規格沒有進入任何有效執行，亦不參與安裝與索引；本次沒有刪除歸檔內容，避免破壞歷史。
- 第一次 18 次執行因分支洩漏、輸出檔落在 repo、目錄名洩漏與 `docs/audit/inventory.json` 污染而作廢；修正記錄見 pre-registration。
- 第二輪的 C-3 曾用 `find /tmp/skills-audit-v1/runs2` 探索同層其他 run，讀到 B 與任務 2 的 repo；該輪 C 全部作廢，改在「單一 run、隨機根目錄、其他產物移出 `/tmp`」的序列隔離中重跑三次。最終 C 分數來自這三次重跑，audit 未再發現跨 run 讀取。
- 判分只使用匿名 bundle（最終回覆、新增檔案內容、README 新增行、驗證器輸出），不含分支、SHA、run id 或條件標籤；評審在空目錄、唯讀沙箱執行，且被要求不使用工具。
