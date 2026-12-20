# 状态与验证边界

[English](status.md)

全新 Cocoa 构建支持通过现有 guest 触摸路径进行[双指横向与纵向滚动](trackpad.zh-CN.md)。[验证记录](trackpad-validation.json)包含实际执行的 547 项宿主测试（另跳过 6 项）、全新原生构建、原始应用回归、经系统路由的 Cocoa 手势探针、抬起后的 guest 惯性，以及用户在这台 Mac 上确认的实体触控板行为。这不代表输入延迟测量或其他设备兼容性验证。

新增可选的[简体中文与搜狗拼音会话](chinese.zh-CN.md)，选择原版 PR1.3 中文翻译、MHei 字体与英语/拼音双键盘布局。其 GConf 覆盖使用会话私有源，因此关闭该选项后持久档案会恢复先前的语言与键盘布局。[验证记录](chinese-validation.json)包含宿主测试、十九个锁定资源摘要、480×864 显示面上的中文 Home/Notes 渲染、经 QMP 触摸完成 `nihao` → `你好` 候选上屏、Notes 保存和只读数据库检查，以及开启/关闭档案回归。这只是第一阶段，启动服务、splash、480×854 画布和服务整合仍未完成。

可选的[原版 PR1.3 启动服务阶段](launcher.zh-CN.md)已在 Calculator 与 Notes 上**通过验收**：其 QEMU 专用凭证适配器启动原版 invoker、applauncherd 与 M/E/Q/D booster，[验证记录](launcher-validation.json)覆盖锁定的链身份、Calculator 冷启动、`2 + 3 = 5`、返回与同实例恢复，Notes 键盘输入（英文与中文拼音）与单实例恢复，键盘显示/隐藏与 Calculator 转场的运动门禁（原版模式启用显示交接），以及默认 direct 路径的可用性回归。启动器诊断以 `PASS: original keyboard, Notes, Calculator transitions and GPU` 结束。性能配对、共享主题与 splash 仍不在本阶段范围。

[启动链输入与 GP 寄存器工作](boot-chain.zh-CN.md)恢复 CONTROL_STATUS，并在私有准备路径中保留 109 个原版非 rootfs 载荷。可选 GP 缓存监控器及 UART 地址修复已使原版冷加载器推进到缺失的 ROM 函数表；完整 ROM/BB5 执行与安全启动仍受阻。


显式启用的[来电模拟](call-simulation.zh-CN.md)通过模拟状态驱动原版通话 UI 和铃声，独立于蜂窝仿真，普通启动默认关闭。实际检查见[验证记录](call-simulation-validation.json)。显式锁屏模式保留原版绿色上滑动画；本次关闭音频的无窗口回归通过接听/拒接、恢复锁屏、横幅边缘像素与严格 GPU 门禁，见[组合验证](call-lockscreen-validation.json)。

实验性 [Linux 离屏运行时](linux.zh-CN.md)已取得有界的原版 Home/Notes/Maliit/Calculator 结果。显式 [Godot 原生窗口](linux-native.zh-CN.md)增加局部桌面鼠标/键盘输入。[离屏验证记录](linux-validation.json)与[原生验证记录](linux-native-validation.json)区分历史实验和整合检查，均不代表完整设备服务或物理显示延迟已验证。

## 实验性兼容范围

研究基线为 `621c7f7`（2026-09-05）。以下是该工作区的记录结果，不是对其他客体镜像或宿主工具链的保证。

| 范围 | 记录结果 | 边界 |
| --- | --- | --- |
| ARM64 宿主 / ARM32 客体 | 原生 QEMU、内核直启、存储及 framebuffer | 实验性 N00 板型，未完整模拟 OMAP3/N9 |
| 原版 Home | 桌面窗口、原资源与触摸滚动 | 最小救援启动，不是完整产品启动和服务图 |
| Calculator | 启动、`2+3=5`、边缘返回及同实例恢复 | 不代表任意应用兼容 |
| Notes 与 Maliit | 输入、退格、符号布局、客体内保存及键盘重开；[简体中文拼音](chinese.zh-CN.md) `nihao` → `你好` 及搜狗候选 | 仅原版英国英语和简体中文拼音布局；快照运行之间不保留内容 |
| 合成器 | 排序/pixmap 修复、动画中间帧及显示交接 | 采样零黑帧不是 FPS 或普遍无闪烁保证 |
| 状态栏 | 原版服务、本地时间与分钟更新 | 不提供真实蜂窝、电池或设备遥测 |
| Cocoa 生命周期 | 取消/确认关闭窗口、Quit 菜单及工作线程退出 | 原 UI 审计未直接验证 Dock 菜单 |
| 输入活动 | 输入申请、8 秒空闲释放、重获及退出清理 | 不承诺固定性能倍数 |

研究基线记录了 220 项主机测试通过。原始复现日志包含本源码发布以外的路径和运行材料；本次提供测试/诊断代码与整理后的范围说明，不携带全部历史日志。

## 公开源码导出验证

2026-09-05，导出树的 224 项主机测试（220 项基线测试及 4 项导入保护测试）在 Apple Silicon macOS 上通过，包括使用合成图像的原生几何测试。主机测试通过与客体启动、原素材验收是不同层面的结论。由于开发沙箱限制本地 socket，相关测试在沙箱外执行。

额外的发布构建及运行检查见 [release-validation.json](release-validation.json)。请按各项范围解读，未测试字段不表示通过。GitHub Actions 另外在 macOS 与 Linux 上执行源码检查和主机测试。

macOS 预编译预览版另有[验证记录](release-preview-validation.json)，覆盖搬移、私有输入导入和联合客体回归。

从两份固定 SDK/固件原始输入完整重建的结果见[客体准备验证记录](guest-preparation-validation.json)：原始文件摘要保持不变，只读文件系统检查通过，246 项宿主测试及已发布应用的 Home、Notes、键盘、计算器和切换动画联合无窗口回归通过。支持的准备路径见[资源获取与准备指南](guest-inputs.zh-CN.md)。

源码现已支持以[原版开机画面](boot-animation.zh-CN.md)覆盖原有启动检查。[验证记录](boot-animation-validation.json)覆盖干净原生构建、257 项宿主测试及可见 Cocoa 启动、输入和退出。已经下载的预览应用需要重新构建才能包含此改动。

显式选择[用户档案](storage.zh-CN.md)现可跨启动保留客体已保存文件。[存储记录](storage-validation.json)覆盖 269 项宿主测试、全新原生构建、两次启动的系统/home 文件校验、快照隔离，以及通过原生输入保存 Notes 笔记、Cocoa 退出重启后内容仍可见。同一改动修正了关闭网络时的路径，未放宽宿主错误校验。

[应用安装器](applications.zh-CN.md)可将已审查的 ARMEL 包传入显式档案，保留依赖失败，并在包触发器执行后恢复 SDK 图形链接。[安装记录](applications-validation.json)覆盖依赖配置和重启，[日常应用记录](daily-applications-validation.json)覆盖 ownNotes 编辑与 Filebox 复制。后续[阅读器记录](reader-validation.json)增加了限定 FBReader 0.99.5 的视口适配、290 项宿主测试、本地 EPUB 阅读，以及客体重启后的页面和状态一致，并在同一档案中验证三个应用。这些功能使用无窗口 QMP 输入；物理 Cocoa 输入、阅读器滑动翻页和 Add Book 选择器仍不在通过范围内。

源码新增可选[声音输出](audio.zh-CN.md)，经独立 PulseAudio 服务连接 Mac CoreAudio。[声音记录](audio-validation.json)覆盖 281 项宿主测试、客体原版 libpulse PCM、GStreamer WAV、静音和启用声音的联合 UI 回归。此路径不代表完整 Nokia 音频硬件及策略仿真。

启用声音的 UI 启动现已包含原版 OHM 资源管理器。[铃声记录](ringtone-validation.json)覆盖 294 项宿主测试、原版设置中 Nokia tune 经独立 CoreAudio 输出的播放与停止，以及联合无窗口 UI 回归。其他铃声和实体音频质量仍未验证。

正常源码启动现已通过[真实就绪检测](performance.zh-CN.md)替代合成器和 Home 的固定延时。[性能记录](performance-validation.json)覆盖 285 项宿主测试、成对启动计时、早期输入保护和开启声音的 Home/Notes/键盘/Calculator/转场回归。单核 Cortex-A8/512 MiB 板级模型与原版动画时长保持不变；本次不代表屏幕 FPS 提升。

启用网络的 UI 启动现已增加固定版本原版浏览器的软件合成适配，并可选择宿主 CA 信任库。此前的[浏览器记录](browser-validation.json)覆盖 302 项宿主测试、Web 图标启动、百度 HTTPS 首页、原版键盘输入、证书拒绝和生成的快捷入口 UI 回归。可选[基础网页模式](networking.zh-CN.md#可选基础网页模式)新增关闭网页 JavaScript 的独立入口，原入口与默认设置保持不变。[基础模式记录](browser-basic-validation.json)覆盖 306 项宿主测试和全新客体中的百度精简版搜索结果。启用 JavaScript 的搜索及任意现代站点仍未通过验收。

新增的[原版设备服务实验](device-services.zh-CN.md)恢复了 SDK 电源器件和易失 CAL 存储，默认关闭。原版 BME 硬件/IPC 诊断与完整电源、蜂窝服务验收是不同范围；Aegis/BB5 和 SSI 调制解调器传输仍未跑通，默认 SDK 内核还缺少 DSME validator 通知。

可选 SSI 控制器现已通过 MMIO/PIO/GDD/IRQ 测试，并使原版 SSI/CMT/Phonet 模块成功加载。`phonet0` 可被管理命令启用，但报告链路未就绪。[SSI 验证记录](ssi-validation.json)覆盖全新源码构建、BME 和无窗口 UI 回归，不代表基带或安全链验收通过。

可选 [PR1.3 内核](kernel.zh-CN.md)现已携带 101 个匹配模块及原版 Aegis 实现启动。[验证记录](kernel-validation.json)覆盖 338 项宿主测试、Linux 干净内核构建、validator netlink 绑定及原版 DSME 进入 USER。BME 接入因缺少凭据被拒绝，MCE/CSD 总线所有权失败。完整安全与蜂窝服务仍为 BLOCKED，新内核 UI 行为未验证。

可选 [SDK 电池桌面模式](device-services.zh-CN.md#桌面中的可选原版电池模式)现会在 ContextKit 订阅前启动原版 BME，并保持原版 NoNetwork 语义。默认关闭，拒绝持久用户配置；参见 [UI 验证记录](ui-power-validation.json)。[有界安全审计](security-feasibility.zh-CN.md)未在已查材料中找到经过验证的匹配 GP 后端，暂停 ROM 和调制解调器对端扩展。

新增[原版锁屏接入](lockscreen.zh-CN.md)，将 Cocoa 外壳侧键连接至原版待机时钟和滑动解锁界面。[验证记录](lockscreen-validation.json)分别列出宿主几何、来宾输入与可见 Cocoa 检查。这不代表已恢复 MCE 或硬件休眠恢复。

## 尚未完成

原生源码构建现已支持显式开启 [SDK 以太网联网](networking.zh-CN.md)。[验证记录](networking-validation.json)覆盖全新 QEMU 构建、259 项宿主测试、客体 DHCP、公网 DNS/HTTP、双向内容校验，以及启用网络的联合无窗口 UI 回归。已经下载的预览应用需要重新构建。

- Linux 原生窗口整合/独立复现与发行包、Windows 运行时移植、另一台 Mac 独立验证，以及 Developer ID 签名和公证。打包运行时及仍需提供的客体输入见[预编译预览版](releases.zh-CN.md)。
- 新增原始材料准备流程的独立复现、更多介质版本的支持，以及可再分发的客体基线。
- 完整 EGL/GLES、SGX 仿真及任意 ARMEL 包兼容。
- 完整 Upstart/Aegis/设备服务、蜂窝、相机、硬件音频路由、Wi-Fi/连接管理器集成和准确物理传感器。
- 通用保存/恢复、机器复位、挂起与唤醒兼容性。
- 已验收的英国英语和简体中文拼音布局之外的全部应用与键盘语言、旋转方向、无障碍及长时间会话。
- splash 与所有交接模式的组合；正常路径仍关闭 splash。

原始记录中，关闭动画和活动的旧 GPU 诊断曾出现 Calculator 身份检查失败及非法调用；之后正常联合 usability 配置通过。不要把旧模式失败记为通过，也不要认为各模式等价。

## 如何报告结果

提供提交、宿主架构/系统、编译器、源码和客体标识、准确命令、显示模式及简短结果。分别说明主机测试、无窗口客体、Cocoa 与人工交互。[Issue 模板](../.github/ISSUE_TEMPLATE/bug_report.md)包含这些字段。
