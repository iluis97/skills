# SSH 命令参考

用于构造连接、执行和公钥安装命令。每个代码块第一行是参数，只改第一行的值，其余行原样粘贴即可运行。示例中的 IP 是占位地址，用户名没有默认值，端口默认 `22`，都换成用户确认后的实际值。示例使用 OpenSSH；POSIX 模板适用于 sh、bash、zsh、WSL 和 Git Bash，Windows 用 PowerShell 模板。

## 参数与远端命令

| 参数 | 含义 |
|---|---|
| `host` / `$serverIp` | 服务器地址 |
| `user` / `$sshUser` | 已确认的用户名 |
| `port` / `$sshPort` | SSH 端口，默认 `22` |
| `cmd` / `$remoteCmd` | 远端命令，按下表取值 |

| 远端 Shell | 最小连接检查命令 |
|---|---|
| POSIX shell | `printf "SSH_OK\n" && hostname && whoami` |
| Windows cmd | `echo SSH_OK && hostname && whoami` |
| Windows PowerShell | `Write-Output SSH_OK; hostname; whoami` |

执行其他操作时把 `cmd` 换成已授权的远端命令。POSIX 模板的 `cmd` 用单引号包住；命令本身含单引号时改用双引号，并转义其中的 `$`、反引号和反斜杠。

## 连接与执行

POSIX shell：

```sh
host=192.0.2.10 user=deploy port=22 cmd='printf "SSH_OK\n" && hostname && whoami'
ssh -T -n -p "$port" -o "HostName=$host" -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes "$user@$host" "$cmd"
echo "ssh_exit=$?"
```

PowerShell：

```powershell
$serverIp='192.0.2.10'; $sshUser='deploy'; $sshPort=22; $remoteCmd='Write-Output SSH_OK; hostname; whoami'
ssh -T -n -p $sshPort -o "HostName=$serverIp" -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes "$sshUser@$serverIp" $remoteCmd
"ssh_exit=$LASTEXITCODE"
```

固定项限制超时与重试、禁用本地命令和转发、接受新主机密钥，不因模板精简删去。网络、主机密钥或认证错误属于连接失败；远端命令已执行但返回非零时按操作失败或该命令的约定解释。用户指定密钥时在 ssh 行加 `-i` 和按当前 Shell 路径语法引用的密钥路径；不假设 Windows 路径可直接用于 WSL，也不假设 POSIX 路径可直接用于 PowerShell。

## JavaScript 调用

通过 JavaScript 调用执行工具时使用；用 `String.raw` 保留命令中的反斜杠，模板内的反引号和 `${...}` 按 JavaScript 语法处理。执行前检查命令字符串符合执行工具、本地 Shell 和远端 Shell 的语法要求。

```javascript
const host = '192.0.2.10', user = 'deploy', port = 22, remoteCmd = String.raw`printf "SSH_OK\n" && hostname && whoami`;
await tools.exec_command({ cmd: `ssh -T -n -p ${port} -o HostName=${host} -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes ${user}@${host} '${remoteCmd}'` });
```

## 一条命令安装公钥

以下模板由用户在自己的终端执行，适用于 POSIX 远程账号；公钥路径按本机实际位置改。安装命令不加 `-n`，SSH 需要从标准输入读取公钥。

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

远端追加前先写入换行，确保原文件即使没有末尾换行也能保持公钥行边界；保留现有条目，追加命令不去重。PowerShell 管道传入的内容带 CR，远端先 `tr -d '\r'` 去掉再追加；PowerShell 没有 `<` 输入重定向，不照搬 POSIX 写法。使用 `ssh-copy-id` 时注意已安装且带限制的公钥，不使用强制选项追加无限制副本。`ssh-keygen` 用于交互式创建密钥对；`Get-Content`、`type` 或 `cat` 只读取已有公钥；已有密钥优先复用，不读取私钥。
