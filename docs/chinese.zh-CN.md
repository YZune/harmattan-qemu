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

## 有界诊断验证的内容

| 范围 | 检查 |
| --- | --- |
| 资源身份 | 十九个原版文件的 SHA-256 与固定清单一致；缺失或被替换会同时在客体和宿主验证器中失败。 |
| 语言与 GConf | 设置后回读的 GConf 值精确一致；`meegotouchhome`、`mcompositor`、`mthemedaemon`、`sysuid`、`meego-im-uiserver` 与 `notes` 的 `/proc/<pid>/environ` 中 `LANG` 和 `LC_ALL` 均为 `zh_CN`；locale archive 列出 `zh_CN`；`locale` 命令成功且无缺失 locale 警告。 |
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
- 有界诊断使用一次性快照。持久档案、Cocoa 交互使用、Linux 离屏路径及跨启动恢复中文会话均未单独验收。
- 本阶段不需要修改 QEMU 或 DGLES 源码；验证所用可执行文件是周边回归已经使用的既有 Cocoa-interaction 构建。

## 实现

- [chinese-guest.sh](../scripts/harmattan-qemu/chinese-guest.sh)：客体侧资源检查、GConf 选择、locale 报告、字体/引擎证据与搜狗映射报告。
- [arm64-chinese.py](../scripts/harmattan-qemu/arm64-chinese.py)：宿主侧资源摘要、状态验证器、拼音/Notes 流程、像素基准与帧描述。
- [diagnose-shell-guest.sh](../scripts/harmattan-qemu/diagnose-shell-guest.sh) 与 [diagnose-arm64-shell.py](../scripts/harmattan-qemu/diagnose-arm64-shell.py)：`N00_UI_CHINESE` 设置，以及 `--chinese`、`--exercise-pinyin` 和 `chinese-state` 证据检查点。
- [run-arm64-ui.sh](../scripts/harmattan-qemu/run-arm64-ui.sh)：`HARMATTAN_UI_CHINESE` 与 `--chinese-headless-diagnostic`。
- [test_arm64_chinese.py](../scripts/harmattan-qemu/tests/test_arm64_chinese.py)：对语言、资源、locale、字体、进程环境、搜狗进程归属、已保存文本和像素基准的合成负向测试。

宿主、源码摘要、命令、测试数量、客体内运行结果和未验证范围见 [chinese-validation.json](chinese-validation.json)。
