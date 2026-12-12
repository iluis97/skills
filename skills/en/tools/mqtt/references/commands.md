# MQTT command reference

The following commands assume this skill package as the current directory and use Python 3.9 or later:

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

Without `--config`, `$AGENT_DATA_HOME/config/mqtt/config.yaml` is used (default `~/agent-data`). `--config` and `--log-file` must be placed before the subcommand; the log is append-only JSONL and is not written by default. Use `config set-env NAME --tls --ca-file PATH` to enable TLS and specify a CA; without a CA, the system certificates are used. `--no-tls` disables TLS, but when a CA configuration exists, you must first delete `ca_file` from the YAML. `--retain` and `--no-retain` enable and disable retained messages respectively.

The publish command's `--env`, `--host`, `--port`, `--topic`, `--qos`, and `--retain`/`--no-retain` can temporarily override saved values; `--timeout` controls how many seconds to wait for the publish to complete, defaulting to 10 seconds. Subscribing with `--source` reuses the saved environment, topics, and QoS, and you can also use `--topic` to directly specify one or more filters and override the source; `--count` or `--duration` controls exit; text output is the default, and `--format jsonl` is convenient for pipeline processing. The relay's `--topic` can override the source configuration and be passed repeatedly; `--dest-topic`, `--dest-qos`, and `--dest-retain` override the target configuration. A single relay executes only one route; start a separate process for each source/target combination.

The configuration can be edited directly; see [config.example.yaml](../assets/config.example.yaml) for a complete example—copy it to the default path or the location specified by `--config`, and replace `CHANGE_ME` in the example with the actual password. The top level is `version: 1`, divided into `environments`, `recipients`, `sources`, and `targets`; `source` is used by both `subscribe` and `relay`.

The legacy single `source.topic` form can still be read, and is converted to a `topics` list when a command updates it. Passwords are written to `broker.password`; passwords cannot be set on the command line—edit the configuration manually. Keep the configuration file outside the repository with directory permissions `700` and file permissions `600`; do not commit or share configurations containing real passwords; when sharing, give only the example template and let the other party fill in their own password. When the configuration file is updated by a command it is re-serialized, so YAML comments and the original layout are not preserved; other configuration fields are preserved. MQTT routes through topics, so the recipient must subscribe to the corresponding topic. TLS verifies the certificate and hostname; when connecting by IP, the certificate must also include the corresponding IP.
