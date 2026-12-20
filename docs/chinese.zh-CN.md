# 简体中文与搜狗拼音

[English](chinese.md) · [构建](building.zh-CN.md) · [状态](status.zh-CN.md) · [验证记录](chinese-validation.json)

这一阶段把 harmattan-native 的 PR1.3 简体中文会话移植到 QEMU 客体路径。准备好的 PR1.3 根文件系统原本就包含锁定过的原版中文资源；本次改动恢复语言、字体和键盘选择，并在模拟器 480×864 显示面上端到端跑通原版搜狗拼音路径。后续 Native 的 applauncherd/booster、splash 交接、MCE、480×854 画布和 GLES 运行时工作尚未包含在内。

| 简体中文 Home | Notes 中的搜狗拼音候选 |
| --- | --- |
| ![显示简体中文标签的原版 Harmattan Home](screenshots/chinese-home.png) | ![Notes 中在原版搜狗拼音布局输入 nihao 并显示「你好」候选](screenshots/chinese-pinyin.png) |

两张图片都是下方有界诊断中直接导出的 480×864 QMP 截图，未作修改；采集来源见[截图说明](screenshots/README.zh-CN.md#简体中文截图2026-12-20)。

## 会话选择的内容

客体启用与 harmattan-native `WITH_CHINESE` 会话相同的 PR1.3 语言设置：

- GConf `/meegotouch/i18n/language` 为 `zh`；`lc_time`、`region`、`lc_numeric`、`lc_monetary`、`lc_collate` 为 `zh_CN`，时间采用 24 小时制。
- `/meegotouch/inputmethods/onscreen/enabled` 使用原版两项列表 `[libmeego-keyboard.so,en_gb.xml,libmeego-keyboard.so,zh_cn_pinyin.xml]`。英语布局保持第一位；通过原版键盘上的横向滑动切换到拼音布局。
- 原版 UI 进程和 Notes 通过客体的 `su user` 环境继承 `LANG=zh_CN` 与 `LC_ALL=zh_CN`。`gconfd-2` 按 PR1.3 和 harmattan-native 的方式在主题服务启动前于系统总线启动。
- GConf 选择不会写入档案的已保存设置。`gconfd-2` 使用 `/tmp/n00-chinese-gconf` 下的会话私有源，通过带标记的 `/root/.gconf.path` 条目选中（守护进程的 `$(HOME)` 展开按 passwd 主目录 `/root` 解析，不受覆盖后的 `HOME` 影响）。正常退出时 `chinese-cleanup` 删除该标记；中断运行留下的旧标记会在下次 bootstrap 清理。因此中文模式开启期间的任何 GConf 偏好改动只属于会话，退出时丢弃。
- 使用未经修改的原版字体与翻译资源：`MHei18030C5.ttf`、`libmeegosogou.so`、十六个 `*_zh.qm` 翻译文件以及 `zh_cn_pinyin.xml`。locale archive 中存在 `zh_CN` 条目；Fontconfig 的中文回退列表包含 MHei 字体家族。默认 `sans-serif` 匹配仍是 Nokia Pure Text，QEMU 没有替换字体栈。

共锁定十九个资源摘要。前六个正是 harmattan-native 中文资源表锁定的文件；其余是本路径所需的额外 UI 翻译文件和原版拼音布局。

## 运行

交互使用保持正常的就绪检测和原生窗口。中文会话为显式启用，并要求原版 Maliit 键盘：

```sh
HARMATTAN_UI_CHINESE=on sh scripts/harmattan-qemu/run-arm64-ui.sh
```

打开 Notes，点击便签正文，在原版键盘上向左滑动进入拼音布局。输入拼音，点选候选词并按「保存」。默认启动仍为英语。

有界诊断在不打开窗口的情况下运行同一会话，通过 QMP 驱动原版触摸路径后退出：

```sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-headless-diagnostic
```

它会创建被 Git 忽略的运行目录（例如 `extracted/qemu-arm64-port/run.XXXXXX/`），其中包含 `ui/chinese-result.json`、`ui/chinese-frames.json`、`ui/serial.log` 及 `ui/pinyin-*.png` 截图。通过时打印 `PASS: Chinese session, original fonts and Sogou Pinyin`。本机连续记录的两轮包含启动和完整 Notes 流程，分别耗时 81 秒和 83 秒。

拼音探针中的每条客体命令都会在完成标记前单独输出退出状态标记；非零状态、缺失或重复标记都会终止探针。`chinese-result.json` 只在 QEMU 退出后才最终定稿：`passed` 要求退出码为零、六个客体 shell 阶段全部为零、严格的 System UI 宿主图形检查通过（`faults=0`、`rejects=0`、`workers=joined`）且功能检查成功。非零退出、阶段失败、GPU 故障/拒绝或 worker 未回收都会保持 `passed=false` 并写入 `error`。

持久档案行为有独立的上/下（on → off）回归：

```sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-profile-diagnostic
```

它在同一个私有档案上运行正常交互启动器三次：基线运行先写入之前的偏好（`language=en` 和键盘列表 `[libmeego-keyboard.so,en_gb.xml,libmeego-keyboard.so,ru.xml]`），然后中文开启，再中文关闭。运行目录下生成 `chinese-profile/chinese-profile-result.json` 和三张 `*-home.png` 截图。通过时打印 `PASS: Chinese on -> off restores previous language, keyboard layouts and English Home.` 由于持久档案属于交互生命周期功能，该回归需要支持 Cocoa 的宿主。

## 有界诊断验证的内容

| 范围 | 检查 |
| --- | --- |
| 资源身份 | 十九个原版文件的 SHA-256 与固定清单一致；缺失或被替换会同时在客体和宿主验证器中失败。 |
| 语言与 GConf | 设置后回读的 GConf 值精确一致；`meegotouchhome`、`mcompositor`、`mthemedaemon`、`sysuid`、`meego-im-uiserver` 与 `notes` 的 `/proc/<pid>/environ` 中 `LANG` 和 `LC_ALL` 均为 `zh_CN`；locale archive 列出 `zh_CN`；`locale` 命令成功且无缺失 locale 警告。 |
| GConf 隔离 | 会话报告其私有 GConf 路径及持久语言/布局存储文件；`--chinese-profile-diagnostic` 验证之前的 `en` + `en_gb/ru` 偏好、中文开启、再中文关闭后恢复先前的有效值，且持久语言/布局文件未被修改。 |
| 进程身份 | 环境行按精确 PID 匹配已由 shell 报告（`meegotouchhome`、`mcompositor`、`mthemedaemon`）、System UI 所有者（`sysuid`）、原版 Maliit 所有者和 Notes 验证的进程。同名但不相关的进程、重复行或额外行都会失败。 |
| 客体命令状态 | 每条客体命令输出独立的零/非零退出记录和完成标记。完成后仅收到完成标记而退出状态失败的场景会被拒绝。 |
| 最终判定 | 只有 QMP 退出、QEMU 退出码为零、六个 shell 阶段均为零且严格 System UI 宿主 GPU 验证通过（`faults=0`、`rejects=0`、`workers=joined`）后才打印 PASS。功能成功本身不再设置 `passed`。 |
| 原版字体 | Fontconfig 的中文列表包含 `MHeiGB18030C-Medium`；字体文件摘要固定。 |
| 搜狗引擎 | 原版 `meego-im-uiserver` 进程已映射 `/usr/lib/meego-imengines/drivers/words/libmeegosogou.so`。其 PID、UID、可执行文件和键盘插件身份由既有 Maliit 验证器重新检查。 |
| 中文 Home 与 Notes | 480×864 显示面的固定像素区域显示中文 Home 标签、Notes 标题「备忘」及空状态文字「增加第一条备忘」。 |
| 拼音布局 | 键盘先显示原版英语布局，其固定区域与既有英语键盘哈希一致。滑动后键盘区域变为带候选词条的拼音布局。 |
| 输入与上屏 | 合成 QMP 触摸在原版键盘上依次按下 `n`、`i`、`h`、`a`、`o`。候选条显示原版搜狗候选（记录截图中为「你好」「你」「拟」「呢」）。点击第一个候选上屏「你好」，候选条清空，组成的文本与固定像素一致。 |
| 保存与数据库 | 点击「保存」把便签写入真实 Notes 数据库。只读 SQLite 检查程序报告一条 `Description` 为「你好」UTF-8 十六进制值的记录；Notes 进程全程保持相同 PID 与 `MInputContext` 映射。 |
| 返回 Home | 滑动返回 Home；除状态栏外的全部内容与稳定参考一致，允许状态栏时钟变化。 |

验证器固定保存的像素区域，而不是整帧哈希。状态栏时钟、便签时间戳和闪烁光标都在固定区域之外。QEMU 的像素基准按 480×864 显示路径重新采集，未复用 6T 的 480×854 像素参考。`chinese-frames.json` 记录该轮各区域哈希，便于以后显示改动时逐项核对。

## 范围与边界

- 本改动仅完成第一阶段。applauncherd、M/E booster、splash/动画交接、480×854 画布、多点触控任务切换、服务整合（MCE、DSME、通讯录、SmartSearch）、传感器及共享 GLES 工作仍不在此范围内。
- 已验证应用为 Home、Notes 和原版 System UI/Maliit。其余 PR1.3 中文翻译文件虽已安装并通过摘要检查，但本次未回放其应用路径。
- 仅覆盖原版英语和简体中文拼音屏幕键盘布局。繁体中文、手写、其他语言及物理硬件键盘均未验证。
- 输入使用既有 QMP 合成触摸路径：经模拟 MXT 设备、Xorg 和 mtev 进入 Maliit。不代表物理触摸、宿主输入法集成、延迟或 FPS。
- 有界拼音诊断使用一次性快照。单独的 `--chinese-profile-diagnostic` 覆盖同一个持久档案中的 GConf 隔离及先前语言/布局/Home 恢复；不覆盖持久 Notes/文件、跨启动恢复中文会话、Linux 路径或人工 Cocoa 交互。
- 本阶段不需要修改 QEMU 或 DGLES 源码；验证所用可执行文件是周边回归已经使用的既有 Cocoa-interaction 构建。

## 实现

- [chinese-guest.sh](../scripts/harmattan-qemu/chinese-guest.sh)：客体侧私有 GConf 源与清理、资源检查、locale 报告、字体/引擎证据与搜狗映射报告。
- [arm64-chinese.py](../scripts/harmattan-qemu/arm64-chinese.py)：宿主侧资源摘要、GConf/状态/PID/命令状态验证器、退出后结果定稿、拼音/Notes 流程、像素基准与帧描述。
- [diagnose-shell-guest.sh](../scripts/harmattan-qemu/diagnose-shell-guest.sh) 与 [diagnose-arm64-shell.py](../scripts/harmattan-qemu/diagnose-arm64-shell.py)：`N00_UI_CHINESE`、GConf 会话报告/写入、`chinese-cleanup`、`--chinese`、`--exercise-pinyin`、`chinese-state` 证据检查点及延后的拼音 PASS。
- [run-arm64-ui.sh](../scripts/harmattan-qemu/run-arm64-ui.sh)：`HARMATTAN_UI_CHINESE`、`--chinese-headless-diagnostic` 与 `--chinese-profile-diagnostic`。
- [smoke-arm64-chinese-profile.py](../scripts/harmattan-qemu/smoke-arm64-chinese-profile.py)：三次启动的持久档案上下（on → off）回归，验证先前语言/布局保留与 GConf 隔离。
- [test_arm64_chinese.py](../scripts/harmattan-qemu/tests/test_arm64_chinese.py)：对语言、资源、locale、字体、精确进程 PID、搜狗进程归属、已保存文本、像素基准、私有 GConf 隔离、客体命令状态与延后最终判定的合成测试。

宿主、源码摘要、命令、测试数量、客体内运行结果和未验证范围见 [chinese-validation.json](chinese-validation.json)。
