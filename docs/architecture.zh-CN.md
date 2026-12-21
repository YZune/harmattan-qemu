# 架构与补丁归属

[English](architecture.md)

## 分层边界

| 层 | 归属 | 主要源码 |
| --- | --- | --- |
| 宿主模拟器 | QEMU 9.1.3 与前向移植的 Nokia N00 设备 | `ports/qemu-n00/` |
| 宿主图形 | Nokia DGLES 与 Cocoa FBO 或 Linux OSMesa 适配 | `ports/dgles2/` |
| 实验性 Linux 窗口 | Godot framebuffer/输入前端，通过私有本地桥接连接控制器 | `ports/linux-native-ui/`、`linux-live-bridge.py`、`native-supervisor.py`；见[原生设计](linux-native.zh-CN.md#设计与范围) |
| 客体内核及适配层 | 自行提供的 PR1.0 模拟器内核和图形 ABI | 外部输入 |
| 实验性 PR1.3 内核 | 原版 DVD 内核、QEMU 适配和构建兼容 | `ports/guest-kernel/`、`build-pr13-kernel.sh`，见[内核](kernel.zh-CN.md) |
| 客体产品软件 | 自行提供的 PR1.3 原版库及应用 | 外部输入 |
| 客体兼容 | 装入独立运行的小范围辅助代码 | `scripts/harmattan-qemu/*-guest.c` 及客体脚本 |
| 验证 | 主机单元测试、QMP 输入、客体身份和像素检查 | `scripts/harmattan-qemu/tests/` 及诊断脚本 |

`n00-port-spike` 是实验机型，直接启动 ARM32 内核，不将 Harmattan 重编译为 AArch64。显示采用 Nokia 通用 DPI 路线，未实现量产 DSI 面板传输。电源行为包含直启预设和有限 idle 兼容，不是完整掉电及恢复模型。

## QEMU 补丁顺序

下表共同前缀为 `qemu-9.1.3-n00`。构建器按模式选择相应可选阶段。

| 顺序 | 后缀 | 用途 |
| --- | --- | --- |
| 1 | `.patch` | 板级、SDRC、MMC、ARM 启动、OMAP DMA |
| 2 | `-display.patch` | I²C、TWL、DSS 与 framebuffer 解码 |
| 3 | `-gles.patch` | 客体图形协议及宿主工作线程桥接 |
| 4 | `-gles-render.patch` | 受限 GLES2 shader/texture/buffer 绘制 |
| 5 | `-gles-public.patch` | 原版公共 EGL/GLES 生命周期 |
| 6 | `-gles-shell.patch` | 原版 Qt/Home 所需调用 |
| 7 | `-input.patch` | MXT/GPIO 与单指触摸 |
| 8 | `-portrait.patch` | 显示旋转与输入变换 |
| 9 | `-idle.patch` | WFI 与有限时钟、电源兼容 |
| 10 | `-profile.patch` | 可选计时探针 |
| 11 | `-scanout-probe.patch` | 可选刷新实验 |
| 12 | `-activity-probe.patch` | 可选 Cocoa 活动实验 |
| 13 | `-interaction-activity.patch` | 输入活动申请及超时释放 |
| 14 | `-n9-skin.patch` | 可选宿主视图与边缘输入几何 |
| 15 | `-cocoa-shutdown.patch` | 异步 AppKit 退出及清理 |
| 16 | `-n9-frame.patch` | 预编译分发使用的原创代码外框 |
| 17 | `-boot-animation.patch` | 在宿主显示用户镜像内的原版开机视频 |
| 18 | `-network.patch` | 通过 GPMC CS1/GPIO54 接入 SDK SMC91C111 以太网和 SLIRP |
| 19 | `-storage-shutdown.patch` | Cocoa 用户档案退出时，等待控制器完成客体写盘 |
| 20 | `-sdk-power.patch` | 实验性 SDK 充电器、电量计及 TWL 电池 ADC |
| 21 | `-sdk-cal-storage.patch` | 实验性易失 OneNAND、实际 DMA 映射及诊断输出通道 |
| 22 | `-ssi.patch` | 可选单端口 SSI、PIO/IRQ 及基本非链式 GDD；无基带对端 |
| 23 | `-control-status.patch` | 原版 GP CONTROL_STATUS 引脚值及字节访问；无 ROM/监控器 |
| 24 | `-gp-cache-monitor.patch` | 可选 GP 缓存服务 1 监控器；不支持的 SMC 停止执行 |
| 25 | `-uart-offset.patch` | OMAP UART 扩展地址及物理字节回退 |
| 26 | `-trackpad.patch` | Cocoa 双指触摸滚动与中断清理；惯性由 guest 处理 |
| 27 | `-mmc-block-read.patch` | 整块复制 N00 eMMC 扇区，保留原有命令、FIFO 和 DMA 边界 |
| 28 | `-mmc-read-window.patch` | 在单条有明确块计数的 N00 eMMC 命令内合并后端读取 |

正常 `--cocoa-interaction` 构建包含 idle、输入活动及宿主视图和退出代码，无需素材文件。DGLES 补丁属于另一份源码归档，不应应用到 QEMU 树中。

显式 `--linux-interaction` 模式应用受维护的板级/图形补丁，然后应用 Linux OSMesa 与提前清理补丁，关闭 Cocoa/GTK/SDL/VNC。DGLES OSMesa 补丁在独立的 DGLES 源码树中接在现有 Cocoa 补丁之后，宿主选择保留各后端边界。所有权、退出及传输设计见 [Linux 设计](linux.zh-CN.md#设计)。

## 客体图形与 UI

原版客体 EGL/GLES 库调用旧内核图形接口。QEMU 桥接解码已支持的调用子集，进行受限客体内存复制，通过 DGLES 执行宿主图形工作。这不是完整 PowerVR SGX 实现，也不代表完整 EGL/GLES 一致性。

原版 Xorg、Qt、Home、合成器仍在客体中运行。小型辅助代码适配已核对的矩阵、pixmap、排序、显示交接和方向行为。依赖 ABI 的辅助代码固定客体库摘要；更换镜像需要重新核对源码和 ABI。正常路径保留原版动画变换及时序，splash 仍关闭。

可选的[简体中文会话](chinese.zh-CN.md)通过限定范围的客体设置和宿主验证器恢复 PR1.3 语言、MHei 字体、搜狗引擎映射及英语/拼音双键盘选择；不改动 QEMU 或 DGLES 源码。

可选的[原版 PR1.3 启动服务阶段](launcher.zh-CN.md)加入 QEMU 专用凭证适配器，为原版 invoker、applauncherd 与 M Booster 提供独立的启动/身份路径，仅限 Calculator 与 Notes。宿主验证器锁定组件摘要，并要求 booster 模块映射、每次观察只有一个已映射且受管的 X11 窗口（先按 PID 与 WM_CLASS 统计再检查几何，包括带符号偏移）、完整的 X11 检查标记、Notes 位于 Home 之上 / 返回 Home 后 Home 位于 Notes 之上的受管堆叠顺序、每个审计周期恰好一个应用授权，以及有序的不可变 invoker 审计历史：单实例重按只新增一个此前未出现过的正数 invoker PID（不能是该周期内更早已存活的 invoker PID（包括该周期初始快照中已存活的 invoker PID），也不能是 Home、应用、守护进程或 booster 的 PID），同时保留原应用 PID 与窗口（已验证的 invoker 可在两次观察之间退出）；默认 direct-invoker 路径不变。本阶段已在 Calculator 与 Notes 上验证；共享主题、splash 与性能配对仍不在范围，且启动器会在打开档案前拒绝持久化用户档案。

[开机画面](boot-animation.zh-CN.md)使用独立 Cocoa 覆盖层，从私有磁盘克隆读取原版视频，保留真实客体像素、QMP 截图与启动验证。它不启用应用 splash 合成，也不表示完整恢复了量产机启动和服务图。

## 公开源码版本的整理改动

- 默认无外壳，构建允许可选素材文件缺席。
- 内核和客体主盘可以用环境变量指定。
- 客体编译器和 debugfs 不再默认依赖某位开发者的 IDE 安装。
- 外壳几何测试使用合成透明图像，不分发原素材。
- 明确的输入导入、检查工具，以及成对的中英文入口文档。

导出本仓库不会修改原始固件或已有研究工作区。
