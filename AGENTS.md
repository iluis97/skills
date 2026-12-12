# 技能仓库

修改技能后运行 `python3 scripts/validate_skills.py .` 与 `python3 -m unittest discover -s tests`；改行为规则另做同一任务前后对比。

## 可执行校验

`validate_skills.py` 与测试强制：

- **入口**：`skills/<语言>/<分类>/<技能名>/SKILL.md`；语言、分类、kebab-case、frontmatter name 与目录一致。
- **frontmatter**：只允许 name、description、disable-model-invocation；description ≤400 字符且不重复正文。
- **包结构**：包根仅 SKILL.md；子目录限 references/agents/scripts/assets；无空目录、内嵌 AGENTS.md、越界链接、孤儿 references、缺失包内路径。
- **契约**：`## 适用与不适用` 同时写适用和不适用；`## 交付` 用列表或代码块；无重复二级标题；≤500 行、≤12000 字节。
- **调用**：非 `code-like-me` 技能设 `disable-model-invocation: true` 和 `allow_implicit_invocation: false`；自动入口只有 `code-like-me`。
- **索引**：根 README 不写 `适用与不适用`/`交付`；根 README 与 ask-me 技能表覆盖全部技能，分类/名称/调用/链接一致。
- **文档**：`docs/<分类>/<技能>/README.md` 与技能一一对应并链接入口；不写 `适用与不适用`/`交付`；整段复制告警。
- **全仓**：Markdown 相对链接与锚点可解析；JSON 可解析；不提交 `.DS_Store` 或密钥。
- **隔离**：`agent-session` 定义文件与索引不出现具体后端名、代理名或实现细节。
- **措辞**：SKILL.md 与 references 不用 IMPORTANT/MUST/CRITICAL、务必、极其重要，不强制逐步推理或委派。

判断规则（目标优先、量级决定结构、删过时结构、验证最终成果、行为评估）见[维护与治理](docs/maintenance.md)；契约写法见[技能契约](docs/contract.md)。