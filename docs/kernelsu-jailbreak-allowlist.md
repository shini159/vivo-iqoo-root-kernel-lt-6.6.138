# KernelSU 越狱模式（late-load）下的 root 授权：su、allowlist 与常见坑

> 实测环境：iQOO Neo10 Pro+（vivo V2463A / PD2463），Android 16 / OriginOS 6，
> 内核 `6.6.89-android15-8-g1f71897ac249-abogki467805059-4k`，
> KernelSU 管理器 v3.3.2（`me.weishu.kernelsu`），DirtyFrag v1.19 加载 LKM 进入「越狱模式」。

## 1. 越狱模式下 su 是怎么工作的

- KernelSU 以 LKM（late-load）方式加载后，管理器主页显示 **工作中 [越狱模式]**。
- 此时系统里**没有 `/system/bin/su` 文件**：
  `ls /system/bin/su` → `No such file or directory`，`adb shell su` → `su: inaccessible or not found`。
- `su` 靠内核的 sucompat hook：进程 `execve("su")`（或 `/system/bin/su`）被内核拦截 → 转到 `ksud` →
  查 allowlist（**按 uid 匹配**）→ 命中才提权到 `uid=0`、`context=u:r:ksu:s0`。
- 所以**只有 allowlist 里的 uid 能拿到 root**。没授权的 App 调 `su` 直接被拒，
  Java 侧报 `Cannot run program "su": error=13, Permission denied`（EACCES），**不会弹授权窗**。
- `adb shell`（uid 2000）不在白名单：即使自己写 C 程序直接 `execv("/system/bin/su")` 也只会得到 ENOENT。
- KernelSU 设置里的「ADB Root」开关在 vivo 生产版**无效**：
  `adb root` → `adbd cannot run as root in production builds`，`adb shell id` 仍是 uid=2000。

## 2. allowlist 文件格式（`/data/adb/ksu/.allowlist`）

- 头部 8 字节：magic `0x7f4b5355`（`USK\x7f`，小端）+ `version` u32（= 4）
- 之后是 N 条**定长 784 字节**的记录（`struct app_profile`，KSU_APP_PROFILE_VER = 4）
- 记录内字段偏移（相对记录起始，小端）：

| 偏移 | 大小 | 字段 | 说明 |
|---|---|---|---|
| 0 | 4 | `version` | = 4 |
| 4 | 256 | `key` | 包名，NUL 填充 |
| 260 | 4 | `curr_uid` | **内核按这个 uid 匹配** |
| 264 | 1 | `allow_su` | 1 = 授权 |
| 272 | 1 | `use_default` | 1 = 使用默认 root profile |
| 536 | 4 | `root_profile.uid` | 0 |
| 540 | 4 | `root_profile.gid` | 0 |
| 544 | 4 | `groups_count` | 0 |
| 548 | 128 | `groups[32]` | 全 0 |
| 680 | 24 | `capabilities` | 全 0 |
| 704 | 64 | `selinux_domain` | `u:r:ksu:s0` |
| 768 | 4 | `namespaces` | 0 |
| 776 | 8 | `flags` | 1（`FLAG_KSU_NO_NEW_PRIVS`） |

第 i 条记录的 `curr_uid` 在文件里的偏移 = `8 + i * 784 + 260`。

## 3. 典型坑：重装 App 后拿不到 root

**现象**：之前有 root 的 App（比如自己编译的工具），卸载重装后 `su` 报 EACCES；
KernelSU 管理器「超级用户」里该 App 仍显示 **ROOT**。

**原因**：重装后 Android 分配了新的 appId（实测 10394 → 10397），allowlist 记录里的 `curr_uid`
还是旧值，内核按 uid 匹配不上。管理器页面显示的 `UID 10394` 来自记录本身，所以看起来“已授权”；
在管理器里把「超级用户」开关关掉再打开，**不会刷新 uid**。

**修复**（改 `curr_uid` 后重启重新加载内核模块）：

- 方法 A（有 root shell 时）：
  ```bash
  # 第 i 条记录偏移 = 8 + i*784 + 260
  su -c 'printf "\x9D\x28\x00\x00" | dd of=/data/adb/ksu/.allowlist bs=1 seek=268 conv=notrunc'
  # 0x289D = 10397，小端 4 字节；seek = 8 + i*784 + 260
  ```
- 方法 B（没有 root shell、但管理器还能给别的 App 授权）：用 allowlist 里已授权的文件管理器
  （如 MT 管理器 `bin.mt.plus`）把 `/data/adb/ksu/.allowlist` 复制到 `/sdcard` → 在电脑上十六进制改
  `curr_uid` → 复制回 `/data/adb/ksu/` 覆盖 → **重启** → 重跑 DirtyFrag 提权 → 生效。

**要点**：

- 改完必须重启（或重新加载内核模块）才生效，内核内存里的 allowlist 不会热更新。
- 卸载重装若签名不同会 `INSTALL_FAILED_UPDATE_INCOMPATIBLE`，需先 `adb uninstall` 再装。
- 每次卸载重装 uid 都会变，需要重做一次白名单。

## 4. 排查命令

```bash
adb shell "ls -la /system/bin/su"                  # 越狱模式下不存在，正常
adb shell "su -c id"                               # shell 不可用，正常
adb shell "dumpsys package <pkg> | grep -m1 appId" # 当前 uid
adb shell "cat /proc/modules | grep kernelsu"      # 内核模块是否已加载
adb shell "cat /proc/uptime"                       # 判断是硬重启还是未重启
```

App 拿到 root 的验证：App 内执行 `su -c id` 输出
`uid=0(root) gid=0(root) ... context=u:r:ksu:s0`。

## 5. DirtyFrag 行为备注

- 「开始提权」→「确认提权」后：有时**直接**进入越狱模式（不重启，uptime 继续涨）；
  有时会**重启一次**（重启后 root 消失，需再跑一遍）。
- 提权失败后按钮会变成灰的「请重启」；重启手机后按钮恢复「开始提权」。
- 每次重启后 vivo 都会重新要求「允许 USB 调试」。
- 成功进入越狱模式后，日志 `/sdcard/Download/dirtyfrag_log.txt` 依次是：
  `SETUP → PATCHING → INIT（kernel module: launching bootstrap / starting SU daemon）→ CLEANUP`。
