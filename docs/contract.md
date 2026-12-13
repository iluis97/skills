# 技能契约

每个技能在自己的 `SKILL.md` 中声明契约；本文件定义契约的检查项和写法，不重复各技能的具体内容。

## 检查项

| 项 | 要回答 |
|---|---|
| 目的 | 解决什么问题，产出什么结果 |
| 触发 | 什么任务该用；什么任务不该用 |
| 输入 | 需要用户提供什么；缺失时怎么办 |
| 输出 | 交付格式和证据 |
| 非目标 | 明确不做什么 |
| 相邻技能 | 与谁重叠、如何分界、何时交接 |
| 组合 | 多技能的顺序和 handoff |
| 调用 | 手动或自动；是否允许隐式调用 |

## 写法

- **适用与不适用**：同时写清适用和不适用；边界写清不修改什么、不代替谁判定。
- **交付**：用列表或代码块写输出结构，并说明证据和未覆盖项。
- **相邻与组合**：在职责、交接或依赖段落说明与谁重叠、何时交接；专业技能只声明自身输入输出，不维护调用方角色。
- **调用**：自动/手动写在 frontmatter 的 `disable-model-invocation`，宿主展示与隐式调用策略写在 `agents/openai.yaml`。自动技能的 description 必须同时写清“做什么、何时用、不用于什么”；手动技能设置 `disable-model-invocation: true` 和 `allow_implicit_invocation: false`。默认自动，只有带外部副作用、不可逆操作或需要显式授权的技能保持手动。
- **单一来源**：具体契约只写在 `SKILL.md`；根 `README.md` 只做技能索引，本文件只做检查项，不重复技能内容。
- **可执行边界**：校验器检查章节是否存在、`交付` 是否用列表或代码块、调用字段和链接是否成立；内容是否准确、证据是否充分、相邻边界是否合理由评审判断。

## 运行数据与路径

技能运行时只写 `$AGENT_DATA_HOME`（默认 `~/agent-data`；Windows `%USERPROFILE%\agent-data`），先按用途分层，再按技能 ID 分目录：

| 目录 | 内容 | 规则 |
|---|---|---|
| `config/<skill>/` | 用户编辑的配置 | 持久 |
| `data/<skill>/` | 用户可见产物 | 持久；不自动删除 |
| `cache/<skill>/` | 可重建缓存 | 可随时删除 |
| `logs/<skill>/` | 运行日志 | 按技能分目录；不写密码、令牌、任务正文 |
| `state/<skill>/` | manifest、索引、锁、可恢复状态 | 作为运行事实源 |
| `work/<skill>/` | worktree、临时工作区 | 体积大，任务结束后可删 |

路径优先级：命令参数 > 技能环境变量（如 `WORK_SUMMARY_DIR`、`FACTORY_HOME`）> `AGENT_DATA_HOME` > 默认值。项目内配置和证据留在项目：`.agent-team/roles.json`、`.audit/<task>.tsv`。

日志文件名：日常 `<YYYY-MM-DD>.jsonl`，按 run `<run-id>.log`。stdout 仍是交付通道，文件日志只用于排查；日志不自动清理。

## 命名

- 技能 ID 用小写 kebab-case，优先 `<领域>-<动作|对象>`；同领域共享前缀，在宿主 `/` 列表中按字母聚在一起，便于定位：`agent-*`、`code-*`、`git-*`、`ops-*`、`prompt-*`、`mqtt`、`axure-*`、`automation-*`。
- 没有自然领域的技能用简短描述名，如 `requirement-brief`、`task-breakdown`、`design`、`plain-summary`、`work-summary`；后缀优先用动词（`refine`、`deepen`、`publish`、`read`）或名词（`team`、`factory`、`session`、`ssh`、`java`、`log`、`workflow`、`brief`、`breakdown`）。
- 不用第一人称（`me`/`you`）、隐喻动词和 `-er`/`-or` 名词；领域前缀已表达范围时，后缀不再重复领域，也不用 `troubleshooting`、`automation`、`routing` 这类长后缀。
- 保留名：`acceptance`、`code-like-me`、`gets-me`、`work-summary`。`pick-skill` 是导航与编排入口；改名需同步 `scripts/validate_skills.py` 与测试。
- 显示名用简短动作短语，与 ID 同义；ID 是调用名，只放 `agents/openai.yaml` 的 `display_name`。

## 新增或修改技能

1. 先回答检查项，再写 `SKILL.md`。
2. 与现有技能重叠时，先改边界或合并，不直接新增。
3. 修改后运行 `python3 scripts/validate_skills.py .` 与 `python3 -m unittest discover -s tests`；结构、调用、索引、链接与措辞的可执行检查见根 [AGENTS.md](../AGENTS.md#可执行校验)，会改变行为的规则另做同一任务的前后对比。

能力地图见根 [README](../README.md)，调用模型、单一事实来源、术语与治理见[维护与治理](maintenance.md)。
