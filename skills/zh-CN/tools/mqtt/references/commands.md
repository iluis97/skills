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

不指定 `--config` 时使用 `$AGENT_DATA_HOME/config/mqtt/config.yaml`（默认 `~/agent-data`）。`--config` 和 `--log-file` 必须放在子命令之前；日志为追加式 JSONL，默认不写。使用 `config set-env NAME --tls --ca-file PATH` 启用 TLS 和指定 CA；不指定 CA 时使用系统证书。`--no-tls` 可关闭 TLS，存在 CA 配置时须先从 YAML 删除 `ca_file`。`--retain` 和 `--no-retain` 分别启用和关闭保留消息。

发布命令的 `--env`、`--host`、`--port`、`--topic`、`--qos` 和 `--retain`/`--no-retain` 可临时覆盖已保存的值，`--timeout` 控制等待发布完成的秒数，默认 10 秒。订阅用 `--source` 复用已保存的环境、主题和 QoS，也可用 `--topic` 直接指定一个或多个过滤器并覆盖 source；`--count` 或 `--duration` 控制退出；默认文本输出，`--format jsonl` 便于管道处理。relay 的 `--topic` 可覆盖 source 配置并重复传入；`--dest-topic`、`--dest-qos`、`--dest-retain` 覆盖 target 配置。一次 relay 只执行一条路由，多个 source/target 组合分别启动进程。

配置可直接编辑；完整示例见 [config.example.yaml](../assets/config.example.yaml)，复制到默认路径或 `--config` 指定的位置即可，把示例中的 `CHANGE_ME` 替换为实际密码。顶层为 `version: 1`，下分 `environments`、`recipients`、`sources`、`targets`；`source` 同时供 `subscribe` 和 `relay` 使用。

旧版单个 `source.topic` 仍可读取，命令更新时会转成 `topics` 列表。密码写入 `broker.password`；命令行不设置密码，手工编辑配置即可。配置文件放在仓库外，目录权限 `700`、文件权限 `600`，不要提交或分享带真实密码的配置；共享时只给示例模板，让对方填自己的密码。配置文件被命令更新时会重新序列化，YAML 注释和原有排版不会保留；其他配置字段会保留。MQTT 通过主题路由，接收方须订阅对应主题。TLS 校验证书和主机名；以 IP 连接时，证书也必须包含对应 IP。
