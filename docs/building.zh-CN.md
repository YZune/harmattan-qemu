# 构建与运行

[English](building.md) · [输入来源](sources.zh-CN.md) · [状态](status.zh-CN.md)

原版零售启动/基带载荷有独立的[启动链输入准备步骤](boot-chain.zh-CN.md)，不替代本文的内核直启路径。

## 支持的起点

本构建和运行指南面向 **Apple Silicon 原生 macOS 与 APFS**。实验性的 **Linux x86_64** 路径有独立的[依赖、设计和命令](linux.zh-CN.md)，以及显式 [Godot 原生窗口](linux-native.zh-CN.md)，Linux 用户应使用这些指南；本文其余部分描述 macOS 路径。固定 QEMU 9.1.3 是因为其 OMAP 基础与当前移植匹配，不表示它是最新版本。

独立的[实验性 PR1.3 内核构建](kernel.zh-CN.md)使用 Linux 构建环境，并保留原版 Aegis 实现；不改变默认 SDK 内核，也不代表完整设备服务已就绪。

可以从两条独立路径参与：

1. **源码开发**：主机测试，以及使用公开源码输入构建 QEMU/DGLES。
2. **系统运行**：额外提供历史内核、适配后的 PR1.3 客体主盘，以及链接辅助程序所需的只读客体文件系统。

对于指定的原始 SDK 安装包和 PR1.3 固件，[资源获取与准备指南](guest-inputs.zh-CN.md)提供准确下载位置及本地磁盘准备脚本。源码 DVD 不是启动镜像。没有客体输入时，也可以参与主机测试与源码构建。

## 1. 主机工具

安装 Xcode Command Line Tools，并准备 Python 3.12、Ninja、pkg-config、GLib、Pixman、libslirp、libpng（用于客体诊断截图）和原生 C 编译器。Homebrew 用户可安装缺少的工具：

```sh
brew install python@3.12 ninja pkgconf glib pixman libslirp libpng
export PATH="$(brew --prefix python@3.12)/libexec/bin:$PATH"
```

客体辅助程序还需要支持 ARM 后端及 `ld.lld` 的 LLVM Clang，以及 e2fsprogs 的 `debugfs`。只有 Apple 系统链接器不够。一种安装方式是：

```sh
brew install llvm lld e2fsprogs
export HARMATTAN_ARMEL_CLANG="$(brew --prefix llvm)/bin/clang"
export HARMATTAN_DEBUGFS="$(brew --prefix e2fsprogs)/sbin/debugfs"
export PATH="$(brew --prefix lld)/bin:$PATH"
```

上述命令说明可移植的工具选择方式；原始研究使用 DevEco Studio 附带的 LLVM。`HARMATTAN_ARMEL_CLANG` 也可指向该编译器。更换编译器后，应通过客体辅助程序构建与运行检查，再认定输出已验证。可用 `HARMATTAN_PYTHON`、`HARMATTAN_NINJA`、`HARMATTAN_BUILD_JOBS` 选择 Python、Ninja 和并行度。

```sh
python3 scripts/check-environment.py
python3 -B -m unittest discover -s scripts/harmattan-qemu/tests -p 'test_*.py'
```

## 2. 公开源码输入

将下列文件放入已忽略的 `downloads/tools/`，或使用对应环境变量：

| 输入 | 位置 | 覆盖变量 |
| --- | --- | --- |
| QEMU 9.1.3 发行归档 | `downloads/tools/qemu-9.1.3.tar.xz` | `HARMATTAN_QEMU_TARBALL` |
| PR1.3 DGLES 源码包 | `downloads/tools/gles-libs_1.4.2-3+0m6.tar.gz` | `HARMATTAN_GLES_TARBALL` |

QEMU 来自[官方发行归档](https://download.qemu.org/qemu-9.1.3.tar.xz)。DGLES 包位于 Harmattan PR1.3 源码 DVD 的 `sources/` 目录，也包含在项目 Preview 1 源码包中；[准确源码包下载、成员路径和摘要](linux.zh-CN.md#2-获取固定公共源码)提供可复现的获取方法。[来源说明](sources.zh-CN.md)与 [inputs.json](inputs.json)记录准确摘要。两个构建脚本均在解包前拒绝不匹配归档。

## 3. 原生构建

```sh
# 可选：不接宿主 GLES 的板级/显示构建。
sh scripts/harmattan-qemu/build-arm64-port.sh --headless

# 正常交互路径：先构建宿主图形库，再构建 QEMU。
sh scripts/harmattan-qemu/build-dgles2-host.sh
python3 -B scripts/harmattan-qemu/smoke-dgles-host.py
sh scripts/harmattan-qemu/build-arm64-port.sh --cocoa-interaction
```

DGLES 执行需要 macOS 图形会话。仅构建通过不代表渲染通过。产物位于已忽略的 `extracted/qemu-arm64-port/`；`HARMATTAN_PORT_WORKSPACE` 可修改 QEMU 工作目录，`HARMATTAN_DGLES_WORKSPACE` 可修改 DGLES 工作目录。自定义 DGLES 路径时，构建 QEMU 前将 `HARMATTAN_DGLES_ROOT` 指向构建后的 `gles-libs-1.4.2/dgles2`。

补丁顺序见[架构说明](architecture.zh-CN.md)，由构建脚本应用。修改补丁后请使用新的工作目录，不要把固定源码归档替换成其他 QEMU 版本。

QEMU 首次配置可能按发行包 Meson wrap 文件中的上游地址获取固定版本的子项目。依赖缺席时需要网络访问。若获取中断留下不完整子项目，请在新工作目录重试；源码归档摘要通过不代表依赖 checkout 完整。

本地 `.app` 仍引用选定的 DGLES 和 Homebrew 动态库，移动依赖后需要重新构建。需要包含依赖且可移动的应用时，请使用独立的[发行打包流程和预编译说明](releases.zh-CN.md)。

## 4. 用户自行提供客体输入

正常启动入口期望以下布局：

```text
extracted/
  pr1.0-qemu-adaptation/
    zImage-2.6.32.26-qemu
    qemu-adaptation.tar.gz
    usr/lib/libEGL.so.1.3.0
    usr/lib/libGLES_CM.so.1.4.5
    usr/lib/libGLESv2.so.1.4.9
    usr/lib/xorg/modules/drivers/omapfb_drv.so
  hybrid-pr1.3-qemu/
    arm-qemu-rm680-image-pr1.3-ui.raw
    pr1.3-rootfs-qemu-rescue.ext4
```

必需及可选文件见 `inputs.json`。已有相同布局的研究工作区时，可以按明确白名单导入：

```sh
python3 scripts/import-local-inputs.py /path/to/your/research-workspace
python3 scripts/import-local-inputs.py /path/to/your/research-workspace --apply
python3 scripts/check-environment.py --guest
```

第一条只预览。第二条拒绝覆盖已有目标、验证固定输入，并通过 APFS 克隆大磁盘文件。它不会把日志、账户、任意目录或固件导入 Git。主盘属于已准备的本地状态，没有通用的发行摘要；导入器只记录其大小，不宣称验证了盘内内容。请使用可信、停止写入且无个人数据的来源副本。

手动放置时，可通过 `HARMATTAN_KERNEL`、`HARMATTAN_GUEST_IMAGE`、`HARMATTAN_PUBLIC_ROOTFS` 覆盖内核、主盘和链接用文件系统。适配层动态库仍使用上面的相对位置。

若要将[资源获取与准备指南](guest-inputs.zh-CN.md)的产物用于源码构建，选择该输出目录，并仅复制三个必需的 SDK 链接库到已忽略的布局。`cp -n` 保留已有文件；构建器会拒绝摘要不匹配的库。

```sh
HARMATTAN_PREPARED="$PWD/extracted/guest-from-original-media"
export HARMATTAN_KERNEL="$HARMATTAN_PREPARED/zImage-2.6.32.26-qemu"
export HARMATTAN_GUEST_IMAGE="$HARMATTAN_PREPARED/harmattan-pr1.3.raw"
export HARMATTAN_PUBLIC_ROOTFS="$HARMATTAN_PREPARED/pr1.3-rootfs-qemu-rescue.ext4"
mkdir -p extracted/pr1.0-qemu-adaptation/usr/lib
for library in libEGL.so.1.3.0 libGLES_CM.so.1.4.5 libGLESv2.so.1.4.9; do
  cp -n "$HARMATTAN_PREPARED/overlay/usr/lib/$library" extracted/pr1.0-qemu-adaptation/usr/lib/
done
```

构建与启动时保留这些环境变量。独立准备脚本已经在输出磁盘内应用了 UI overlay，不要再把它应用到原始镜像。

### 已准备主盘的内容

研究布局为 MBR 磁盘，PR1.3 ext4 根文件系统位于第 2 分区，home 位于第 3 分区。原有研究命令用 `root=0xB302` 指定第 2 分区。Cocoa 就绪启动器可以等待同一分区以 `/dev/mmcblk0p2` 出现。盘内必须已安装 QEMU 救援 `preinit`、PR1.0 适配层和 UI 启动脚本。raw 容量须大于 0 且不超过 32 GiB。记录中的基线为稀疏 30 GiB 磁盘。

这一阶段的源码辅助工具包括 `preinit-rescue.sh`、`scripts/build-pr13-qemu-ui-overlay.sh` 和 `apply-pr13-ui-overlay.sh`。overlay 构建需要上面列出的历史适配文件。应用脚本**只在派生的 Harmattan 客体内部运行**，会写入客体 `/usr`、`/lib` 及服务权限；不要在宿主机或真机上执行。它不会替你提取量产固件或组装磁盘分区。

## 5. 运行与诊断

```sh
# 等待 READY 再操作；默认竖屏、无机身素材。
sh scripts/harmattan-qemu/run-arm64-ui.sh

# 有界联合回归：独立启动客体并自动退出。
sh scripts/harmattan-qemu/run-arm64-ui.sh --usability-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --usability-diagnostic
```

启动器默认按需构建辅助程序，创建独立 APFS 克隆和 qcow2 层，使用 `-snapshot`；客体写入在退出时丢弃。显式选择[用户档案](storage.zh-CN.md)可跨启动保留已保存文件。每次运行的诊断产物保留在唯一命名、已忽略的目录中。克隆前应关闭来源主盘的写入进程。

正常交互开启 WFI、输入驱动活动声明、原版键盘与动画及显示交接；splash 保持关闭。

可选[简体中文会话](chinese.zh-CN.md)需显式设置 `HARMATTAN_UI_CHINESE=on`（必须保留原版 Maliit 键盘），也可运行有界的拼音诊断；默认仍为原版英国英语会话。

```sh
HARMATTAN_UI_CHINESE=on sh scripts/harmattan-qemu/run-arm64-ui.sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-profile-diagnostic
```

[原版 PR1.3 启动服务](launcher.zh-CN.md)是可选实验，默认关闭。启动器模式要求
原版 System UI 与 Maliit 键盘、竖屏 `--device-orientation display`、关闭 splash 并使用
一次性快照；目前已在 Calculator 与 Notes 上完成验证。由于启动器会改写快照内的 invoker
与应用入口，它会先拒绝 `HARMATTAN_USER_PROFILE` 再打开档案：`HARMATTAN_UI_LAUNCHER=original`
不能与持久化档案同时使用。

全新 Cocoa 交互构建支持[双指横向和纵向滚动](trackpad.zh-CN.md)，手势识别与惯性仍由 guest 处理。

如需 Finder 快捷入口，可为已验证的构建和工具生成被 Git 忽略的 `artifacts/local/Run N9.command`。以下示例显式启用联网、CoreAudio 输出（先安装 PulseAudio），以及所选 Python 的 HTTPS CA 信任库：

```sh
python3 scripts/create-local-launcher.py \
  --build-root "$HARMATTAN_PORT_WORKSPACE/qemu-9.1.3-interaction/build-arm64-interaction" \
  --armel-clang "${HARMATTAN_ARMEL_CLANG:-clang}" \
  --debugfs "${HARMATTAN_DEBUGFS:-debugfs}" --network user --audio pulse --ca-certificates host
```

更新已有入口时添加 `--replace`，工具会先将旧文件的原样内容保存在私有备份中。生成器分别记录构建目录与运行目录，检查普通和 Cocoa 二进制均包含联网补丁，并保留显式环境变量覆盖。启动时会显示选中的联网、音频和浏览器模式；不涉及音频的诊断保持声音关闭。已有窗口需重启才能使用新配置，单独更新源码不会更新旧快捷入口或二进制。实际结果见[入口验证记录](local-launcher-validation.json)。独立的[浏览器记录](browser-validation.json)和[铃声记录](ringtone-validation.json)覆盖原版应用路径；HTTP/PCM 诊断本身不能证明这些结果。

如需新增[基础网页](networking.zh-CN.md#可选基础网页模式)入口，重复运行生成命令并追加 `--browser-mode basic --name 'Run N9 Basic Web.command'`，原入口保持完整。基础模式关闭网页 JavaScript，默认仍为 `original`。名称必须是 `artifacts/local` 中的普通 `.command` 文件名。

正常交互和联合 usability 使用[真实就绪检测](performance.zh-CN.md)替代固定等待。`--startup-headless-diagnostic` 检查相同的启动路径，通过后退出，不打开窗口。

重新构建的 Cocoa interaction 默认以[原版开机视频](boot-animation.zh-CN.md)覆盖启动检查过程。素材来自已准备的系统磁盘，源码与应用不包含开机图片或视频。诊断模式继续显示真实 framebuffer。这项显示改动不会缩短现有客体等待。

常用变量：

| 变量 | 值与用途 |
| --- | --- |
| `HARMATTAN_USER_PROFILE` | 私有持久档案目录；默认不设置；仅用于交互会话；不能与 `HARMATTAN_UI_LAUNCHER=original` 同用 |
| `HARMATTAN_UI_NETWORK` | `off`（默认）/ `user`；[SDK 以太网、DHCP 与用户态联网](networking.zh-CN.md) |
| `HARMATTAN_UI_CA_CERTIFICATES` | `off`（默认）/ `host`；[所选 Python 的临时 CA 信任库](networking.zh-CN.md) |
| `HARMATTAN_UI_BROWSER_MODE` | `original`（默认）/ `basic`；[关闭网页 JavaScript 的可选浏览模式](networking.zh-CN.md#可选基础网页模式)，要求 `user` 联网 |
| `HARMATTAN_UI_AUDIO` | `off`（默认）/ `pulse`；使用 SDK 网络的[私有 CoreAudio 输出](audio.zh-CN.md) |
| `HARMATTAN_UI_MEDIA_LIBRARY` | `off`（默认）/ `on`；在一次性 PR1.3 会话中启用[原版音乐库](audio.zh-CN.md#原版音乐库) |
| `HARMATTAN_UI_STARTUP_WAITS` | `ready`（交互/usability/启动诊断默认）/ `fixed`（历史诊断默认） |
| `HARMATTAN_UI_INPUT_ACTIVITY` | `on` / `off`；8 秒无输入后释放活动 |
| `HARMATTAN_UI_SKIN` | `off`（源码默认）/ `frame`（代码绘制，发行版默认）/ `black`（需自行取得素材并重新构建） |
| `HARMATTAN_UI_LOCKSCREEN` | `on`（交互默认）／`off`；[原版待机时钟、锁屏与外壳侧键](lockscreen.zh-CN.md) |
| `HARMATTAN_UI_CALL_LOCKSCREEN` | `off`（默认）／`on`；要求同时启用来电模拟与锁屏，见[锁屏来电](call-simulation.zh-CN.md#锁屏来电) |
| `HARMATTAN_UI_KEYBOARD` | `on` / `off` |
| `HARMATTAN_UI_CHINESE` | `off`（默认）/ `on`；[简体中文、MHei 字体与搜狗拼音](chinese.zh-CN.md)，要求原版键盘 |
| `HARMATTAN_UI_LAUNCHER` | `direct`（默认）/ `original`；[原版 PR1.3 invoker/applauncherd/booster 链](launcher.zh-CN.md)，仅限 Calculator/Notes 诊断，已在 Calculator 与 Notes 上验证；必须使用一次性快照，且不能与 `HARMATTAN_USER_PROFILE` 同用 |
| `HARMATTAN_UI_TRACKPAD` | `on`（默认）/ `off`；[Cocoa 双指触摸滚动](trackpad.zh-CN.md) |
| `HARMATTAN_UI_BOOT_ANIMATION` | `on`（交互默认）/ `off`（直接显示启动过程）；需要重新构建 Cocoa interaction |
| `HARMATTAN_UI_HANDOFF` | `on` / `off` |
| `HARMATTAN_UI_RUNTIME` | `responsive`（默认）/ `legacy`（诊断对照） |

部分历史诊断模式有意保留旧默认值，联合 usability 通过不代表所有旧模式均通过。`run-pr13-ui.sh` 是历史 x86/Rosetta 路线，会写入持久派生磁盘；正常原生运行请使用上述快照入口。

## 排查

- **缺少归档**：使用准确源码包并校验摘要，不要替换为相近版本。
- **缺少客体输入**：查阅清单；构建 QEMU 不会生成客体主盘。
- **APFS 克隆失败**：来源和运行目录应位于兼容的 APFS 卷。
- **客体链接失败**：选择支持 ARM 的 LLVM 与 lld，检查 `debugfs` 和固定动态库。
- **没有图形会话**：在已登录的 macOS 桌面会话运行原生图形测试。
- **移动过产物**：按目标动态库位置重新构建 `.app`。
- **启动黑屏**：等待 `READY`，查看新运行目录；报告准确命令及简短脱敏失败片段。

可选[声音输出](audio.zh-CN.md)需要额外安装宿主 PulseAudio：`brew install pulseaudio`，然后设置 `HARMATTAN_UI_AUDIO=pulse`。声音诊断还使用既有客体链接环境。

原版 BME 的硬件前置条件及独立诊断见[设备服务实验](device-services.zh-CN.md)。该实验默认关闭，不代表完整蜂窝与电源服务已就绪。

同页记录独立启用的 SSI 控制器（`HARMATTAN_N00_SSI=on`）及不需要固件的 MMIO/GDD 诊断。SSI 默认关闭，尚无基带对端。
