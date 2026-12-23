# SSH 命令参考

最小依赖是本机 OpenSSH。命令在远端默认 Shell 中执行，退出码由本地 Shell 原样返回。执行工具支持超时时为整次调用设置超时；不支持时，POSIX 本地 Shell 可用 `timeout 60s ssh ...` 包装命令。超时后远程结果未确认，变更操作先核实状态。

## 执行与连接检查

PowerShell：

```powershell
ssh -T -n -p 22 -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes -o ForwardAgent=no -o ForwardX11=no -o ControlMaster=no deploy@192.0.2.10 "hostname"
exit $LASTEXITCODE
```

POSIX：

```sh
ssh -T -n -p 22 -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes -o ForwardAgent=no -o ForwardX11=no -o ControlMaster=no deploy@192.0.2.10 'hostname'
```

固定项限制连接重试、禁用本地命令和转发、接受新主机密钥并拒绝已变化密钥；执行命令前不精简。直连地址保留 `user@host`。用户明确指定 OpenSSH 别名时省略 `HostName` 覆盖和显式 `user`、`port`，由别名解析。指定密钥时加 `-i` 和本机路径。

仅检查连接时替换远端命令。POSIX 远端：

```sh
printf 'SSH_OK\n' && hostname && whoami
```

Windows cmd 远端：

```bat
echo SSH_OK&& hostname && whoami
```

Windows PowerShell 远端：

```powershell
Write-Output SSH_OK; hostname; if ($LASTEXITCODE) { exit $LASTEXITCODE }; whoami; exit $LASTEXITCODE
```

退出码为零且标准输出包含独立的 `SSH_OK` 行才报告连接成功。`SSH_OK` 由远端命令输出，不作为连接层的特殊标记。

## 引用与长命令

先用本地 Shell 的强引用（POSIX 单引号、PowerShell 单引号）传递远端命令，再按远端 Shell 的引用规则调整命令内部。PowerShell 引用路径或包含单引号的命令时，将内部单引号写成两个单引号。

长命令可保留多行，但整条命令仍作为一个 SSH 参数传递。本地 PowerShell 用反引号续行并保持远端换行；本地 POSIX 用引号跨行，必要时在远端命令中使用换行或 `&&`。

## 一条命令安装公钥

以下模板由用户在自己的终端执行，适用于 POSIX 远程账号；地址、用户名、端口和公钥路径按实际值替换，OpenSSH 别名省略 HostName 覆盖。安装命令不加 `-n`，SSH 需要从标准输入读取公钥。

POSIX shell，存在 `ssh-copy-id` 时：

```sh
host=192.0.2.10 user=deploy port=22 key="$HOME/.ssh/id_ed25519.pub"
ssh-copy-id -i "$key" -p "$port" -o "HostName=$host" "$user@$host"
```

没有 `ssh-copy-id` 时：

```sh
host=192.0.2.10 user=deploy port=22 key="$HOME/.ssh/id_ed25519.pub"
ssh -T -p "$port" -o "HostName=$host" "$user@$host" "mkdir -p ~/.ssh && chmod 700 ~/.ssh && printf '\n' >> ~/.ssh/authorized_keys && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys" < "$key"
```

PowerShell：

```powershell
$serverIp='192.0.2.10'; $sshUser='deploy'; $sshPort=22; $key="$env:USERPROFILE\.ssh\id_ed25519.pub"
Get-Content $key -Raw | ssh -T -p $sshPort -o "HostName=$serverIp" "$sshUser@$serverIp" "mkdir -p ~/.ssh && chmod 700 ~/.ssh && printf '\n' >> ~/.ssh/authorized_keys && tr -d '\r' >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

远端追加前先写入换行，确保原文件即使没有末尾换行也能保持公钥行边界；保留现有条目，追加命令不去重。PowerShell 管道传入的内容带 CR，远端先 `tr -d '\r'` 去掉再追加；PowerShell 没有 `<` 输入重定向，不照搬 POSIX 写法。使用 `ssh-copy-id` 时注意已安装且带限制的公钥，不使用强制选项追加无限制副本。
