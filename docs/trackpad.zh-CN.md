# Cocoa 双指滚动

[English](trackpad.md) · [构建](building.zh-CN.md) · [验证记录](trackpad-validation.json)

全新 `--cocoa-interaction` 构建会将双指横向、纵向滚动映射到现有 guest 触摸屏。等待 `READY` 后，把指针放在 guest 屏幕或可交互的玻璃边缘上滑动。触摸由原始 Home、合成器和应用解释；松开双指时抬起触点，惯性与动画时序仍由 guest 决定。

适配器会消费已捕获手势后续的宿主惯性事件，避免第二次拖动。AppKit 增量已经包含用户的自然滚动设置。普通滚轮、没有手势阶段的精确滚动设备，以及按住 Command/Option/Control/Shift 的滚动继续走原有滚轮路径。双指静止接触不会产生点击。鼠标拖动和屏幕边缘手势仍可用。

输入仅限于焦点窗口中的 guest 视图，原有启动检查完成并释放输入保护后才能开始新手势。失焦、取消、缩放、更换 framebuffer/鼠标模式、暂停和实体鼠标按下都会释放合成触点。中断的手势不能从中途恢复。触点限制在屏幕内，到达边界不会自动抬起并重新按下。

可用 `HARMATTAN_UI_TRACKPAD=off` 对照之前的滚轮行为，默认值为 `on`。改动需要重新构建并启动，已有预览应用与运行进程不会自动更新。

## 实现与参考

`ports/qemu-n00/n00-trackpad.h` 管理手势状态，`qemu-9.1.3-n00-trackpad.patch` 在 UART 补丁之后接入 Cocoa 现有鼠标投递与中断路径。Linux 前端不使用此适配器。guest 库、手势与惯性滚动实现保持原样。

设计参考了 [HyperOS-AVD 的宿主适配](https://github.com/NEORUAA/HyperOS-AVD/blob/main/native/emulator_srgb.m)，查阅日期为 2026-11-10，Git blob 为 `753b104977cbbb06756a1fca406e9cf20e6faa5b`：将直接滚动阶段转成触摸，把惯性留给 guest。本实现直接集成到维护中的 QEMU 源码，使用 Harmattan 现有的坐标与启动约定。

## 验证工具与边界

使用 Python 3.12 或更新版本执行 `python3 -B -m unittest discover -s scripts/harmattan-qemu/tests -p 'test_cocoa_trackpad.py' -v`。原生 AppKit 测试覆盖阶段、缩放坐标、取消、布局/焦点变化、就绪门控、鼠标冲突、滚轮回退和惯性抑制。测试使用合成事件，不代表实体双指输入。

`scripts/harmattan-qemu/tests/post-trackpad-events.m` 是显式运行探针，用 `clang -framework Cocoa` 编译。参数依次为本任务运行的 `org.harmattan.qemu.n9` PID、全局屏幕 X/Y、每次事件 X/Y 增量、步数、毫秒间隔和结束方式（`end`、`cancel`、`momentum`、`hold`）。它拒绝其他应用身份，并在每次由系统路由的 CoreGraphics 事件前检查指定进程仍在前台、事件位置最上层的普通窗口仍属于该进程。本次运行中，直接按 PID 投递未建立滚动事件的 AppKit 窗口关联。环境必须已有事件投递权限；`hold` 结束后，离开会话前必须取消或开始新手势。

如需私有跟踪文件，在启动前将 `N00_COCOA_TRACKPAD_TRACE` 设为新文件路径。程序独占创建文件，记录 guest 视图坐标（Cocoa 左下角原点）、阶段和被抑制的宿主惯性，再由现有鼠标投递路径完成 guest 输入变换。跟踪默认关闭，不改变严格 GPU 日志验证器。时间戳来自宿主事件，不代表 guest 显示时间或 FPS。

验证记录区分宿主测试、原生图形、全新构建、有界 guest 回归、向实际 Cocoa 窗口投递的合成输入和实体输入。截图本身不能证明惯性或输入延迟，应对照抬起后的 guest 运动与不再投递触点移动的记录。
