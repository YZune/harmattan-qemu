# 原版 PR1.3 启动服务与 M Booster —— 草稿阶段

[English](launcher.md) · [构建](building.zh-CN.md) · [状态](status.zh-CN.md) · [验证记录](launcher-validation.json)

这是一个进行中的可选实验。它在当前 QEMU 客户机中恢复原版 PR1.3 的
`invoker → applauncherd → M/E Booster → 应用` 启动链，不改变默认的
direct-invoker 路径。**Calculator 诊断现已端到端通过；Notes 键盘诊断仍受阻，本阶段
尚未完成**：详见[已验证与受阻项](#已验证与受阻项)。

## 本模式恢复的内容

`HARMATTAN_UI_LAUNCHER=original` 保留原版 PR1.3 启动组件，并在一次性快照中运行：

- `/usr/bin/invoker` 为锁定的原版二进制（`f9c75ad7…`），只在一次性快照内从
  `/usr/local/libexec/harmattan-qemu/invoker.applauncherd` 恢复。默认路径仍使用
  QEMU direct-invoker 脚本。
- `/usr/bin/applauncherd` 与 `/usr/bin/applauncherd.bin` 启动原版守护进程及其四个
  booster（`m`、`e`、`q`、`d`）。`m` booster 预热 QtCore/QtGui；`e` booster 已加载，
  但本阶段没有运行 `--type=e` 应用。
- `/usr/bin/single-instance` 以及 `libapplauncherd.so`、`libmbooster.so`、
  `libebooster.so`、`libqtbooster.so`、`libqdeclarativebooster.so` 均映射原版文件。
  包括两个应用在内的 11 个启动组件在 `arm64-launcher.py` 中以 MD5 锁定，并在每次
  观察前由 guest 校验。
- 通过 booster 启动的应用，其 `/proc/<pid>/exe` 仍是 `/usr/bin/applauncherd.bin`
  （`31de2c96…`），而应用模块（`/usr/bin/calc` 或 `/usr/bin/notes`）映射为 `r-xp`。
  因此 host 验证器联合检查 booster 身份、应用模块映射、UID/GID、PPID、X11 窗口归属
  与适配器审计记录；默认 direct 模式的原有严格检查保持不变。

## 仅 QEMU 使用的凭证适配器

在该内核/用户空间组合上，原版 invoker 会因 `Security credential check failed`
中止：真实设备使用的 Aegis 启动授权不可用。`n00-launcher-compat.so` 只预加载到
**applauncherd**（不加载到 invoker），是链中唯一的 QEMU 专用部分：

- 将 `applauncherd-launcher::access` 重定向为 `UID::user`；
- 为同 UID 且 `/proc/<pid>/exe` 为 `/usr/bin/invoker` 的对端实现 `creds_getpeer`，
  并只为 `/usr/bin/calc` 和 `/usr/bin/notes` 放行 `creds_confine2`；
- 记录 `N00_LAUNCHER_COMPAT event=invoker value=<pid> [exe_md5=<md5>]` 和
  `N00_LAUNCHER_COMPAT event=app name=<calc|notes> value=<pid>`。

`LD_PRELOAD` 会被 fork 出来的 boosted 应用继承，因此适配器也会映射到应用进程中。
两项受审查的 confinement 请求处理完毕后，适配器不再拦截：应用进程中之后的所有
`creds_*` 调用都转发给真正的 `libcreds.so.2`，应用自身的凭证使用保持原样。只有上面的
invoker/守护进程交互被适配。single-instance 激活 invoker 会在宿主再次检查前退出，
因此 invoker 审计行会携带锁定的可执行文件摘要。

任何被拒绝的凭证/约束请求、意外事件名、并非存活锁定 invoker 的 invoker PID，或为
其它 PID 发放的应用授权都会导致验证失败。适配器并不替代 Aegis，也不模拟真实设备的
安全模型，只是两个应用范围内的受限实验。`launcher-compat-guest.c` 由
`build-launcher-compat.sh` 生成 ARMv7 构建，并登记在发布用预构建 helper 清单中。

## 快照内的启动参数

PR1.3 的 `.desktop` 与 D-Bus `.service` Exec 行尚未带有本 480×864 QEMU 画面所需的
raster/local-theme 参数（共享主题属于下一阶段）。guest 设置只向以下四个快照内文件
追加这些参数：

- `/usr/share/applications/calc.desktop`
- `/usr/share/dbus-1/services/com.nokia.calc.service`
- `/usr/share/applications/notes.desktop`
- `/usr/share/dbus-1/services/com.nokia.notes.service`

Notes 服务的 Exec 行还额外追加 `-showWindow`。这是有记录的临时绕行：经原版启动链时，
D-Bus `openNote` 激活请求未能使 Notes 窗口出现（见受阻项）。最终的完整 Exec 行由验证器
逐字比对。

两处绕行共同完成应用分发：

- `calc.desktop` 在快照内追加 `--single-instance --wait-term` 并删除
  `X-Maemo-Service=com.nokia.calc` 行。否则 Home 会使用 MApplication 的 D-Bus
  `launch` 调用，而 boosted 进程对此无回复；改用原版 invoker 的 `--single-instance`
  选项后，由锁定的 `single-instance` 插件通过 X11 `_NET_ACTIVE_WINDOW` 抬升已有的
  Calculator 窗口并保持其 PID。
- `notes.desktop` 同样在快照内追加 `--single-instance` 并删除
  `X-Maemo-Method=...openNote` 行，使 Home 像 Calculator 一样直接执行其 Exec 行，
  而不是调用 notes 服务。Notes 服务 Exec 行追加 `-showWindow`，否则经原版链的
  D-Bus `openNote` 激活请求无法使 Notes 窗口出现。

由于 single-instance invoker 在抬升已有窗口后立即退出，适配器会在审计行中记录 invoker
可执行文件摘要（`event=invoker value=<pid> exe_md5=<md5>`）。只有摘要为锁定的
`/usr/bin/invoker` 摘要时才接受已退出的 invoker PID；仍存活的 invoker 照旧检查
`/proc/<pid>/exe` 及 MD5。

同一 QEMU 适配还包括两处环境细节：

- 守护进程获得 `DBUS_STARTER_BUS_TYPE=session` 与
  `DBUS_STARTER_ADDRESS=unix:path=/tmp/n00-shell-session-bus`，因为 applauncherd
  不会转发 invoker 收到的激活标记；
- 为 UID 29999 创建原版 single-instance 插件预期的 `/var/run/single-instance-locks`
  （0700）与 `/var/run/applauncherd.lock`（0600）。

## 运行

以下命令已作为可选模式实现，不属于默认回归集合。Calculator 已通过；基于 Notes 的
诊断仍会停在键盘受阻项：

```sh
HARMATTAN_UI_LAUNCHER=original sh scripts/harmattan-qemu/run-arm64-ui.sh --calculator-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --launcher-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --launcher-chinese-headless-diagnostic
```

默认启动器仍为 `direct`，原有回归继续通过：

```sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --usability-headless-diagnostic
```

原版模式只接受原版 System UI 与 Maliit 键盘，要求关闭 splash，且不组合
power/call/lockscreen/startup-input 或 direct-invoker shell 输入。启动器状态块与现有
Calculator、Keyboard Notes、Chinese Notes 观察一同上报，并在旧检查前剥离；每个原版
模式观察必须恰好带有一个启动器状态块，且应用 PID 与之对应。应用接管 booster 时，
applauncherd 会 fork 一个新的 booster，其任务名会短暂仍是 `applauncherd*`；客户机
状态报告在分类进程前最多等待 2 s（0.1 s 步进）让该瞬态名称变为 `booster-*`，
因此“恰好一个守护进程”的规则保持严格，同时避免该 fork 竞态。

## 已验证与受阻项

已记录运行中的验证结果（见[验证记录](launcher-validation.json)）：

| 项目 | 结果 |
| --- | --- |
| 启动身份 | 通过——守护进程 + e/m/q/d booster、M booster 中的 Qt 预热、booster→daemon 的 PPID、锁定二进制、`/tmp/boost*` socket、点击前无应用。 |
| Calculator 冷启动 | 通过——Home 图标点击经由原版 invoker（适配器授权）→ applauncherd → M booster。boosted PID/exe（`applauncherd.bin`）、应用模块映射、同一 PID 与 X11 窗口归属通过校验；`ZERO_RGB` 与锁定的原版 Calculator 画面一致。 |
| Calculator `2 + 3 = 5` 与返回 | 通过——`FIVE_RGB` 锁定画面一致，边缘滑动返回原版 Home 画面。 |
| Calculator 同实例恢复 | 通过——返回 Home 后点击 Calculator 图标会启动第二个原版 invoker，快照的 `--single-instance` 路径由锁定的 single-instance 插件抬升已有窗口（`01000002`，PID 仍为 480）。新 invoker 随即退出；其适配器授权只有在带锁定可执行文件摘要时才被接受。最后的边缘滑动返回 Home。 |
| 默认路径 | 通过——原版模式观察会拒绝 direct `/usr/bin/invoker` 片段，原有 `--usability-headless-diagnostic`（键盘、Notes 保存、Calculator 转场）保持通过。 |
| 中文启动器运行 | 受阻——`--launcher-chinese-headless-diagnostic` 启动了原版启动器与 boosted Notes（PID 528），但键盘窗口在全部 7 个阶段均为 `map=0`。`layout_en` 之后前台变成 Home 而非 Notes（本应落在缺失键盘上的点击），因此验证器停在 “original Notes window is not focused in Chinese run”。 |

本稿中仍受阻的项：

1. **Notes 键盘输入。** 借助 `-showWindow` 绕行，Notes 可以打开原版 “Add your first note”
   画面与编辑器，boosted Notes 的进程/模块身份也通过校验（环境中
   `QT_IM_MODULE=MInputContext`，且映射了 `libminputcontext.so`）；但 Maliit 键盘窗口
   始终 `map=0`（同一诊断的 direct 路径会映射键盘），因此没有按键能进入 Notes：英文
   键盘探测停在保存文本检查，中文拼音探测也无法验证。若不加 `-showWindow`，Notes 窗口
   经该链根本不会出现。

当前证据显示：

- boosted Notes 进程在会话总线上拥有 `com.nokia.notes` 名称
  （GetConnectionUnixProcessID 返回其 PID），但对这个名称的 Introspect 调用以
  `NoReply` 超时；direct 模式的实例会应答。Calculator 之前遇到的 MApplication
  `launch` 调用也一样；Calculator 恢复路径现已通过原版 single-instance 选项绕开
  该调用；
- 输入上下文在 **M booster 预热**阶段（点击 Notes 图标之前）就已创建：打开
  `QDBUS_DEBUG=1` 后，启动器日志在点击前就已出现对 `org.maliit.server`
  `/org/maliit/server/address` 的 `Properties.Get` 成功；`/proc/<booster-m>/maps`
  已包含 `libminputcontext.so`，其环境中也有 `QT_IM_MODULE=MInputContext`。
  点击后 `pidof notes` 与 `booster-m` 的 PID 相同：booster 进程本身就地变成应用，
  因此带着这个预热的输入上下文。该 booster 也已连接到公告的 Maliit 私有总线；
- Maliit 服务日志在点击编辑区前后逐字节相同：键盘样式与 MIm* 控件在 IME 启动时就
  已建好。点击后 IME 日志没有新行，键盘窗口（`00a00002`）保持 `map=0`，show 区间
  内录下的运动帧也没有任何一帧包含键盘（同一探针在 direct 路径会映射 `00c00002`）；
- 在**真实**诊断流程内加入探针（仅测试用的临时探针动态库，经启动器适配器加载，事后
  仓库保持干净）后，记录到点击编辑区之后的完整客户端路径：
  `MInputContext::setFocusWidget(view)` → `activateContext` +
  `updateWidgetInformation` → `QApplication::inputContext`/`focusWidget`（同一个
  view）→ `MInputContext::setFocusWidget(view)` →
  `MInputMethodState::requestSoftwareInputPanel` →
  `Maliit::requestInputMethodPanel` → `MInputContext::filterEvent`（事件类型 199
  `RequestSoftwareInputPanel`）→ `GlibDBusIMServerProxy::showInputMethod`。
  因此 boosted 进程确实走到了客户端的 show 调用；这不是 IME 侧拒绝映射；
- 但该 show 调用在同一进程内没有产生 D-Bus 消息：`showInputMethod` 入口之后没有
  `dbus_connection_send`/`dbus_message_new_method_call`，而同一进程的其他 QDBus
  流量有这些日志，且被拦截的真实符号已确认非空。同一次运行稍后代理重新连接：
  `GlibDBusIMServerProxy::connectToDBus` → 地址 `Get` → `openDBusConnection` →
  `dbus_g_proxy_new_for_peer` → `MInputContext::onDBusConnection`，大约在点击后
  44 秒。目前的解释是：M booster 预热阶段建立的私有 D-Bus-glib 连接在点击时已不可
  用，所以客户端 show 请求没有发出进程。

所以插件初始化与私有总线连接在预热时存在，编辑区获得焦点后整条 MeeGoTouch show 路径
都会执行、show 请求也发出了——但那一刻客户端到 Maliit 服务器的连接不可用。预热的连接
为何丢失、如何在用户输入之前重建，仍未解决。

关于更早观察的更正：一个没有启动虚拟方向提供器的简化探针脚本（屏幕保持旋转，键盘探针
坐标的点击根本没点中）曾让人以为 show 路径从未到达。那些观察予以撤回；上面的诊断是在
真实诊断流程内、方向状态完整并带时间戳的探针下重新得到的。（另外，曾尝试拦截
`QApplication::notify`，但会让 M booster 预热停滞，已移除。）

由于 Notes 受阻，本阶段**未被接受**，PR 保持草稿状态。这里没有任何设备侧结论：它仍是
QEMU 实验。

## 尚未覆盖

- 共享主题（PR 2.2）：本模式仍使用 `-local-theme` 与 `QT_GRAPHICSSYSTEM=raster`；
  splash 与动画交接（PR 2.3）保持关闭。
- E booster 应用、`--type=e` 以及 Calculator/Notes 之外的任何应用。
- 中文 Notes 输入/保存：原版启动器运行遇到同一键盘受阻项（见上表）；direct 的
  `--chinese-headless-diagnostic` 基线保持不变。
- 性能成对测量：本阶段尚无 READY/冷启动/热恢复的成对计时；启动期间 Qt 预热开销未在此测量。
- 物理显示/输入行为、帧率、持久 profile 与非快照使用。
