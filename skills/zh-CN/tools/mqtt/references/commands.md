# MQTT 命令说明

以下命令以本技能包为当前目录，使用 Python 3.9 及以上版本：

```bash
python -m pip install -r scripts/requirements.txt
python scripts/mqtt.py --config mqtt.yaml config set-env test --host 192.168.1.20 --port 1883 --username test --qos 1
python scripts/mqtt.py --config mqtt.yaml config set-env prod --host mqtt-prod.example.com --port 1883 --username prod --tls --qos 1
python scripts/mqtt.py --config mqtt.yaml config set-recipient test-device --environment test --topic devices/test/messages --ip 192.168.1.101
python scripts/mqtt.py --config mqtt.yaml config set-source test-source --environment test --topic 'devices/+/state' --topic 'devices/+/event' --qos 1
python scripts/mqtt.py --config mqtt.yaml config set-target test-target --environment test --topic 'mirror/devices/#' --qos 1
python scripts/mqtt.py --config mqtt.yaml config list
python scripts/mqtt.py --config mqtt.yaml config show source test-source
python scripts/mqtt.py --config mqtt.yaml publish --recipient test-device --message 'hello'
python scripts/mqtt.py --config mqtt.yaml publish --recipient test-device --file payload.json
python scripts/mqtt.py --config mqtt.yaml publish --host 192.168.1.30 --topic devices/test/messages --message 'hello'
python scripts/mqtt.py --config mqtt.yaml subscribe --source test-source --count 3 --format jsonl
python scripts/mqtt.py --config mqtt.yaml subscribe --host 192.168.1.30 --topic 'devices/+/state' --count 3 --format jsonl
python scripts/mqtt.py --config mqtt.yaml relay --source test-source --target test-target --format jsonl
```

不指定 `--config` 时使用 `$AGENT_DATA_HOME/config/mqtt/config.yaml`（默认 `~/agent-data`）。`--config` 和 `--log-file` 必须放在子命令之前；日志为追加式 JSONL，默认不写。`--timeout` 控制发布等待秒数（默认 10）；`--format`、`--count`、`--duration`、`--dest-*` 等与入口约束一致。

## 配置命令

环境用 `config set-env`，接收方用 `config set-recipient`，订阅 source 用 `config set-source`（subscribe/relay 共用），relay 目标用 `config set-target`，用 `config list`/`config show` 查看。参数示例见上方命令。

## 行为细节

- **发布**：指定接收方昵称时使用其环境和主题，也可显式覆盖环境、Broker、端口、主题、QoS 和 retain；直接给 `--host` 和 `--topic` 时不需要 `--env`。
- **订阅**：默认 `--format text`，一条消息两行；`--format jsonl` 每行一个 JSON，字段为 `time/topic/qos/retain/bytes/encoding/payload`。
- **转发**：可用 `--source NAME` 和 `--target NAME` 引用配置，也可用 `--source-host`、`--topic`、`--dest-host` 等直连；source 收到消息后按顺序发布到 target，默认 `--format jsonl`，每条转发一行，`--log-payload` 才含载荷。

配置可直接编辑；完整示例见 [config.example.yaml](../assets/config.example.yaml)，复制到目标位置并把 `CHANGE_ME` 替换为实际密码。顶层为 `version: 1`，下分 `environments`、`recipients`、`sources`、`targets`；`source` 同时供 `subscribe` 和 `relay` 使用。旧版单个 `source.topic` 仍可读取，更新时转成 `topics` 列表。配置文件被命令更新时会重新序列化，YAML 注释和原有排版不会保留，其他字段保留。`config set-env NAME --tls --ca-file PATH` 启用 TLS 并指定 CA（不指定时用系统证书），`--no-tls` 关闭 TLS（存在 CA 配置时须先删 `ca_file`）；`--retain`/`--no-retain` 控制保留消息。TLS 校验证书和主机名，以 IP 连接时证书也必须包含对应 IP。