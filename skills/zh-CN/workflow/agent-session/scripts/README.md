# 实现层说明

本目录是实现层，负责把技能契约落到具体终端环境。技能定义、元数据和 `references/` 不感知这里的具体后端；新增或替换后端只改本目录。

## 目录

```text
scripts/
  open_session.py     # 核心 CLI：参数、选择、通用输出、退出码
  README.md           # 本文件
  backends/
    __init__.py       # 注册表与选择
    base.py           # SessionRequest / SessionResult / Provider 协议
    util.py           # 进程、JSON、送达确认等共享工具
    herdr.py          # 可见多窗格终端
    rex.py            # 可见 block 终端
    hc.py             # 持久化后台终端
    plain.py          # 只返回命令
```

## 核心 CLI

```bash
python3 scripts/open_session.py \
  --agent <command> \
  [--argv TOKEN ...] \
  --task "修复登录跳转" \
  --cwd /path/to/repo \
  [--name login-fix] \
  [--resume [--resume-argv TOKEN ...]] \
  [--backend auto|herdr|rex|hc|plain] \
  [--option key=value ...] \
  [--focus] \
  [--dry-run] \
  [--json]
```

- `--agent` 接受任意代理命令名；`pi`、`codex`、`claude` 有内置启动/恢复命令，其他名称默认执行同名可执行文件。
- `--argv` 覆盖新会话的完整 argv，可重复；用于子命令或额外参数。
- `--resume-argv` 覆盖恢复会话的完整 argv，可重复，必须配合 `--resume`。
- 以 `--` 开头的 token 写成 `--argv=--flag` 或 `--resume-argv=--flag`。
- 任务始终追加在 `agent_argv` 最后；代理需要把首条任务作为最后一个位置参数接收。
- `--backend auto` 按环境选择；显式名称用于覆盖。
- `--option` 是后端私有参数，核心不解释 key。
- `--dry-run` 只生成计划，不启动进程。
- `--list-backends` 列出注册表及每个后端的选项；可配合 `--json`。
- 退出码：`0` 成功或送达未确认；`3` 启动错误；`4` 明确未送达；`2` 参数错误。

核心只消费 `provider / session / placement / state / wait / poll / enter / delivery / status / screen_tail` 等通用字段；后端私有信息放在结果的 `details` 中。

## 当前后端

| 名称 | 能力 | 自动选择条件 | 默认放置 |
| --- | --- | --- | --- |
| `herdr` | visible, attachable | 存在 `HC_TERMINAL_ID`，优先级 30 | 新建 space；显式 `space` 才在现有 space 加标签页 |
| `rex` | visible, attachable | 存在 `REX_BLOCK`，优先级 20 | 新建 session；显式 `session` 才在现有 session 加 block |
| `hc` | attachable, persistent | `hc` 可执行，优先级 10 | 新建终端；结果返回 `attach` 命令 |
| `plain` | command | 兜底，优先级 0 | 不创建会话，只返回命令 |

同时存在多个标记时取优先级最高者；优先级相同时按注册表顺序取先注册者。

默认在隔离单元内新建：`herdr` 的 space、`rex` 的 session、`hc` 的终端。后端不查找、不猜测、不回退到当前选中或调用方所在的现有容器；新建失败就报错，不自动改用现有会话。只有调用方显式传入目标选项时才复用现有容器，结果用 `placement` 标明 `new` 或 `existing`。

`enter` 是进入命令：`herdr` 优先选中新标签页，取不到标签页时聚焦终端；`rex` 聚焦新 block；`hc` 返回 `attach` 命令。

### 等待与轮询

启动结果同时是会话卡片：`state`、`wait`、`poll` 让宿主和用户知道现在什么状态、怎么等一次、没有等待能力时怎么查。

- 有 `wait` 时只运行一次；返回仍在运行或无法确认时再用 `poll`。不要写轮询循环，也不要根据屏幕文本猜完成。
- `hc wait` 返回 `reason=message` 表示等待期间收到消息，不是完成；处理消息后按需再等。
- `herdr` / `hc`：`wait` 为 `hc wait <target> --json --timeout 180`，`poll` 为 `hc get <target> --json`。
- `rex`：没有 turn 级 `wait`（原生 `rex wait` 只等进程退出，不能判断 agent 一轮结束）；`poll` 为 `program_status` 查询。返回空记录表示 agent 未报告状态，交回宿主轮询或查看屏幕。
- `plain`：不创建会话，没有 `wait` / `poll`。

### 后端私有选项

| 后端 | `--option` key | 说明 |
| --- | --- | --- |
| `herdr` | `space` | 显式复用现有 space；省略时新建 space |
| `herdr` | `bin` | `herdr-app` 可执行文件路径 |
| `herdr` | `hc_bin` | `hc` 可执行文件路径，用于状态确认 |
| `rex` | `session` | 显式复用现有 Rex 会话名或 ID；省略时新建 session |
| `rex` | `bin` | `rex` 可执行文件路径 |
| `hc` / `plain` | 无 | — |

## 代理命令

| agent | 新会话 | `--resume` |
| --- | --- | --- |
| pi | `pi` | `pi --continue` |
| codex | `codex` | `codex resume --last` |
| claude | `claude` | `claude --continue` |
| 其他 | `<agent>` | 必须用 `--resume-argv` 指定 |

任务作为 argv 的最后一项传入。不要改用 `pi -p`、`codex exec` 等一次性模式。

任意代理示例：

```bash
# 可执行文件名就是代理名
python3 scripts/open_session.py --agent gemini --task "检查这个仓库"

# 需要子命令时覆盖 argv；任务会追加在 run 之后
python3 scripts/open_session.py \
  --agent opencode \
  --argv opencode --argv run \
  --task "检查这个仓库"

# 恢复任意代理时给出完整恢复 argv
python3 scripts/open_session.py \
  --agent opencode \
  --resume \
  --resume-argv opencode --resume-argv run --resume-argv=--continue \
  --task "继续上一场对话"
```

## 各后端行为

### herdr

默认新建 space：

```sh
herdr-app do space.new --name <name> --folder <cwd> \
  --argv '["pi"]' --task "任务" --focus false
```

只有显式传入 `--option space=<id>` 时，才在现有 space 中新建标签页：

```sh
herdr-app do tab.new --name <name> --space <space> --folder <cwd> \
  --argv '["pi"]' --task "任务" --focus false
```

- 不查找当前终端所在 space，也不回退到当前选中 space。
- 显式目标与返回的 space 不一致时报错，不把会话留在错误位置。
- 默认 `--focus false`；传 `--focus` 时改为 `true`。
- 创建后用 `hc get <terminal>` 轮询 `first_message.sent`、`turn` 和屏幕内容确认送达。
- 结果附带 `wait`：`hc wait <terminal> --json --timeout 180`；`poll`：`hc get <terminal> --json`。
- `first_message.sent=false` 通常意味着信任提示、登录或启动失败；保留屏幕尾部，不要盲目重发。

### rex

默认新建 session：

```sh
rex new "<agent> · <name>" --cwd <cwd> --interactive --keep-open --json -- pi "任务"
```

只有显式传入 `--option session=<name|id>` 时，才在现有 session 中新建 block：

```sh
rex run --keep-open --interactive --focus=false -s <session> -c <cwd> \
  --label "<agent> · <name>" -- pi "任务"
```

- `rex` 不在 `PATH` 时，按 `--option bin=...`、`REX_BIN`、已知的 `Rex Server.app/Contents/MacOS/rex` 顺序查找。
- 新建失败不会退回 `rex run`，避免悄悄进入现有 session。
- 新建结果从 JSON 的 `session_id` 和 `initial_windows[0].block_ids[0]` 读取；缺失时用 `session.list_blocks` 再查一次，仍取不到就标记“未确认”。
- 报 “Rex.app is not accepting actions” 时，在 Rex 设置 → General 打开 Remote Control。
- 创建后用 `rex capture -b <block> --trim` 轮询屏幕，出现任务片段才标记送达；无法确认时标记“未确认”。
- 没有 turn 级等待：`rex wait` 只等进程退出，不能用来判断 agent 一轮完成，所以结果的 `wait` 为空。
- 结果附带 `poll`：`rex api call -s <session> com.superlogical.terminal.program_status '{"block_id":"<block>"}'`；返回空记录表示 agent 未报告状态。

### hc

```sh
hc run --bg --outlive-parent --no-notify --name <name> --cwd <cwd> pi "任务"
hc attach <name>
```

- 不在可见终端中新增标签页；把进入命令交给用户。
- 每次新建终端，不复用同名或现有终端；同名时报“会话名已被占用”，不自动 attach 或结束旧会话。
- 结果附带 `wait`：`hc wait <name> --json --timeout 180`；`poll`：`hc get <name> --json`。
- 用 `hc get <name>` 和 `hc read --lines 0 <name>` 轮询送达状态。
- `hc` 不可用时不会启动隐藏会话。

### plain

只返回：

```sh
cd <cwd> && pi '任务'
```

不执行命令，由用户决定是否运行。

## 新增后端

1. 在 `backends/` 新建模块，实现 `Provider` 协议：
   - `name`：唯一名称；
   - `capabilities`：如 `visible`、`attachable`、`persistent`、`command`；
   - `option_keys`：本后端接受的 `--option` key；
   - `detect(env, which)`：可用时返回优先级，不可用时返回 `None`；
   - `open(request, dry_run)`：返回 `SessionResult`，标明 `placement` 是 `new` 还是 `existing`；失败抛 `LaunchError`。
2. 在 `backends/__init__.py` 注册。
3. 在本文件补充后端行为、选项和等价命令。
4. 在 `tests/test_backends.py` 增加命令构造和结果解析测试；在 `tests/test_open_session_core.py` 用假后端证明核心无需修改。

技能定义文件（`SKILL.md`、`agents/openai.yaml`、`references/`、`docs/`）不得出现具体代理或后端名称；代理预设、后端名称只允许出现在实现层和测试中。