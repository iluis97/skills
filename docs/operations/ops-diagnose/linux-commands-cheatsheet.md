# Linux 生产排查命令速查

适用于 Linux/Bash。每组命令按排查需要选用。把 `<...>` 换成实际值，保留路径两侧的引号。先从故障路径开始搜索或统计，再逐步扩大范围。

## 1. 文件内容查找

### 匹配关键词与查看上下文

```bash
# 查配置项原文并显示行号。-F 让点号按原字符匹配
rg -nF -- 'server.port' app.conf

# 按字段边界查等号左侧的配置名，允许空白
rg -n '^\s*server\.port\s*=' app.conf

# 忽略大小写，error 或 warn 任一个出现就命中
rg -ni -e 'error' -e 'warn' app.log

# 单行内先出现 user 再出现 password，忽略大小写
rg -ni 'user.*password' .env
# .env 可能含凭据。只判断是否匹配时用 -q，不输出命中行
# 退出状态 0 为有匹配，1 为无匹配，2 为出错
rg -qi 'user.*password' .env

# 同一行含两个词，顺序不限，保留原始文件行号
rg -niF -- 'timeout' app.log | rg -iF -- 'upstream'

# 查看错误前 3 行、后 8 行
rg -n -B 3 -A 8 -F -- 'request failed' app.log
```

### 缩小范围与汇总命中

```bash
# 先列出命中文件，再选定文件查看
rg -lF -- 'request-id=abc123' ./logs

# 统计每份日志的命中行数，默认省略零命中的文件
rg -cF -- 'request failed' ./logs

# 每个文件最多看 5 条命中
rg -nm 5 -F -- 'request failed' ./logs

# 只搜 .conf，排除 vendor 下的文件
rg -nF -g '*.conf' -g '!**/vendor/**' -- 'timeout' '<config-dir>'

# 包含隐藏和被忽略的文件，仍排除 .git
# rg 默认过滤隐藏项、被忽略项和检测到的二进制文件
rg -n --hidden --no-ignore -g '!**/.git/**' -F -- 'timeout' '<config-dir>'

# 没有 rg 时用 grep 递归搜 .conf
grep -rnF --include='*.conf' --exclude-dir='.git' -- 'timeout' '<config-dir>'

# 直接搜索轮转后的 gzip 日志
zgrep -nF -- 'request-id=abc123' app.log.1.gz
```

## 2. 压缩与解压

### 识别格式、查看成员与校验

```bash
# 后缀不清楚时确认文件类型
file -- '<archive>'

# 列出 tar 成员路径，GNU tar 也可用相同写法查看 .tar
tar -tf '<archive.tar.gz>'

# 列出 ZIP 成员及解压后大小
unzip -l '<archive.zip>'

# 测试 gzip 压缩流。退出状态 0 表示通过，也适用于单文件 .gz
gzip -t -- '<archive.tar.gz>'

# 验证 ZIP 成员是否能解压以及 CRC 是否匹配
unzip -t '<archive.zip>'

# 查看单个文本成员，不写入磁盘。成员名以列表为准，输出可接 rg
tar -xOf '<archive.tar.gz>' -- './conf/app.conf'
```

### 打包与压缩

```bash
# 收集整个目录，成员路径从源目录根开始
# 归档使用源目录外的新文件名，tar -c 会改写同名归档
tar -czf '<new-archive.tar.gz>' -C '<source-dir>' .

# 生成 ZIP。使用源目录外的绝对路径，zip 可能更新已有的同名包
(cd -- '<source-dir>' && zip -r '<absolute-new-archive.zip>' .)

# 压缩单个文件并保留源文件。目标已存在时报错
(set -o noclobber; gzip -c -- '<file>' > '<new-file.gz>')
```

### 解压与按需提取

解压大包前，先用下节的 `df -h` 检查目标文件系统的剩余容量。

```bash
# 解压到新目录，按格式选一条。父目录须已存在，目标目录已存在时停止
mkdir -- '<new-dir>' && tar -xf '<archive.tar.gz>' -C '<new-dir>'
mkdir -- '<new-dir>' && unzip -n '<archive.zip>' -d '<new-dir>'

# 只提取一个成员，减小落盘量。使用各自成员列表中的完整路径
mkdir -- '<new-dir>' && tar -xf '<archive.tar.gz>' -C '<new-dir>' -- './conf/app.conf'
mkdir -- '<new-dir>' && unzip -n '<archive.zip>' 'conf/app.conf' -d '<new-dir>'

# 解压单个 .gz，保留压缩文件。目标已存在时报错
(set -o noclobber; gzip -dc -- '<file.gz>' > '<new-file>')
```

## 3. 磁盘占用

### 确认挂载点和剩余空间

```bash
# 应用报磁盘满时，传应用实际写入的路径。看 Avail、Use% 和挂载点
df -h -- '<app-dir>'

# 有剩余容量却创建不了文件时，查看 IUse% 和 IFree，判断 inode 是否耗尽
df -i -- '<app-dir>'
```

### 定位占用来源

`df` 统计整个文件系统。`du` 要遍历可访问的文件和目录，生产高峰先缩小到可能出问题的目录。

```bash
# 汇总指定目录的实际占用，跳过其他文件系统
du -shx -- '<dir>'

# 列出占用最大的 10 项，包含起始目录本身。从较大的子目录继续往下查
du -xhd 1 -- '<dir>' | sort -hr | head -n 10

# 在同一文件系统找大于 1 GiB 的文件，按字节数取前 20 项
find '<dir>' -xdev -type f -size +1073741824c -printf '%s\t%p\n' | sort -nr | head -n 20

# 盘满但目录合计偏小，查已删除、仍被进程打开的文件
# 看 PID、SIZE/OFF 和路径，完整结果可能需要相应权限
lsof +L1
```

## 4. CPU 占用

### 看整机与各逻辑核

```bash
# 看整机和进程 CPU。按 P 按 CPU 排序，按 1 展开各逻辑核，至少观察几轮
top

# 每秒采样一次，共 5 次。看各核的 %usr、%sys 和 %idle
mpstat -P ALL 1 5
```

### 定位高 CPU 的进程与线程

```bash
# 看 CPU 排名前 10 的进程。ps 的 %CPU 是进程存活期间的平均值
ps -eo pid,comm,pcpu,etime --sort=-pcpu | head -n 11

# 每秒采样一次，共 5 次。分别看所有进程或指定进程
pidstat -u 1 5
pidstat -u -p '<pid>' 1 5

# 找指定进程内占 CPU 的线程。按 P 排序，此时 PID 列显示线程 ID
top -H -p '<pid>'
```

`pidstat` 和 `mpstat` 来自 `sysstat`。`top` 里进程 CPU 超过 `100%` 可能是多个线程同时使用多个逻辑核。整机负载高时，如果 `%idle` 仍高且 `%iowait` 升高，可继续排查 I/O 等待。

## 5. Vim 查看与编辑

### 从 Shell 打开文件

```bash
# 只读打开配置，或按搜索结果直接跳到第 120 行
vim -R -- '<file>'
vim -R +120 -- '<file>'
```

### 在 Vim 内定位与搜索

先按 `Esc` 回到普通模式。以 `:`、`/` 或 `?` 开头的命令输入后按回车，其余直接按键。

```bash
# 显示行号，跳到第 120 行、文件开头或末尾
:set number
:120
gg
G

# 向下或向上搜索，沿原方向继续或反向继续
/timeout
?timeout
n
N

# 按原文搜含点号的配置名，或清除搜索高亮
/\Vserver.port
:nohlsearch
```

### 在 Vim 内编辑和保存

```bash
# 分别从光标前、光标后或下方新行开始输入。输入完按 Esc
i
a
o

# 分别复制当前行、删除当前行、粘贴到当前行下方
yy
dd
p

# 下面每组在普通模式依次连按，无需回车
# 复制当前行到下方、下移当前行、复制 3 行到当前行上方
yyp
ddp
3yyP
# ddp 适用于当前行下方还有一行时

# 从光标右侧的等号替换到行尾，输入 =新值 后按 Esc
f=C

# 跳到行尾并开始追加，输入后按 Esc
$a

# 撤销、重做（Ctrl-r 表示按住 Ctrl 再按 r）
u
Ctrl-r

# 逐处确认替换，按 y 确认、n 跳过、q 停止
:%s/old/new/gc

```
