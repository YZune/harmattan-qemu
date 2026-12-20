# Simplified Chinese and Sogou Pinyin

[简体中文](chinese.zh-CN.md) · [Building](building.md) · [Status](status.md) · [Validation record](chinese-validation.json)

The first Chinese-input stage ports the PR1.3 Simplified Chinese session from harmattan-native to the QEMU guest path. The prepared PR1.3 root filesystem already contains the locked original Chinese resources; this change restores the locale, font and keyboard selection and exercises the original Sogou Pinyin path end to end on the emulator's 480×864 surface. It does not yet include the later native work on applauncherd/boosters, splash handoff, MCE, the 480×854 canvas or the GLES runtime.

| Simplified Chinese Home | Sogou Pinyin candidates in Notes |
| --- | --- |
| ![Original Harmattan Home with Simplified Chinese labels](screenshots/chinese-home.png) | ![Original Notes with nihao typed on the Sogou Pinyin layout and 你好 candidates](screenshots/chinese-pinyin.png) |

Both captures are unedited 480×864 QMP screendumps from the bounded diagnostic described below; see [capture provenance](screenshots/README.md#simplified-chinese-captures-2026-12-20).

## What the session selects

The guest enables the same PR1.3 language settings as harmattan-native's `WITH_CHINESE` session:

- GConf `/meegotouch/i18n/language` is `zh`; `lc_time`, `region`, `lc_numeric`, `lc_monetary` and `lc_collate` are `zh_CN`, with a 24-hour clock.
- `/meegotouch/inputmethods/onscreen/enabled` is the native two-entry list `[libmeego-keyboard.so,en_gb.xml,libmeego-keyboard.so,zh_cn_pinyin.xml]`. The English layout stays first; the Pinyin layout is reached by the original horizontal swipe across the keyboard.
- The original UI processes and Notes inherit `LANG=zh_CN` and `LC_ALL=zh_CN` through the guest's `su user` environment. `gconfd-2` is started on the system bus, matching PR1.3 and harmattan-native, before the theme service starts.
- The GConf selection is not written into the profile's saved store. `gconfd-2` uses a session-private source under `/tmp/n00-chinese-gconf`, selected by a marked `/root/.gconf.path` entry (the daemon's `$(HOME)` expansion resolves through the passwd home directory, `/root`, regardless of an overridden `HOME`). The marker is removed by `chinese-cleanup` on clean exit, and a stale marker from an interrupted run is removed during the next bootstrap. Any GConf preference changes made while Chinese mode is on are therefore session-private and discarded at exit.
- The existing PR1.3 fonts and catalogs are used unchanged: `MHei18030C5.ttf`, `libmeegosogou.so`, sixteen `*_zh.qm` catalogs and `zh_cn_pinyin.xml`. The original `zh_CN` locale entry is present in the locale archive; Fontconfig's zh fallback list includes the MHei family. The default `sans-serif` match remains Nokia Pure Text; QEMU does not replace the font stack.

Nineteen resource digests are pinned. The first six are the exact files locked by harmattan-native's Chinese resource table; the rest are the additional UI catalogs and the original Pinyin layout needed by this path.

## Run it

Interactive use keeps the normal readiness checks and native window. The Chinese session is opt-in and requires the original Maliit keyboard:

```sh
HARMATTAN_UI_CHINESE=on sh scripts/harmattan-qemu/run-arm64-ui.sh
```

Open Notes, tap the note body, and swipe left across the original keyboard to reach the Pinyin layout. Type pinyin, tap a candidate and press **保存**. The normal launcher remains English by default.

The bounded diagnostic runs the same session without a window, drives the original touch path through QMP and exits:

```sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-headless-diagnostic
```

It creates an ignored run directory (for example `extracted/qemu-arm64-port/run.XXXXXX/`) with `ui/chinese-result.json`, `ui/chinese-frames.json`, `ui/serial.log` and the `ui/pinyin-*.png` captures. A passing run prints `PASS: Chinese session, original fonts and Sogou Pinyin`. Two consecutive recorded runs on this host took 81 and 83 seconds including boot and the full Notes workflow.

Every guest command in the Pinyin probe prints a separate exit-status marker before its completion marker; a nonzero status or a missing/duplicated marker stops the probe. `chinese-result.json` is finalized only after QEMU exits: `passed` requires a zero exit code, all six guest shell phases at zero, clean strict System UI host graphics (`faults=0`, `rejects=0`, `workers=joined`) and the functional checks. A nonzero exit, a failed phase, or GPU faults/rejections/missing worker teardown leaves `passed=false` with an `error`.

The persistent-profile behaviour has its own on → off regression:

```sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-profile-diagnostic
```

This runs the normal interactive launcher three times on one private profile: a baseline run that seeds previous preferences (`language=en` and the keyboard list `[libmeego-keyboard.so,en_gb.xml,libmeego-keyboard.so,ru.xml]`), a Chinese-on run, and a Chinese-off run. It writes `chinese-profile/chinese-profile-result.json` plus the three `*-home.png` captures under the run root. A passing run prints `PASS: Chinese on -> off restores previous language, keyboard layouts and English Home.` It requires a Cocoa-capable host because persistent profiles are an interactive lifecycle feature.

## What the bounded diagnostic proves

| Area | Check |
| --- | --- |
| Resource identity | SHA-256 of all nineteen original files matches the pinned manifest; missing or replaced files fail in the guest and in the host validator. |
| Locale and GConf | Exact GConf values read back after setup; `LANG` and `LC_ALL` are `zh_CN` in `/proc/<pid>/environ` for `meegotouchhome`, `mcompositor`, `mthemedaemon`, `sysuid`, `meego-im-uiserver` and `notes`; the locale archive lists `zh_CN`; the `locale` command succeeds without a missing-locale warning. |
| GConf isolation | The session reports its private GConf path and the persistent language/layout store files; the `--chinese-profile-diagnostic` run proves a previous `en` + `en_gb/ru` preference, Chinese on, and Chinese off restore the previous effective values without changing the persistent language/layout files. |
| Process identity | Environment rows are matched by exact PID to processes already verified by the shell report (`meegotouchhome`, `mcompositor`, `mthemedaemon`), the System UI owner (`sysuid`), the original Maliit owner and Notes. An unrelated process of the same name, a duplicate row or an extra row fails. |
| Guest command status | Every guest command emits a distinct nonzero/zero exit record and a completion marker. A completion marker that arrives after a failed wait is rejected. |
| Final verdict | PASS is printed only after QMP quit, QEMU exit status 0, all six shell phases at zero and the strict System UI host GPU validation (`faults=0`, `rejects=0`, `workers=joined`). Functional success alone no longer sets `passed`. |
| Original font | Fontconfig's zh list contains `MHeiGB18030C-Medium`; the font file digest is pinned. |
| Sogou engine | The original `meego-im-uiserver` process has `/usr/lib/meego-imengines/drivers/words/libmeegosogou.so` mapped. Its PID, UID, executable and keyboard plugin identities are re-checked by the existing Maliit validator. |
| Chinese Home and Notes | Pinned pixel regions of the 480×864 surface show the Chinese Home labels, the Notes title **备忘** and the empty-state text **增加第一条备忘**. |
| Pinyin layout | The keyboard starts on the original English layout, whose pinned region matches the existing English keyboard hash. The swipe changes the keyboard region to the Pinyin layout with its word ribbon. |
| Typing and commit | Synthetic QMP touches press `n`, `i`, `h`, `a`, `o` on the real keyboard. The candidate strip shows the original Sogou candidates (`你好`, `你`, `拟`, `呢` in the recorded capture). Tapping the first candidate commits **你好**, clears the candidate strip and leaves the composed text pinned. |
| Save and database | Tapping **保存** stores the note in the real Notes database. A read-only SQLite inspector reports one note whose `Description` is the UTF-8 hex of **你好**; the Notes process keeps its PID and its `MInputContext` mapping throughout. |
| Return to Home | Swiping back restores Home; all non-statusbar content is equal to the settled reference while the statusbar clock is allowed to change. |

The validator pins saved pixel regions rather than a whole-frame hash. The statusbar clock, the note timestamp and the blinking caret are outside the pinned regions. The QEMU pins are recaptured for the 480×864 display path; the 6T 480×854 pixel references are not reused. `chinese-frames.json` records the region hashes for the run so a future display change can be reviewed deliberately.

## Scope and limits

- This is the first stage only. applauncherd, M/E boosters, splash/animation handoff, the 480×854 canvas, multi-touch task switching, service integration (MCE, DSME, contacts, SmartSearch), sensors and shared GLES work remain outside this change.
- Validated applications are Home, Notes and the original System UI/Maliit. The other PR1.3 Chinese catalogs are installed and digest-checked, but their application paths are not replayed here.
- Only the original English and Simplified Chinese Pinyin on-screen layouts are covered. Traditional Chinese, handwriting, other languages and physical hardware keyboards are not.
- Input is the existing QMP synthetic-touch route through the emulated MXT device, Xorg and mtev into Maliit. No physical touch, host IME integration, latency or FPS claim is made.
- The bounded Pinyin diagnostic uses a disposable snapshot. The separate `--chinese-profile-diagnostic` covers GConf isolation and previous language/layout/Home restoration in one persistent profile; it does not cover persistent Notes/files, unlocking a Chinese session across boots, Linux paths or manual Cocoa interaction.
- No QEMU or DGLES source changes were needed for this stage; the validated executable is the existing Cocoa-interaction build used for the surrounding regression.

## Implementation

- [chinese-guest.sh](../scripts/harmattan-qemu/chinese-guest.sh): guest-side private GConf source and cleanup, resource check, locale report, font/engine evidence and Sogou map report.
- [arm64-chinese.py](../scripts/harmattan-qemu/arm64-chinese.py): host-side resource pins, GConf/state/PID/command-status validators, post-exit result finalization, Pinyin/Notes workflow, pixel pins and frame description.
- [diagnose-shell-guest.sh](../scripts/harmattan-qemu/diagnose-shell-guest.sh) and [diagnose-arm64-shell.py](../scripts/harmattan-qemu/diagnose-arm64-shell.py): `N00_UI_CHINESE`, GConf session reporting/seeding, `chinese-cleanup`, `--chinese` / `--exercise-pinyin`, the `chinese-state` evidence checkpoint and deferred Pinyin PASS.
- [run-arm64-ui.sh](../scripts/harmattan-qemu/run-arm64-ui.sh): `HARMATTAN_UI_CHINESE`, `--chinese-headless-diagnostic` and `--chinese-profile-diagnostic`.
- [smoke-arm64-chinese-profile.py](../scripts/harmattan-qemu/smoke-arm64-chinese-profile.py): three-boot persistent-profile on → off regression for previous language/layout preservation and GConf isolation.
- [test_arm64_chinese.py](../scripts/harmattan-qemu/tests/test_arm64_chinese.py): synthetic tests for language, resources, locale, fonts, exact process PIDs, Sogou ownership, saved text, pixel pins, private GConf isolation, guest command status and deferred final verdict.

See [chinese-validation.json](chinese-validation.json) for the recorded host, source hashes, commands, test counts, guest run results and untested scope.
