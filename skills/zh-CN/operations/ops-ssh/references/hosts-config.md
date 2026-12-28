# 昵称配置

用于昵称连接与昵称管理；配置仅供 ops-ssh 使用，不修改 OpenSSH 配置。

## 位置与结构

配置位于 `$AGENT_DATA_HOME/config/ops-ssh/config.yaml`，默认 `~/agent-data`；Windows 默认 `%USERPROFILE%\agent-data\config\ops-ssh\config.yaml`。WSL 和 Git Bash 使用各自环境的主目录；显式设置 `AGENT_DATA_HOME` 时以该路径为准。

```yaml
version: 1
hosts:
  dev-01:
    host: 192.0.2.10
    user: deploy
    port: 22
    identity_file: ~/.ssh/id_ed25519
```

昵称和字段格式以校验脚本为准。修改或使用昵称配置前运行：

```bash
python3 scripts/validate_hosts.py [--config <配置文件>]
```

脚本依赖见 `scripts/requirements.txt`；缺少 PyYAML 时在技能包目录运行 `python3 -m pip install -r scripts/requirements.txt`。POSIX 系统同时检查配置目录与文件权限。

## 解析与写入

- 先按完整名称精确匹配昵称，包括带点的名称。命中后传实际 host，不传昵称。用户明确指定的字段优先于昵称字段，显式地址与昵称地址冲突时列出两个目标并确认。昵称未写端口时仍传 22。
- 未命中时，明确的主机名或带点域名按地址处理。单段名称含义不明时只确认目标类型，不主动询问是否保存。用户明确指定 OpenSSH 别名时保留别名解析。
- 配置不存在、不完整、无效或不可读时报告路径和原因，不猜测或静默改值；用户同时提供完整地址与用户名时可直接连接。未知字段读取时忽略、编辑时保留；报告目标时展示昵称解析结果。
- 新增前补齐昵称、host 和 user；覆盖已有昵称前展示现有目标，未明确授权覆盖时确认；删除只作用于用户明确指定的昵称。只修改目标条目，保留其他字段、注释和排版；首次创建时建立目录。
- 不保存密码、口令、token 或私钥内容；保存配置不代表连通性验证；写入失败如实报告。
