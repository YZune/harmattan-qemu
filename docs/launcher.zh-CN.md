# 原版 PR1.3 启动服务与 M Booster —— 草稿阶段

[English](launcher.md) · [构建](building.zh-CN.md) · [状态](status.zh-CN.md) · [验证记录](launcher-validation.json)

这是一个进行中的可选实验。它在当前 QEMU 客户机中恢复原版 PR1.3 的
`invoker → applauncherd → M/E Booster → 应用` 启动链，不改变默认的
direct-invoker 路径。**本阶段尚未完成，有限诊断目前以非零状态退出**：详见
[已验证与受阻项](#已验证与受阻项)。记录在此是为了让部分结果可审查，并明确剩余工作。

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
**applauncherd**（不加载到 invoker 或应用），是链中唯一的 QEMU 专用部分：

- 将 `applauncherd-launcher::access` 重定向为 `UID::user`；
- 为同 UID 且 `/proc/<pid>/exe` 为 `/usr/bin/invoker` 的对端实现 `creds_getpeer`，
  并只为 `/usr/bin/calc` 和 `/usr/bin/notes` 放行 `creds_confine2`；
- 记录 `N00_LAUNCHER_COMPAT event=invoker value=<pid>` 和
  `N00_LAUNCHER_COMPAT event=app name=<calc|notes> value=<pid>`。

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

同一 QEMU 适配还包括两处环境细节：

- 守护进程获得 `DBUS_STARTER_BUS_TYPE=session` 与
  `DBUS_STARTER_ADDRESS=unix:path=/tmp/n00-shell-session-bus`，因为 applauncherd
  不会转发 invoker 收到的激活标记；
- 为 UID 29999 创建原版 single-instance 插件预期的 `/var/run/single-instance-locks`
  （0700）与 `/var/run/applauncherd.lock`（0600）。

## 运行

以下命令已作为可选模式实现。它们**预计会在下方受阻项处失败**，不属于默认回归集合：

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
模式观察必须恰好带有一个启动器状态块，且应用 PID 与之对应。

## 已验证与受阻项

已记录运行中的验证结果（见[验证记录](launcher-validation.json)）：

| 项目 | 结果 |
| --- | --- |
| 启动身份 | 通过——守护进程 + e/m/q/d booster、M booster 中的 Qt 预热、booster→daemon 的 PPID、锁定二进制、`/tmp/boost*` socket、点击前无应用。 |
| Calculator 冷启动 | 通过——Home 图标点击经由原版 invoker（适配器授权）→ applauncherd → M booster。boosted PID/exe（`applauncherd.bin`）、应用模块映射、同一 PID 与 X11 窗口归属通过校验；`ZERO_RGB` 与锁定的原版 Calculator 画面一致。 |
| Calculator `2 + 3 = 5` 与返回 | 通过——`FIVE_RGB` 锁定画面一致，边缘滑动返回原版 Home 画面。 |
| 默认路径 | 通过——原版模式观察会拒绝 direct `/usr/bin/invoker` 片段，原有 `--usability-headless-diagnostic`（键盘、Notes 保存、Calculator 转场）保持通过。 |

本稿中的受阻项：

1. **Calculator 同实例恢复。** 边缘滑动返回 Home 后再次点击 Calculator 图标，Home
   仍保持前台。boosted Calculator（同一 PID 与窗口）仍拥有 `com.nokia.calc`；直接向
   `/org/maemo/m` 发送 `com.nokia.MApplicationIf.launch` 方法调用既无回复也不抬升窗口，
   第二次点击 Home 图标或再次 launch 也没有新的 invoker 授权。同一会话内的探针显示了区别：
   direct 路径上 `/org/maemo/m` 的 `org.freedesktop.DBus.Introspectable.Introspect`
   返回 XML，`launch` 调用返回方法回复；boosted 路径上两个调用都以 `NoReply` 超时。
   也就是说 boosted 应用的入站 D-Bus 分发完全没有应答，尚不涉及抬升窗口的细节。因此
   `reopened` 观察无法通过严格前台检查，诊断在此终止。
2. **Notes 输入。** 借助 `-showWindow` 绕行，Notes 可以打开原版 “Add your first note”
   画面与编辑器，boosted Notes 的进程/模块身份也通过校验；但 Maliit 键盘窗口始终
   `map=0`（同一诊断的 direct 路径会映射键盘），因此没有按键能进入 Notes：英文键盘
   探测停在保存文本检查，中文拼音探测也无法验证。若不加 `-showWindow`，Notes 窗口
   经该链根本不会出现。

由于这两个受阻项，本阶段**未被接受**，PR 保持草稿状态。这里没有任何设备侧结论：它仍是
QEMU 实验。

## 尚未覆盖

- 共享主题（PR 2.2）：本模式仍使用 `-local-theme` 与 `QT_GRAPHICSSYSTEM=raster`；
  splash 与动画交接（PR 2.3）保持关闭。
- E booster 应用、`--type=e` 以及 Calculator/Notes 之外的任何应用。
- 中文 Notes 输入/保存（受上述键盘缺失阻塞）。
- 性能成对测量：本阶段尚无 READY/冷启动/热恢复的成对计时；启动期间 Qt 预热开销未在此测量。
- 物理显示/输入行为、帧率、持久 profile 与非快照使用。
