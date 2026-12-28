# iQOO Neo10 Pro+（vivo V2463A / PD2463）免解锁临时 Root —— DirtyFrag + KernelSU 越狱模式

> 复刻 vivo X80 Pro 的 DirtyFrag 路线，适配到 **vivo V2463A / PD2463（iQOO Neo10 Pro+）**。
> 适用环境：Android 16（OriginOS 6），版本 `PD2463_A_16.1.19.1.W10`，
> 内核 `6.6.89-android15-8-g1f71897ac249-abogki467805059-4k`，Bootloader 锁定。
> **临时 root：重启失效，重启后重跑 DirtyFrag 即可。**

## 原理一句话

DirtyFrag（CVE-2026-43284，xfrm-ESP 页缓存写入）在不解锁 BL 的情况下加载 `dfroot.ko` → 以 init 上下文
启动 bootstrap → 调 KernelSU 的 `ksud late-load` 加载 `android15-6.6_kernelsu.ko`（LKM 越狱模式）。
`dfroot.ko` 负责关 SELinux 并以 root 执行 `/data/user_de/0/df.root/bootstrap`；KernelSU 加载后自行恢复 Enforcing。

上游项目：[mitschud/DirtyFrag](https://github.com/mitschud/DirtyFrag)（GPL-2.0-only，见 `LICENSE`）、
[KernelSU](https://github.com/tiann/KernelSU)。

## 文件

| 文件 | 说明 |
|---|---|
| `DirtyFrag-v1.19-pd2463.apk` | 适配 PD2463 的 DirtyFrag v1.19（改 ko vermagic + 改管理器扫描 + 重签），sha256 `1119f160d7680b290bab0aa41d6068723524a6744e4a4011672c6518e0cec88a` |
| `build.py` | 一键重建脚本：aapt2 编译资源 + javac/d8 编 dex + 替换 libdfroot.so + zipalign + 自签 APK v2 |
| `appsrc/` | 修改后的 DirtyFrag 源码（`MainActivity.scanSuManagers` 增加已知管理器探测；`AndroidManifest.xml` 增加 `<queries>`） |
| `work/build_pd2463.py` | 只改 `libdfroot.so` 内嵌 ko vermagic 的最小补丁脚本 |
| `work/libdfroot-pd2463.so` | 改好 vermagic 的 `libdfroot.so`（`build.py` 直接使用） |
| `work/DirtyFrag-v1.19.apk` | 上游原版 DirtyFrag v1.19（构建输入） |
| `shots/s24.png` | 成功截图：KernelSU 主页「工作中 [越狱模式]」 |

## 相对 X80 Pro 的差异 / 关键点

1. **内核是 6.6（android15-6.6），不是 5.10**：用上游 APK 自带的 `dfroot-android15-6.6.ko`。
2. **vermagic**：原 `6.6.127-4k-g46a034eca005-dirty SMP preempt mod_unload modversions aarch64`
   → 设备实际 `6.6.89-android15-8-g1f71897ac249-abogki467805059-4k SMP preempt mod_unload modversions aarch64`。
   新串（含 NUL）95 字节，正好覆盖 `.modinfo` 里旧 vermagic（74B）+ `name=dfroot\0depends=\0`（21B），
   `.modinfo` 段长 139 不变，`license=`/`description=` 保留，无需改段表。
   6.6 机型的 vermagic 无 `vivo` 标识（从同机型 6.6.57 固件 `boot.img` / `system_dlkm.img` 确认格式为
   `<uname -r> SMP preempt mod_unload modversions aarch64`）。
3. **ksud 不用伪造 KMI**：`uname -r` 含 `android15`，KernelSU 自动解析为 `android15-6.6`，无需 X80 Pro 那套
   `x.sh` 重定向 UMH，直接用 DirtyFrag 原生 bootstrap 流程。
4. **OriginOS 6 / Android 16 限制 `getInstalledApplications()`**：即使授予 `QUERY_ALL_PACKAGES` 并点允许
   「读取已安装应用列表」，应用仍只能枚举到自己（实测 count=1），DirtyFrag 原版选单显示「未找到包含 libksud.so 的应用」。
   修复：manifest 加 `<queries>` 声明管理器包名，`scanSuManagers()` 在枚举后按包名 `getApplicationInfo()` 探测
   （`me.weishu.kernelsu` 等），再从 `nativeLibraryDir` 取 `libksud.so`。
5. **KernelSU 管理器**：用 v3.3.2（`KernelSU_v3.3.2_32767-release.apk`）；手机上原有 v3.3.0 直接覆盖升级。
6. 管理器选择：`me.weishu.kernelsu` → 开始提权 → 确认提权。

## 操作步骤

前置：手机已装 KernelSU v3.3.2 管理器（`me.weishu.kernelsu`），开启 USB 调试。

```bash
# 首次安装（换机/重刷）
adb install -r DirtyFrag-v1.19-pd2463.apk
# vivo 安装拦截页提示「网络链接超时」：勾选「已了解应用的风险检测结果」→「继续安装」

# 每次开机后（重启即失效，重跑即可）
adb shell am start -n df.root/.MainActivity
# 若未选管理器：点「Root 管理器」→ KernelSU（me.weishu.kernelsu）
# 点「开始提权」→ 变「确认提权」再点一次，等 5~10 秒

# 验证
adb shell "cat /proc/modules | grep kernelsu"
```

## 验证结果（2026-12-29，PD2463 实机）

- DirtyFrag 两步确认后 KernelSU 管理器自动拉起，主页：**工作中 [越狱模式]**，LKM，管理器 v3.3.2 (32767-7)，
  内核 `6.6.89-android15-8-g1f71897ac249-abogki467805059-4k`，设备型号 iQOO Neo10 Pro+。
- `cat /proc/modules` → `kernelsu 192512 1 - Live 0x0000000000000000 (O)`。
- SELinux：Enforcing（KernelSU 加载后恢复强制模式）。
- **ADB Root 在 vivo 生产版无效**：KernelSU 设置里打开「ADB Root」后 `adb root` 仍报
  `adbd cannot run as root in production builds`，`adb shell id` 保持 uid=2000（此前版本 README 写的
  “ADB Root 可拿 root shell”不成立，已修正）。root 只对 allowlist 里的 uid 生效。

## 越狱模式下 App 怎么拿 root（allowlist）

- 系统里没有 `/system/bin/su`；App 调 `su` 走内核 sucompat hook，**按 uid 查 `/data/adb/ksu/.allowlist`**，
  命中才给 root（`uid=0`，`context=u:r:ksu:s0`）；没授权直接 EACCES，不弹窗。
- 重装 App 后 appId 会变（实测 10394 → 10397），白名单记录里的 `curr_uid` 还是旧值 → App 拿不到 root，
  但管理器「超级用户」仍显示 ROOT（显示的是记录里的旧 UID，开关关/开不会刷新 uid）。
- 修复：改 `.allowlist` 里对应记录偏移 `260` 的 `curr_uid`（记录 784 字节，第 i 条在 `8 + i*784`），
  重启 → 重跑 DirtyFrag → 生效。
- 完整格式与排查见仓库根 [`docs/kernelsu-jailbreak-allowlist.md`](../../docs/kernelsu-jailbreak-allowlist.md)。

## 重新构建

```bash
export JAVA_HOME=/path/to/jdk17
export ANDROID_SDK=/path/to/android-sdk   # 需 build-tools/34.0.0 与 platforms/android-34
python build.py
```

- `build.py` 会在 `work/sign/` 下自动生成一次性自签 RSA-2048 签名密钥（若不存在）。
  **重新构建出的 APK 签名与仓库里实测的 APK 不同**，安装覆盖前需先卸载旧版；若要与仓库 APK 同签名，请保留原 `work/sign/`。
- 只改 vermagic 的最小脚本：`python work/build_pd2463.py`（需先用 `work/lib/arm64-v8a/libdfroot.so` 与 `work/sign/`）。

## 注意

- 临时 root：重启后内核模块消失，需重跑 DirtyFrag（无需重装、无需重推文件）。
- 系统 OTA 若修复 CVE-2026-43284 或更换内核，需要重新取 vermagic 改 `libdfroot.so` 并重签。
- 仅用于自己拥有的设备。
