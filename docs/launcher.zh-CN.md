# 原版 PR1.3 启动服务与 M Booster

[English](launcher.md) · [构建](building.zh-CN.md) · [状态](status.zh-CN.md) · [验证记录](launcher-validation.json)

这是一个可选实验。它在当前 QEMU 客户机中恢复原版 PR1.3 的
`invoker → applauncherd → M/E Booster → 应用` 启动链，不改变默认的
direct-invoker 路径。**原版模式的 Calculator、英文 Notes 与中文 Sogou 拼音诊断均已端到端
通过**，包括严格的键盘显示/隐藏与 Calculator 转场运动门禁：详见[已验证](#已验证)以及
[键盘闪烁与 Calculator 冷启动间隙的解决](#已解决键盘显示隐藏闪烁与-calculator-冷启动黑屏间隙)。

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
编辑区第一次就能弹出键盘（较早的 `run.Ou8nhs`，早于显示交接）。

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

以下命令已作为可选模式实现，不属于默认回归集合。原版模式下 Calculator、英文 Notes
与中文搜狗拼音诊断均已端到端通过：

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

原版启动器会改写快照内的 invoker 与应用入口，因此 shell 启动器与 Python 控制器都会
在打开或创建任何档案/运行目录之前拒绝持久化档案：`HARMATTAN_UI_LAUNCHER=original`
不能与 `HARMATTAN_USER_PROFILE` 同时使用（锁屏开启或关闭均如此）。请使用一次性快照。
每个英文、中文与恢复观察也必须恰好带有一个 `N00_X11_INSPECT_OK` 完成标记；X11 检查器
返回非零状态时命令会在 Notes 数据库读取之前失败。映射的 Notes 与 Calculator 窗口先按
PID 与 WM_CLASS 统计（包括 `864x480+-8+0` 这类带符号/负偏移的几何），再检查精确的 XID、
864×480 几何、前台与堆叠顺序：每次观察要求恰好一个映射且受管的窗口，未映射辅助窗口不计入。
对 Notes 还校验受管客户端堆叠顺序（自底向上）：Notes 激活时必须位于 Home 之上，`returned`
时 Home 必须位于 Notes 之上，原版与 direct 模式均如此；输入法窗口在输入时可以留在 Notes 之上。
审计历史在同一个应用审计周期的全部观察上检查（键盘周期在 Calculator 周期开始前结束）：
恰好一个匹配的 `event=app` 授权；首次观察恰好为一个 invoker 激活加该授权；之后的观察必须
按精确前缀扩展有序的不可变 `(event, name, value, exe_md5)` 列表。只有重按可以新增一个
invoker 事件，且其 PID 必须为正、此前从未在该审计周期出现过（既不在审计事件中，也不在更早
观察的存活 invoker 进程中；每个周期的初始快照也计入该存活集合：Calculator 的 `before` 状态
与 Notes 的启动器启动状态中已存活的 invoker PID 即使尚无审计事件也会被纳入），并且不得与
boosted 应用、守护进程、booster 或 Home 的 PID 冲突；
仍在运行的 Home PID 即使带有锁定摘要也不能充当已退出 invoker。短命 invoker 可以在一个采样
中存活、到下一个采样已退出（`live` 由每个采样单独推导，不属于不可变历史），但每个采样仍
校验存活进程身份与已退出 invoker 的摘要证据。

## 已验证

已记录运行中的验证结果（见[验证记录](launcher-validation.json)）：

| 项目 | 结果 |
| --- | --- |
| 启动身份 | 通过——守护进程 + e/m/q/d booster、M booster 中的 Qt 预热、booster→daemon 的 PPID、锁定二进制、`/tmp/boost*` socket、点击前无应用。 |
| Calculator 冷启动 | 通过——Home 图标点击经由原版 invoker（适配器授权）→ applauncherd → M booster。boosted PID/exe（`applauncherd.bin`）、应用模块映射、同一 PID 与 X11 窗口归属通过校验；`ZERO_RGB` 与锁定的原版 Calculator 画面一致。 |
| Calculator `2 + 3 = 5` 与返回 | 通过——`FIVE_RGB` 锁定画面一致，边缘滑动返回原版 Home 画面。 |
| Calculator 同实例恢复 | 通过——返回 Home 后点击 Calculator 图标会启动第二个原版 invoker，快照的 `--single-instance` 路径由锁定的 single-instance 插件抬升已有窗口（`01000002`，PID 仍为 502）。激活 invoker（PID 2556；联合运行中为 6040）会记录带锁定可执行文件摘要的事件，且在有序 invoker 历史中必须是一个新的独立事件；它可以在 `reopened` 采样时仍存活、到 `final` 时已正常退出，只要每个采样的进程证据有效且不可变审计字段一致。最后的边缘滑动返回 Home。 |
| 默认路径 | 通过——原版模式观察会拒绝 direct `/usr/bin/invoker` 片段，原有 `--usability-headless-diagnostic`（键盘、Notes 保存、Calculator 转场，以及同样的 Notes 重按恢复检查）保持通过（`run.vcyim2`：`PASS: original keyboard, Notes, Calculator transitions and GPU`，运动门禁 `black_free=True`）。 |
| 持久化档案防护 | 通过——锁屏关闭时，`--launcher-headless-diagnostic` 配合 `HARMATTAN_USER_PROFILE` 会在运行目录创建前被 shell 启动器以退出码 2 拒绝；`--launcher original --profile ...` 会在输出目录或档案打开前被 Python 控制器以退出码 2 拒绝。临时档案树的字节、权限与 mtime 均保持不变；direct 启动器不受此防护影响。 |
| X11 检查失败传播 | 通过——`keyboard-inspect` 直接调用 `inspect_keyboard_notes`，该函数在数据库读取之前返回 `perl /tmp/n00-shell-x11.pl` 的退出状态；宿主桩脚本以真实客体 shell 源码运行部分 X11 报告并退出 17，观察到退出 17、数据库辅助程序未运行、也未输出启动器状态。英文、中文与恢复验证器都要求每次观察恰好一个 `N00_X11_INSPECT_OK`。 |
| 不可变 invoker 历史 | 通过——同一审计周期的全部观察都按有序不可变审计事件比较：恰好一个匹配的 `event=app` 授权，首次观察恰为一个 invoker 激活加该授权，之后的观察必须按精确前缀扩展；只有重按新增一个 invoker 事件，且其 PID 为正并在该周期内从未出现（Notes 1040 → 1040 + 4109；Calculator 4851 → 4851 + 6040）。更早观察中的存活 invoker 进程 PID 及该周期初始快照（Notes 启动器启动状态、Calculator `before`）中的存活 invoker PID 会与审计事件一并跟踪：重按 PID 若在首个审计事件之前已作为 invoker 进程运行则失败；每个采样的 invoker 身份都排除 Home PID（带锁定摘要但使用仍在运行的 Home PID 的已退出 invoker 事件会失败）。已验证 invoker 在 `reopened` 存活、`final` 已退出时通过（只比较 PID、事件顺序与可执行文件摘要等不可变字段）；缺失/重复/过期事件、重复授权、历史丢失、PID 重现、非法 PID、Home PID 冲突或篡改摘要对两个应用都会失败。Notes 与 Calculator 之间的审计周期会重置。 |
| Calculator 映射窗口证据 | 通过——Calculator 映射窗口与 Notes 共用同一助手，先按 PID/类统计再检查几何：第二个受管的映射 Calculator 窗口（`854x480+0+0`、`864x480+-8+0`、`864x480+0+-8`、`480x864+0+0`）会被拒绝，即使原 XID 仍保持焦点与置顶；单一错误几何窗口、未受管窗口和错误堆叠顺序会被拒绝；未映射辅助窗口不计入。 |
| Notes 映射窗口统计 | 通过——映射的 Notes 窗口先按 PID/类统计（包括 `864x480+-8+0`、`864x480+0+-8` 等负偏移），再检查几何：每次观察恰好要求一个映射且受管的 Notes 窗口，随后校验其 ID、864×480 几何与前台状态。同时校验检查器的受管客户端堆叠顺序：Notes 激活时位于 Home 之上、`returned` 时 Home 位于 Notes 之上，覆盖英文、中文、原版恢复与 direct 恢复；输入法窗口输入时可以留在 Notes 之上；仅交换 Home/Notes 顺序而保持 active XID 不变会被拒绝。第二个不同尺寸或偏移的映射 Notes 窗口会被拒绝（`duplicate Notes window`）；未映射的辅助窗口不计入。 |
| 经原版链的 Notes | 通过——boosted Notes（`run.fQaCZH` 中 PID 510）打开原版 “Add your first note” 画面与编辑器；点击编辑区后 Maliit 键盘窗口（`00a00002`）映射（`map=2`），探针输入 `Qemu` 并测得真实文本响应与 Backspace，保存的笔记从真实 Notes 数据库回读（`51656D75`），大写/小写/符号/重开键盘像素哈希与锁定布局一致，弹窗带干净，每个阶段的原版启动器/Notes 身份检查都通过。 |
| Notes 同实例恢复 | 通过——键盘探针返回 Home 后再次点击 Notes 图标，经原版 invoker → applauncherd → `--single-instance` 链：同一个 boosted Notes 进程（`run.fQaCZH` 中 PID 510）和同一个 X11 窗口（`00e00002`，`map=2`，864×480）回到前台，没有出现第二个 Notes 进程或窗口，保存的文本 `51656D75` 仍在真实 Notes 数据库中，且恢复观察的启动器状态通过 `validate_app_block`（新增第二个、独立的适配器 invoker 事件：PID 4109，锁定可执行文件摘要）。随后探针滑回 Home 并关闭 Notes 以执行 Calculator 转场。默认 direct 路径同样校验了这次重按（`run.vcyim2` 中 PID 621、窗口 `01000002`）。 |
| Notes 键盘显示/隐藏转场 | 通过——启用显示交接（见下文）后，严格的 show/hide 运动门禁在 `run.fQaCZH` 的四个转场中均为 0 个黑采样：show 0/422，hide-save 0/270，show-again 0/274，hide-cancel 0/191（最大非黑像素约 25k / 414720）。 |
| Calculator 转场（原版模式） | 通过——原版启动器的 Calculator 转场探针在 `run.fQaCZH` 的四个阶段都有中间帧且 0 个黑采样：`open` 0/369，`return` 0/131，`restore` 0/98，`final` 0/131。整次运行以 `PASS: original keyboard, Notes, Calculator transitions and GPU` 结束。 |
| 中文启动器运行 | 通过——`run.S33vGl`（已启用显示交接）：原版启动器、System UI 字体、中文 locale/catalog 与 Sogou 拼音均在原版模式下完成校验；Maliit 键盘在全部 7 个拼音阶段映射，布局切换、候选与上屏正常，保存的笔记从真实 Notes 数据库回读为“你好”，每个阶段的启动器身份块通过，最终返回原版 Home 画面。 |

## 已解决：键盘显示/隐藏闪烁与 Calculator 冷启动黑屏间隙

本阶段早先的草稿在严格的键盘 show/hide 运动门禁上失败：每次转场都有全黑帧
（show 18–20 个采样，hide-save 5–7 个，show-again 26–29 个，hide-cancel 4–5 个；
direct 基线为 0），并且 Calculator 冷启动在 Home 滑出后有约 0.55 s 的黑屏间隙。
两者均已解决；复审后的记录运行 `run.fQaCZH` 通过所有门禁：

- **键盘显示/隐藏。** 在软件 Xorg 上，全屏自合成的 Maliit 输入法窗口出现时，合成器的
  map 处理会先把应用窗口改为重定向再映射 IM 窗口，而不调用
  `showOverlayWindow(true)`；IM 窗口 unmap 后，应用窗口仍保持重定向，直到
  `possiblyUnredirectTopmostWindow()` 运行。两个间隙里 X 服务器都会暴露并绘制黑色
  根窗口。这正是既有显示交接适配（`compositor-handoff-guest.c` 与
  `compositor-input-handoff-guest.c`）要解决的问题，默认可用性诊断也已用
  `--display-handoff on` 启用它；新的启动器诊断之前没有传这个选项。
  `--launcher-headless-diagnostic` 和 `--launcher-chinese-headless-diagnostic` 现在也
  启用显示交接：严格的运动门禁在四个转场中均为 0 个黑采样（`run.fQaCZH`：
  show 0/422，hide-save 0/270，show-again 0/274，hide-cancel 0/191），
  覆盖层交接完成 11 对，Maliit 窗口的输入交接完成 2 次（`N00_COMPOSITOR_INPUT_HANDOFF_*`）。
  临时合成器跟踪探针（预加载在 matrices 辅助库旁；已还原）此前已表明原版与 direct
  运行的合成器状态序列相同，排除合成器清屏、覆盖层切换、display-off 或动画辅助库。
- **Calculator 冷启动。** 原版 `calc.desktop`（以及两个 `.service` 条目）带有
  `--splash <path>` 参数。使用原版 invoker 时，原版 applauncherd 会把原版 MeeGoTouch
  splash 发布给合成器；在没有后续阶段 splash 适配的情况下，画面在 boosted Calculator
  首次绘制前会黑屏约 0.55 s。splash 不在本阶段范围，因此快照内的 Exec 行现在会去掉
  splash 参数，其余原版启动契约不变。之后 Calculator 转场探针在四个阶段都有中间帧且
  0 个黑采样（`open` 0/369，`return` 0/131，`restore` 0/98，`final` 0/131）。
- 键盘阶段结束后，探针会从 Home 再次点击 Notes 图标（单实例恢复），然后关闭 Notes
  并只清除键盘阶段记录的适配器审计行，使 Calculator 转场从初始启动器状态开始
  （applauncherd 与四个预热 booster 保持运行）。

关于更早观察的更正：一个没有启动虚拟方向提供器的简化探针脚本（屏幕保持旋转，键盘
探针坐标的点击根本没点中）曾让人以为 show 路径从未到达。那些观察予以撤回。（另外，
曾尝试拦截 `QApplication::notify`，但会让 M booster 预热停滞，已移除。）

这里没有任何设备侧结论：它仍是 QEMU 实验。

## 尚未覆盖

- 共享主题（PR 2.2）：本模式仍使用 `-local-theme` 与 `QT_GRAPHICSSYSTEM=raster`；
  原版 splash 保持关闭（快照内的 Exec 行去掉原版 `--splash` 参数），PR 2.3 的
  splash/动画交接不在本阶段范围；已有的 QEMU 显示交接在启动器诊断中启用。
- E-booster 应用、`--type=e`，以及 Calculator 与 Notes 之外的任何应用。
- 性能配对：本阶段尚无 READY / 冷启动 / 热恢复配对计时；启动期间的 Qt 预热开销未在
  此测量。
- 物理显示/输入行为、帧率与非快照使用；原版启动器会在打开档案前拒绝
  `HARMATTAN_USER_PROFILE`。
