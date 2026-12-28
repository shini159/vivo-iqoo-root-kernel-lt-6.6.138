# vivo X80 Pro 免解锁临时 Root（DirtyFrag + KernelSU 越狱模式）

> 适用：vivo X80 Pro（V2185A / PD2185），Android 15，版本 `PD2185_A_15.3.20.1.W10`，内核 `5.10.233-gki-g5606135810b5`。
> 其他机型/版本需要改 ko 的 vermagic，见文末「适配其他机型」。

## 原理一句话

用 DirtyFrag（CVE-2026-43284，xfrm-ESP 页缓存写入）在不解锁 Bootloader 的情况下加载 `dfroot.ko` → 关 SELinux → 以 root 启动 `ksud late-load` → 加载 KernelSU 内核模块（越狱模式）。**重启即失效**。

## 文件

| 文件 | 说明 |
|---|---|
| `DirtyFrag-v1.19-vivo.apk` | 修改并重签的 DirtyFrag v1.19（自签证书，不能覆盖官方版，需先卸载官方版） |
| `x.sh` | 放到 `/data/local/tmp/x.sh` 的 root 脚本：设 PATH、清标记与互斥、以 init 上下文启动 bootstrap |
| `modinfo` | 放到 `/data/local/tmp/modinfo` 的伪造 modinfo，让 ksud 识别 KMI 为 `android12-5.10` |
| `dfroot-android12-5.10.ko` | 仅作参考：改过 vermagic 的 ko 原始文件（已内嵌进 APK） |
| `build_signed_apk.py` | 重新打包+自签 APK 的脚本（适配新内核版本时用） |

## 对 APK 做了哪些修改（相对上游 mitschud/DirtyFrag v1.19）

1. `lib/arm64-v8a/libdfroot.so` 内嵌的 `dfroot-android12-5.10.ko`：
   - `vermagic` 由 `5.10.252-dirty … aarch64` 改为 `5.10.233-gki-g5606135810b5 SMP preempt mod_unload modversions vivo aarch64`（vivo 内核的 arch magic 多一个 `vivo`）。
   - ko 里的 UMH 命令字符串改为 `exec /system/bin/sh /data/local/tmp/x.sh`。
2. 用自签 RSA2048 证书按 APK Signature Scheme v2 重签（脚本 `build_signed_apk.py`）。
上游源码：https://github.com/mitschud/DirtyFrag （GPL-2.0-only）。

## 步骤

前置：电脑装好 adb；手机开启开发者选项 + USB 调试；手机已装 KernelSU 管理器 **v3.3.2**（官方 GitHub Releases：`https://github.com/tiann/KernelSU/releases`，下载 `KernelSU_v3.3.2_32767-release.apk`）。

```bash
# 1. 卸载官方版 DirtyFrag（如已安装），再装修补版
adb uninstall df.root
adb install -r DirtyFrag-v1.19-vivo.apk

# 2. 推送脚本
adb push x.sh /data/local/tmp/x.sh
adb push modinfo /data/local/tmp/modinfo
adb shell chmod 755 /data/local/tmp/x.sh /data/local/tmp/modinfo
```

3. 打开 **DirtyFrag**：
   - 首次会弹「读取已安装应用列表」→ 允许
   - Root 管理器 → 选 **KernelSU (me.weishu.kernelsu)**
   - 点「开始提权」→ 按钮变「确认提权」→ 再点一次
   - 等 5–10 秒，出现「已提权 / 已验证」
4. 打开 **KernelSU 管理器**，显示「工作中 [越狱模式]」即成功；在「超级用户」页给需要的 App 授权。

**以后每次重启**：直接打开 DirtyFrag 重复第 3 步即可（`x.sh` 会自动清 `/dev/df` 和 `/dev/dfm*`，同一开机内也能重跑）。
若提示「提权失败 / 请重启」：重启后再试。

## 注意事项

- 临时 root：重启后内核模块、SELinux 宽容模式全部消失。
- 期间 SELinux 为 Permissive，系统防护减弱；银行/支付类 App 可能检测到 root 并拒绝运行。
- 系统 OTA 可能修复漏洞导致失效；建议关自动更新。
- 仅用于你自己拥有的设备；变砖、数据丢失、账号风险自负。
- DirtyFrag 是三星向工具，其他机型兼容性不保证。

## 适配其他机型 / 新内核版本

1. 取目标机真实 vermagic：`adb shell dmesg | grep "version magic"`，或 `adb shell modinfo /vendor/lib/modules/xxx.ko | grep vermagic`。
2. 若内核仍是 5.10 GKI 且 android12 层，改 `libdfroot.so` 里内嵌 ko 的 vermagic 字符串为新值（长度不超过 111 字节即可，`build_signed_apk.py` 同目录有原始 `libdfroot.patched.so` 的生成方式见下），重跑 `build_signed_apk.py` 重签。
3. 若 `uname -r` 和 vendor 模块 vermagic 里都没有 `androidNN` 标识（vivo 常见），ksud 会报 `Failed to detect current KMI version`，用 `modinfo` 伪造 KMI（改 `android12-5.10` 为目标 KMI）。
4. 若 ko 能加载但 ksud 无日志：确认 `x.sh` 里用子 shell 设 `u:r:init:s0` 再 exec bootstrap。
