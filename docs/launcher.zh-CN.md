# 原版 PR1.3 启动服务与 M Booster —— 草稿阶段

[English](launcher.md) · [构建](building.zh-CN.md) · [状态](status.zh-CN.md) · [验证记录](launcher-validation.json)

这是一个进行中的可选实验。它在当前 QEMU 客户机中恢复原版 PR1.3 的
`invoker → applauncherd → M/E Booster → 应用` 启动链，不改变默认的
direct-invoker 路径。**Calculator 与中文原版模式诊断均已端到端通过。原版模式下英文 Notes
键盘探针现在能弹出 Maliit 键盘并通过全部输入、保存、回读与像素检查；但严格的键盘
显示/隐藏运动门禁仍会失败——每次转场都有一段全黑闪烁，因此本阶段尚未被接受**：
详见[已验证与受阻项](#已验证与受阻项)。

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

## 仅 QEMU 使用的启动器适配器

在该内核/用户空间组合上，原版 invoker 会因 `Security credential check failed`
中止：真实设备使用的 Aegis 启动授权不可用。`n00-launcher-compat.so` 只预加载到
**applauncherd**（不加载到 invoker），是链中唯一的 QEMU 专用部分，只做两件范围很窄
的事：

1. **凭证授予**——将 `applauncherd-launcher::access` 重定向为 `UID::user`；为同
   UID 且 `/proc/<pid>/exe` 为 `/usr/bin/invoker` 的对端实现 `creds_getpeer`，并只
   为 `/usr/bin/calc` 和 `/usr/bin/notes` 放行 `creds_confine2`；记录
   `N00_LAUNCHER_COMPAT event=invoker value=<pid> [exe_md5=<md5>]` 与
   `N00_LAUNCHER_COMPAT event=app name=<calc|notes> value=<pid>`。
2. **给预热的 MApplication 使用本地主题**——拦截两个 `MTheme` 构造函数入口，把
   M booster 预热缓存 MApplication 时使用的 `MTheme::RemoteTheme`（ARM 默认值）改为
   `MTheme::LocalTheme`。direct invoker 通过 `-local-theme` 得到同一个本地主题；见
   [快照内的启动参数与预热的 MApplication](#快照内的启动参数与预热的-mapplication)。

`LD_PRELOAD` 会被 fork 出来的 boosted 应用继承，因此适配器也会映射到应用进程中。
两项受审查的 confinement 请求处理完毕后，凭证侧不再拦截：应用进程中之后的所有
`creds_*` 调用都转发给真正的 `libcreds.so.2`，应用自身的凭证使用保持原样。只有上面
的 invoker/守护进程交互被适配。single-instance 激活 invoker 会在宿主再次检查前退出，
因此 invoker 审计行会携带锁定的可执行文件摘要。

任何被拒绝的凭证/约束请求、意外事件名、并非存活锁定 invoker 的 invoker PID，或为
其它 PID 发放的应用授权都会导致验证失败。适配器并不替代 Aegis，也不模拟真实设备的
安全模型，只是两个应用范围内的受限实验。`launcher-compat-guest.c` 由
`build-launcher-compat.sh` 生成 ARMv7 构建，并登记在发布用预构建 helper 清单中。

## 快照内的启动参数与预热的 MApplication

PR1.3 的 `.desktop` 与 D-Bus `.service` Exec 行尚未带有本 480×864 QEMU 画面所需的
local-theme 选项（共享主题属于下一阶段）。guest 设置只向以下四个快照内文件追加
`-local-theme`：

- `/usr/share/applications/calc.desktop`
- `/usr/share/dbus-1/services/com.nokia.calc.service`
- `/usr/share/applications/notes.desktop`
- `/usr/share/dbus-1/services/com.nokia.notes.service`

Qt 图形系统**不**通过 `-graphicssystem` 参数传入。applauncherd 环境已带有
`QT_GRAPHICSSYSTEM=raster`（以及 `M_FORCE_LOCAL_THEME=1`），Qt 对预热的 MApplication
和 boosted 应用都会读取它。这一点很重要：`MComponentCachePrivate::canUseCachedApp()`
把 `-graphicssystem` 当作“额外参数”——带这个参数时，Notes/Calculator 会在 M booster
交接之后丢弃预热的 MApplication 并重新构造一个 QApplication。这会销毁预热阶段的
事件分发器，而 QtDBus 会话总线 socket notifier 正挂在它上面；新的 `MInputContext`
通过旧连接发出 Maliit 地址查询，却收不到回复（25 s 超时加上 6 s 重试，使首个可用
连接推迟到编辑区点击后约一分钟），所以第一次 `showInputMethod()` 是空操作。让缓存
被复用则保留预热的 MApplication、它的 QtDBus 分发和已连好的输入上下文：现在点击
编辑区第一次就能弹出键盘（`run.Ou8nhs`）。

复用路径有一个副作用，由适配器的主题 shim 修正：缓存中的 `MTheme` 实例是在预热时
以 `MTheme::RemoteTheme`（ARM 默认值）创建的，而 `MComponentData::reinit()` 在复用
路径上会解析 `-local-theme` 参数，却不把解析出的 theme service 应用到已有 MTheme
上。本 QEMU 环境无法提供远程主题的 pixmap，窗口会画成红色“无效 pixmap”填充。在
`MTheme` 构造时强制 `LocalTheme`，boosted 应用就得到与 direct invoker 用
`-local-theme` 创建的相同的本地 Blanco 主题。

两处已记录的绕行共同完成应用分发：

- `calc.desktop` 在快照内追加 `--single-instance --wait-term` 并删除
  `X-Maemo-Service=com.nokia.calc` 行。否则 Home 会使用 MApplication 的 D-Bus
  `launch` 调用，而 boosted 进程对此无回复；改用原版 invoker 的 `--single-instance`
  选项后，由锁定的 `single-instance` 插件通过 X11 `_NET_ACTIVE_WINDOW` 抬升已有的
  Calculator 窗口并保持其 PID。
- `notes.desktop` 同样在快照内追加 `--single-instance` 并删除
  `X-Maemo-Method=...openNote` 行，使 Home 像 Calculator 一样直接执行其 Exec 行，
  而不是调用 notes 服务。Notes 服务 Exec 行追加 `-showWindow`，否则经原版链的
  D-Bus `openNote` 激活请求无法使 Notes 窗口出现。

同一 QEMU 适配还包括两处环境细节：

- 守护进程获得 `DBUS_STARTER_BUS_TYPE=session` 与
  `DBUS_STARTER_ADDRESS=unix:path=/tmp/n00-shell-session-bus`，因为 applauncherd
  不会转发 invoker 收到的激活标记；
- 为 UID 29999 创建原版 single-instance 插件预期的 `/var/run/single-instance-locks`
  （0700）与 `/var/run/applauncherd.lock`（0600）。

## 运行

以下命令已作为可选模式实现，不属于默认回归集合。Calculator 与中文会话已通过；
英文 Notes 探针现在能弹出键盘并通过功能检查，但仍会在下面描述的键盘转场门禁处失败：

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
| 默认路径 | 通过——原版模式观察会拒绝 direct `/usr/bin/invoker` 片段，原有 `--usability-headless-diagnostic`（键盘、Notes 保存、Calculator 转场，以及同样的 Notes 重按恢复检查）保持通过（`run.1UwSGh`：`PASS: original keyboard, Notes, Calculator transitions and GPU`，运动门禁 `black_free=True`）。 |
| 经原版链的 Notes | 部分通过——boosted Notes（`run.MZkelD` 中 PID 492，`run.Ou8nhs` 中 PID 493）打开原版 “Add your first note” 画面与编辑器；点击编辑区后 Maliit 键盘窗口（`00a00002`）映射（`map=2`），探针输入 `Qemu` 并测得真实文本响应与 Backspace，保存的笔记从真实 Notes 数据库回读（`51656D75`），大写/小写/符号/重开键盘像素哈希与锁定布局一致，弹窗带干净，每个阶段的原版启动器/Notes 身份检查都通过。 |
| Notes 同实例恢复 | 通过——键盘探针返回 Home 后再次点击 Notes 图标，经原版 invoker → applauncherd → `--single-instance` 链：同一个 boosted Notes 进程（`run.MZkelD` 中 PID 492）和同一个 X11 窗口（`00e00002`，`map=2`，864×480）回到前台，没有出现第二个 Notes 进程或窗口，保存的文本 `51656D75` 仍在真实 Notes 数据库中，且恢复观察的启动器状态通过 `validate_app_block`（新增第二个适配器 invoker 事件：PID 4226，锁定可执行文件摘要）。随后探针滑回 Home 以执行 Calculator 转场。默认 direct 路径同样校验了这次重按（`run.1UwSGh` 中 PID 605、窗口 `01000002`）。 |
| Notes 键盘显示/隐藏转场 | 失败——严格的 show/hide 运动门禁在 `run.MZkelD` 的四个转场中都发现全黑帧：show 18 个采样 / 0.27 s，hide-save 5 / 0.05 s，show-again 28 / 0.37 s，hide-cancel 5 / 0.06 s（direct 基线 `run.8pLBxg`、`run.WFfsA7`：0 个）。黑色帧是 Notes 页面转场动画刚结束时、光标与键盘出现之前出现的整屏清空，随后前一帧又回来。原因尚未查明。 |
| 中文启动器运行 | 通过——`run.O71Qat`：原版启动器、System UI 字体、中文 locale/catalog 与 Sogou 拼音均在原版模式下完成校验；Maliit 键盘在全部 7 个拼音阶段映射，布局切换、候选与上屏正常，保存的笔记从真实 Notes 数据库回读为“你好”，每个阶段的启动器身份块通过，最终返回原版 Home 画面。 |

本稿中仍受阻的项：

1. **键盘显示/隐藏的全黑闪烁。** 键盘能够出现，所有输入/保存/像素/身份检查都通过
   （中文拼音探针也端到端通过），但 direct 路径以 0 个黑采样通过的英文探针转场门禁，
   在这里每次键盘转场都报全黑帧。门禁仍保持严格。

目前证据对 show 路径根因的说明：

- 在 Exec 行带 `-graphicssystem raster` 时（本次修改之前的状态），在真实诊断中加入
  临时探针动态库后，记录到点击编辑区之后的完整客户端路径：
  `MInputContext::setFocusWidget(view)` → `activateContext` +
  `updateWidgetInformation` → `QApplication::inputContext`/`focusWidget` →
  `MInputContext::setFocusWidget(view)` →
  `MInputMethodState::requestSoftwareInputPanel` →
  `Maliit::requestInputMethodPanel` → `MInputContext::filterEvent`（类型 199）→
  `GlibDBusIMServerProxy::showInputMethod`；但 show 入口之后没有
  `dbus_connection_send`，D-Bus-glib 的地址回复在点击后约 25–50 s 才到达。原因是重建
  的 QApplication：它新的 event dispatcher 并不拥有预热时创建的 QtDBus 会话总线
  `QSocketNotifier`，所以回复一直未能及时分发。
- 去掉 `-graphicssystem` 参数后，缓存 MApplication 被保留（`MComponentCache` 复用
  路径）。M booster 预热时创建的 `MInputContext`（已连接到公告的 Maliit 私有总线）
  在编辑器获得焦点时仍存活；第一次点击的 `showInputMethod()` 成功发送并弹出键盘。
  加上 `MTheme` shim 后，原来的本地 Blanco 主题恢复（标题栏、Save、`+` 图标），不再
  出现远程主题 pixmap 失效造成的红色占位填充。
- 每次键盘转场把整屏清成黑色 0.05–0.39 s 的原因仍未知。两种模式下 IME 服务完全
  相同；每次观察时 Notes、键盘与 pid-0 覆盖窗口的 X11 几何/映射状态都与 direct 基线
  一致。
- 临时合成器跟踪探针（预加载在 matrices 辅助库旁的 LD_PRELOAD；实验后已还原）拦截了
  原版合成器的非虚函数入口（`MCompositeManagerPrivate`/`MCompositeWindow`/
  `MTexturePixmapItem` 等）以及 `glClear` 帧起始。在 direct 基线与原版运行中，每个
  键盘阶段的合成器状态序列完全相同（`SETVISIBLE` 切换、unredirect/redirect、
  `ENABLE_COMPOSITING`、覆盖层显示/隐藏、动画结束、direct-FB 渲染）：点击编辑区后
  两种运行都短暂让合成器把屏幕交给全屏窗口的 direct FB 渲染，页面转场期间没有任何
  合成器场景帧。因此全黑帧不是合成器清屏、覆盖层切换、display-off 或动画辅助库造成
  的。原版运行中编辑器先无光标约 0.1 s，随后整屏黑约 0.3 s，同一帧恢复后键盘出现；
  direct 基线则立即出现光标，键盘出现得更晚。剩余差异在该 direct 渲染区间里的应用
  /输入法时序。

关于更早观察的更正：一个没有启动虚拟方向提供器的简化探针脚本（屏幕保持旋转，键盘
探针坐标的点击根本没点中）曾让人以为 show 路径从未到达。那些观察予以撤回。（另外，
曾尝试拦截 `QApplication::notify`，但会让 M booster 预热停滞，已移除。）

由于转场闪烁，本阶段仍**未被接受**，PR 保持草稿状态。这里没有任何设备侧结论：它仍是
QEMU 实验。

## 尚未覆盖

- 共享主题（PR 2.2）：本模式仍使用 `-local-theme` 与 `QT_GRAPHICSSYSTEM=raster`；
  splash 与动画交接（PR 2.3）保持关闭。
- E-booster 应用、`--type=e`，以及 Calculator 与 Notes 之外的任何应用。
- 性能配对：本阶段尚无 READY / 冷启动 / 热恢复配对计时；启动期间的 Qt 预热开销未在
  此测量。
- 物理显示/输入行为、帧率、持久化配置与非快照使用。
