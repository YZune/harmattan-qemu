# Harmattan QEMU — Nokia N9 / MeeGo Emulator

[简体中文](README.zh-CN.md) · [Build](docs/building.md) · [Status](docs/status.md) · [Contribute](CONTRIBUTING.md)

**An experimental Nokia N9 / MeeGo Harmattan emulator for Apple Silicon Macs. Run the original ARM software and help keep the swipe alive.**

[Project website](https://yzune.github.io/harmattan-qemu/) · [60-second video demo](https://yzune.github.io/harmattan-qemu/watch/) · [YouTube](https://youtu.be/GArapJ3rOIo) · [Download preview](https://github.com/YZune/harmattan-qemu/releases) · [Get the disk and kernel](docs/guest-inputs.md)

Harmattan QEMU brings Nokia's experimental N00 board support forward to QEMU 9.1.3 and connects its legacy graphics protocol to a native macOS backend. It runs original Harmattan ARM software: the Home screen, selected applications, the compositor, and the on-screen keyboard.

An experimental [Linux x86_64 source path](docs/linux.md) also runs the original UI with software rendering. Its opt-in [Godot native window](docs/linux-native.md) supports scoped mouse/keyboard interaction through a private local bridge. Linux release packaging remains open.

This is an experimental preservation project. The established native host is ARM64 macOS, with an experimental Linux x86_64 window; the guest remains ARM32 under TCG, using a PR1.0-era emulator kernel and adaptation layer with PR1.3 retail userspace. It is not an official Nokia emulator or a complete N9 hardware model.

## Running Harmattan

| Original Home | Calculator: 2 + 3 = 5 | Notes and Maliit keyboard |
| --- | --- | --- |
| ![Original Harmattan Home running in QEMU](docs/screenshots/home.png) | ![Original Calculator displaying 5 after calculating 2 plus 3](docs/screenshots/calculator.png) | ![Original Notes with Qemu entered using the Maliit keyboard](docs/screenshots/notes-keyboard.png) |

| Simplified Chinese Home | Sogou Pinyin candidates in Notes |
| --- | --- |
| ![Original Harmattan Home with Simplified Chinese labels](docs/screenshots/chinese-home.png) | ![Original Notes with nihao typed on the Sogou Pinyin layout and 你好 candidates](docs/screenshots/chinese-pinyin.png) |

Captured on Apple Silicon from the published port's clean build on 2026-09-05. These are unedited QMP screendumps from a headless guest run. The Notes text is diagnostic input. [Capture provenance and scope](docs/screenshots/README.md) explains the setup and the original UI's attribution. Static captures do not demonstrate animation smoothness or macOS window interaction.

The Chinese captures are from the opt-in [Simplified Chinese and Sogou Pinyin](docs/chinese.md) diagnostic on 2026-12-20. `你好` is test input entered through the original Maliit keyboard; the default session remains UK English.

The [original PR1.3 launcher stage](docs/launcher.md) is an opt-in experiment. Its QEMU-only credential adapter runs the stock invoker/applauncherd/M Booster chain; startup identity, Calculator cold open, `2 + 3 = 5`, return and same-instance resume, Notes keyboard input (English and Sogou Pinyin) and single-instance resume, and the strict keyboard show/hide and Calculator transition motion gates pass in original mode. It is validated for Calculator and Notes only, is off by default and does not change the direct-invoker path. It requires a disposable snapshot: `HARMATTAN_UI_LAUNCHER=original` is rejected when `HARMATTAN_USER_PROFILE` is set, before the profile is opened.

## What is here

- OMAP3/N00 board, memory, storage, display, power, and touch-device patches.
- A limited EGL/GLES bridge and Nokia DGLES host-library port.
- Cocoa display, rotation, input activity, and asynchronous shutdown support.
- Opt-in Linux OSMesa rendering and a Godot native frontend for disposable offline sessions.
- Guest compatibility helpers for original compositor, orientation, keyboard, and display handoff.
- Opt-in [Simplified Chinese session](docs/chinese.md) with the original MHei font, PR1.3 catalogs and Sogou Pinyin layout.
- Opt-in [original PR1.3 launcher chain](docs/launcher.md) (invoker, applauncherd, M Booster) with a QEMU-only credential adapter and strict booster, X11, resume and invoker-history validators — validated for Calculator and Notes; shared theme, splash and paired performance remain out of scope.
- Host tests and bounded guest diagnostics with explicit failure checks.

The research baseline demonstrated original Home scrolling, Calculator arithmetic and edge return, Notes text entry through Maliit, statusbar clock updates, and sampled application transitions. See the [status and evidence boundaries](docs/status.md) before interpreting this as compatibility with every application.

## Start without a system image

You can inspect the patches and run host tests immediately. Python 3.12 is the tested baseline; macOS native tests additionally use Xcode Command Line Tools. Linux skips AppKit-specific tests.

```sh
git clone https://github.com/YZune/harmattan-qemu.git
cd harmattan-qemu
python3 -B -m unittest discover -s scripts/harmattan-qemu/tests -p 'test_*.py'
python3 scripts/check-public-tree.py
```

## Work with a coding agent

Open this repository root and have your agent read [AGENTS.md](AGENTS.md), with a [Chinese edition](AGENTS.zh-CN.md) for contributors. It covers source-only checks, clean builds, guest prerequisites, patch ownership and contribution boundaries. If your tool does not discover the file automatically, include it explicitly in the task context; see the [AGENTS.md format](https://agents.md/).

An initial task can be: “Read AGENTS.md, inspect this checkout, and run the checks available without firmware. Report missing build or guest prerequisites separately, then summarize the actual results.”

## Run Harmattan

For a precompiled application, use the [macOS preview guide](docs/releases.md) and [GitHub Releases](https://github.com/YZune/harmattan-qemu/releases). It bundles the runtime and a code-drawn device frame; you still supply a prepared guest disk and matching kernel.

**Where do I get the disk and kernel?** Follow [Get guest inputs](docs/guest-inputs.md) for the two exact download links, checksums and a local preparation script. It extracts the old SDK without installing it and creates a new disk from the specified PR1.3 firmware.

Full guest execution requires **user-supplied historical inputs**. Firmware, kernel binaries, system images, fonts, and device artwork are not distributed here. A fresh clone is not a ready-to-boot virtual machine.

Follow the [English build guide](docs/building.md) or [中文构建说明](docs/building.zh-CN.md). They cover dependencies, exact input locations and hashes, the build sequence, disposable snapshots, and current reconstruction gaps. The default window works without a device skin.

## How it fits together

```mermaid
flowchart TB
  apps[Original PR1.3 Home and applications] --> qt[Original Qt and compositor]
  qt --> guest[PR1.0 EGL / GLES adaptation and kernel]
  guest --> board[QEMU 9.1.3 + N00 board patches / ARM32 TCG]
  board --> graphics[DGLES host bridge]
  graphics --> cocoa[macOS graphics and Cocoa window]
  cocoa --> touch[QEMU input / emulated MXT touchscreen]
  touch --> guest
```

## Help build it

Useful first contributions include testing the setup on another Mac, improving input preparation, reproducing a single application issue, and improving either language edition. Graphics, device-model, and Linux-host work are also welcome. Each [roadmap item](docs/roadmap.md) names a concrete completion condition.

Read [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and pull requests are welcome in English or Chinese.

## Documentation

| Topic | English | 简体中文 |
| --- | --- | --- |
| Prebuilt macOS preview | [Guide](docs/releases.md) | [指南](docs/releases.zh-CN.md) |
| Build and run | [Guide](docs/building.md) | [指南](docs/building.zh-CN.md) |
| Experimental Linux native window | [Guide](docs/linux-native.md) | [指南](docs/linux-native.zh-CN.md) |
| Architecture and patches | [Architecture](docs/architecture.md) | [架构](docs/architecture.zh-CN.md) |
| Compatibility and validation | [Status](docs/status.md) | [状态](docs/status.zh-CN.md) |
| Sources, inputs, and licensing | [Sources](docs/sources.md) | [来源](docs/sources.zh-CN.md) |
| Roadmap | [Roadmap](docs/roadmap.md) | [路线图](docs/roadmap.zh-CN.md) |
| Contributing | [Guide](CONTRIBUTING.md) | [指南](CONTRIBUTING.zh-CN.md) |
| Local development workflow | [Workflow](docs/development.md) | [本地管理](docs/development.zh-CN.md) |
| Coding agent instructions | [AGENTS.md](AGENTS.md) | [Agent 说明](AGENTS.zh-CN.md) |
| Runtime screenshots | [Provenance](docs/screenshots/README.md) | [采集说明](docs/screenshots/README.zh-CN.md) |
| Website and search maintenance | [Guide](docs/website.md) | [说明](docs/website.zh-CN.md) |

## License and acknowledgements

New project code and documentation without a more specific notice are licensed under **GPL-2.0-or-later**. Inherited QEMU/Nokia files retain their original, sometimes narrower, license choices; explicitly MIT-marked code remains MIT. Read [NOTICE](NOTICE) and the [source/permission inventory](docs/sources.md). The root [LICENSE](LICENSE) contains GPLv2; it does not relicense external guest software or artwork.

This work builds on QEMU, Nokia's N00 and DGLES code, the Harmattan source releases, and the people and archives that preserved them. Nokia, MeeGo, Harmattan, and QEMU names identify the original projects; no affiliation or endorsement is claimed.

Special thanks to OpenAI's **GPT and Codex** for their sustained collaboration throughout this project: exploring historical source code, porting the emulator, debugging graphics and interaction, developing validation tools, and preparing bilingual documentation and releases. I could not have brought this project this far on my own. Their help made it possible to turn my curiosity about the Nokia N9 into an emulator that runs again and a project I can share with the community.
