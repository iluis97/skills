# Personal Skills

个人技能库，按语言划分技能包，目前主要维护中文版本（`zh-CN`）。每个语言包可独立安装和使用；其他语言以仓库中实际提供的目录为准，同一技能在不同语言下保持相同的调用名称。

## 文件职责

```text
skills/
└── zh-CN/
    ├── coding/          # 代码实现与文档质量
    │   └── code-like-me/
    ├── workflow/        # 多角色编排与任务推进
    │   ├── agent-team/
    │   ├── agent-model-routing/
    │   ├── goal-align/
    │   └── skill-guide/
    ├── git/             # 提交与分支等版本控制操作
    │   ├── commit-rewrite/
    │   └── commit-group/
    ├── operations/      # 运维与故障排查
    │   ├── java-troubleshooting/
    │   ├── log-troubleshooting/
    │   └── ssh-ops/
    ├── tools/           # 工具类技能
    │   └── mqtt-publisher/
    ├── productivity/    # 个人效率与辅助工具
    │   ├── axure-reader/
    │   ├── plain-summary/
    │   ├── routine-automation/
    │   ├── prompt-refine/
    │   └── work-summary/
    └── _archive/        # 已被取代、不再分发的归档技能
        ├── dev-flow/
        └── dev-workflow/
docs/
├── coding/
├── workflow/
├── git/
├── operations/
├── productivity/
├── tools/
├── _archive/
└── authoring-checklist.md
```

- `skills/<语言>/<分类>/<技能名>/SKILL.md`：所选语言的技能执行入口。
- 项目根目录 [AGENTS.md](AGENTS.md)：通用维护要求；维护具体技能前，自行阅读对应的 `docs/<分类>/<技能名>/README.md`。
- 技能包内 `references/`：按条件读取的补充资料，如 `java.md`、`docker.md`、`commands.md`。
- 技能包内 `agents/openai.yaml`：所选语言的技能展示信息和调用策略。
- 技能包内 `scripts/`：可执行脚本；`assets/`：模板、图片等资源，按需创建。
- `docs/<分类>/<技能名>/README.md`：中文使用说明及已有语言包的索引。例如，[code-like-me 使用说明](docs/coding/code-like-me/README.md)介绍实际代码变更中的编码偏好，不用于只读分析或纯文档维护；开发场景与改动边界、通用流程、编码偏好和交付要求集中在技能入口，设计与实现细则、验证细则和 Java 规则分别在 `references/design.md`、`references/verification.md`、`references/java.md` 中按条件读取；交付区分代码核对、本地模拟及实际集成或部署验证，用户可按其中的验收流程用真实任务在新会话验证。
- [agent-team 使用说明](docs/workflow/agent-team/README.md)：开发任务的默认团队组织方式：维护一版宿主无关的角色职责契约（Leader、Designer、Builder、Reviewer），四种角色是基线而非上限，可按任务需要增派；具体调度与执行实现交由各 Agent Harness 完成。
- [agent-model-routing 使用说明](docs/workflow/agent-model-routing/README.md)：按 small/medium/large 复杂度解析 Leader、Designer、Builder、Reviewer 的模型与思考强度，读取用户配置并在 Claude Code / Codex 能力内应用，缺失时使用内置默认；只输出路由表，不改变角色职责和调度。
- [goal-align 使用说明](docs/workflow/goal-align/README.md)：用自己的话说明用户的目标、当前问题和本次范围，区分事实与推断；独立调用交付理解，明确授权继续时直接推进，有关键歧义才提问。
- [skill-guide 使用说明](docs/workflow/skill-guide/README.md)：根据任务推荐合适的技能、调用方式和所需输入；只做选择和建议，不自动调用被推荐的技能。
- [commit-rewrite 使用说明](docs/git/commit-rewrite/README.md)：整理提交历史，拆分混合提交、合并碎片提交、重排顺序并补全信息，只改组织方式并校验树哈希。
- [commit-group 使用说明](docs/git/commit-group/README.md)：把工作区未提交改动按变更单元分组提交，以填写 scope 的完整提交信息供确认，正文仅保留必要补充；含缺陷修复时失败用例或复现证据先于修复提交。
- [work-summary 使用说明](docs/productivity/work-summary/README.md)：按完整需求整理每日工作记录，默认省略测试内容和未执行事项声明，确认后保存；时间、状态与工时细则及记录格式按条件读取包内参考资料。
- [axure-reader 使用说明](docs/productivity/axure-reader/README.md)：读取 Axure、Axhub 原型链接，逐链接提取页面内容、批注与交互并整理需求。
- [plain-summary 使用说明](docs/productivity/plain-summary/README.md)：把长文、报告、会议或对话用大白话压成一句话结论和少量要点，重点突出、简明扼要；默认不逐段复述，也不堆术语。
- [routine-automation 使用说明](docs/productivity/routine-automation/README.md)：把日常重复流程从目标出发，四步完成目标对齐、旧流程交接、隐性经验挖掘和流程升级，先出方案再落地。
- [prompt-refine 使用说明](docs/productivity/prompt-refine/README.md)：把模糊提示词改成一手的、可验收的任务说明，删掉客套和空话，不为长而长。
- [java-troubleshooting 使用说明](docs/operations/java-troubleshooting/README.md)：排查运行中 Java 服务的响应变慢、无响应、内存增长等异常，按宿主机资源、容器限额、JVM、代码逐层归因；资源和性能结论带基线与波动范围；优先 Arthas，不可用时回退 JDK 原生工具。
- [log-troubleshooting 使用说明](docs/operations/log-troubleshooting/README.md)：按调查目标定位请求和统计，结合代码、部署及相关变更定位原因，以可复核证据支撑结论并说明覆盖缺口。
- [mqtt-publisher 使用说明](docs/tools/mqtt-publisher/README.md)：维护 MQTT 环境和接收方昵称，通过主题发布文本或文件消息；完整技能及独立脚本位于 [skills/zh-CN/tools/mqtt-publisher](skills/zh-CN/tools/mqtt-publisher/SKILL.md)。
- [ssh-ops 使用说明](docs/operations/ssh-ops/README.md)：连接服务器，连不上时指导完成连接，连接后按用户要求在授权范围内执行远程操作。

每个技能包根目录只保留 `SKILL.md` 文件；其他文件放入包内对应子目录，不创建空目录占位。每个语言包包含执行所需的完整资料和资源，包内引用指向当前语言包中的文件。通用维护约定在根目录，专属维护说明在各技能对应的中文 README，包内不另设 `AGENTS.md`。

## 安装与切换语言

1. 在 `skills/` 下选择实际存在的语言包，目前维护 `zh-CN` 中文目录；其他语言包提供后按相同结构安装。
2. 将所选语言、分类下的完整技能文件夹复制到宿主的技能目录，保持技能文件夹名称不变。例如，将 `skills/zh-CN/coding/code-like-me/` 复制到 `<宿主技能目录>/code-like-me/`。
3. 在新会话中可通过原名称显式调用，例如 `$code-like-me`；是否允许自动触发以该技能的配置为准。技能读取所安装语言包的入口规则及命中的参考资料。

每个宿主默认只安装同一技能的一种语言。有其他语言包可用时，先核对安装目标并备份已有副本，再用所选语言的完整包更新同一位置，保留已有扩展配置；不要留下两套同名技能或混用两种语言的文件。不同技能可以分别选择语言。

新增技能默认手动触发，设置 `disable-model-invocation: true` 和 `policy.allow_implicit_invocation: false`；用户明确指定其他触发方式时按其要求配置。自动调用技能省略这两个字段，不显式写 `false` / `true`；删除字段后若 `policy` 为空，一并移除。维护已有技能时保留其调用方式，手动调用配置保持现状，自动调用配置按上述省略规则维护。仓库源码与已安装副本独立，仓库变更后需另行同步安装副本。

## 语言版本维护

优先维护中文包，不为凑齐语言目录创建英文占位包。同一技能的不同语言包共用技能名称；不同技能名称唯一，每个语言目录内名称唯一。提供中英文版本时，按分类、技能名和包内相对路径配对，例如：

- `skills/en/coding/code-like-me/SKILL.md` ↔ `skills/zh-CN/coding/code-like-me/SKILL.md`。

已有双语版本的内容，修改任一份时在同一批改动中同步另一份，保持含义、规则强度、边界、例外和示例行为一致；新增、删除、重命名时同步配对资料和链接。用户明确要求分阶段验收时，先按指定版本修改，列明待同步项，再在后续阶段完成同步。

已有的两种语言包保持相同的格式、结构和内容，包括 frontmatter、宿主元数据和所需资源；翻译自然语言，保留字段名、技能名和配置值。中文包不额外添加英文来源、阅读用途、技能入口等说明，也不将 frontmatter 中的描述重复放入正文；原文已有的说明照常翻译。

Agent 执行时仅读取已安装语言包的入口及所需的包内补充资料；维护双语内容时按需对照双方。`docs/` 保留使用说明，不另存第三份执行规则。

## 维护检查

修改后人工核对名称、调用配置、语言包完整性、中英文语义、包内链接及文档索引，不添加校验脚本或测试类。可使用 [技能维护检查清单](docs/authoring-checklist.md) 逐项检查；宿主实际调用效果在新会话中确认。
