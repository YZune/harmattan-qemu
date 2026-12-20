# Original PR1.3 launcher and M Booster — draft stage

[简体中文](launcher.zh-CN.md) · [Building](building.md) · [Status](status.md) · [Validation record](launcher-validation.json)

This is a work-in-progress, opt-in experiment. It restores the original PR1.3
`invoker → applauncherd → M/E Booster → application` launch chain in this QEMU
guest without changing the default direct-invoker path. **The stage is not
complete and its bounded diagnostics currently exit nonzero**: see
[what is verified and what is blocked](#what-is-verified-and-what-is-blocked).
It is recorded here so the partial result is reviewable and the remaining
work is explicit.

## What the mode restores

`HARMATTAN_UI_LAUNCHER=original` keeps the stock PR1.3 launcher binaries and
runs them from a disposable snapshot:

- `/usr/bin/invoker` is the pinned original binary (`f9c75ad7…`), restored from
  `/usr/local/libexec/harmattan-qemu/invoker.applauncherd` only inside the
  disposable snapshot. The QEMU direct-invoker script is the default path.
- `/usr/bin/applauncherd` and `/usr/bin/applauncherd.bin` start the original
  daemon and its four boosters (`m`, `e`, `q`, `d`). The `m` booster prewarms
  QtCore/QtGui; the `e` booster is loaded but no `--type=e` application is
  exercised by this stage.
- `/usr/bin/single-instance` and `libapplauncherd.so`, `libmbooster.so`,
  `libebooster.so`, `libqtbooster.so`, `libqdeclarativebooster.so` are mapped
  from the original files. All eleven launcher components, including the two
  applications, are pinned by MD5 in `arm64-launcher.py` and checked in the
  guest before each observation.
- A launched application runs from a booster process: its `/proc/<pid>/exe`
  stays `/usr/bin/applauncherd.bin` (`31de2c96…`) while the application module
  (`/usr/bin/calc` or `/usr/bin/notes`) is mapped `r-xp`. The host validators
  therefore check booster identity, application module mapping, UID/GID, PPID,
  X11 window ownership and the adapter audit trail together; the original
  direct-mode checks are unchanged and still apply to the default path.

## The QEMU-only credential adapter

The stock invoker aborts with `Security credential check failed` on this
kernel/userspace pairing: the Aegis launch grant used by the real device is not
available. `n00-launcher-compat.so` is preloaded into **applauncherd** only
(not invoker, not the applications) and is the only QEMU-specific piece of the
chain:

- it redirects `applauncherd-launcher::access` to `UID::user`;
- it implements `creds_getpeer` for a same-UID peer whose `/proc/<pid>/exe` is
  `/usr/bin/invoker`, and `creds_confine2` for `/usr/bin/calc` and
  `/usr/bin/notes` only;
- it logs `N00_LAUNCHER_COMPAT event=invoker value=<pid>` and
  `N00_LAUNCHER_COMPAT event=app name=<calc|notes> value=<pid>`.

Any rejected credential or confinement request, an unexpected event name, an
invoker PID that is not a live pinned invoker, or an app grant for another PID
fails validation. The adapter does not replace Aegis and does not emulate the
real device's security model; it is a bounded, two-application experiment.
`launcher-compat-guest.c` is built for ARMv7 by `build-launcher-compat.sh` and
also registered in the release prebuilt-helper manifest.

## Snapshot-local launch arguments

The PR1.3 `.desktop` and D-Bus `.service` Exec lines do not carry the
raster/local-theme arguments that this 480×864 QEMU surface needs yet (shared
theme is the next stage). The guest setup appends them to the four
snapshot-local files only:

- `/usr/share/applications/calc.desktop`
- `/usr/share/dbus-1/services/com.nokia.calc.service`
- `/usr/share/applications/notes.desktop`
- `/usr/share/dbus-1/services/com.nokia.notes.service`

The Notes service Exec line additionally gets `-showWindow`. This is a
documented workaround: through the original chain the D-Bus `openNote`
activation request did not bring up the Notes window (see blockers). The
resulting Exec lines are compared exactly by the validator.

Two more environment details are part of the same QEMU adaptation:

- the daemon receives `DBUS_STARTER_BUS_TYPE=session` and
  `DBUS_STARTER_ADDRESS=unix:path=/tmp/n00-shell-session-bus`, because
  applauncherd does not forward the activation markers that invoker received;
- `/var/run/single-instance-locks` (0700) and `/var/run/applauncherd.lock`
  (0600) are created for UID 29999, as the original single-instance plugin
  expects.

## Run it

These commands are implemented as an opt-in mode. They are **expected to fail
at the blockers below**; they are not part of the default regression set:

```sh
HARMATTAN_UI_LAUNCHER=original sh scripts/harmattan-qemu/run-arm64-ui.sh --calculator-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --launcher-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --launcher-chinese-headless-diagnostic
```

The default launcher remains `direct`; the unchanged regression passes:

```sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --usability-headless-diagnostic
```

The original mode is accepted only with the original System UI and Maliit
keyboard, no splash, no power/call/lockscreen/startup-input exercise, and no
direct-invoker shell input. The launcher state block is reported alongside the
existing Calculator, Keyboard Notes and Chinese Notes inspections and stripped
before the legacy checks; each original-mode observation must carry exactly one
launcher state block and the matching app PID.

## What is verified and what is blocked

Verified in the recorded runs (see the [validation record](launcher-validation.json)):

| Area | Result |
| --- | --- |
| Startup identity | PASS — daemon + e/m/q/d boosters, Qt prewarm in the M booster, booster→daemon PPID, pinned binaries, `/tmp/boost*` sockets, no app before the tap. |
| Calculator cold open | PASS — Home icon tap reaches the original invoker (adapter grant) → applauncherd → M booster. Boosted PID/exe (`applauncherd.bin`), app module mapping, same PID and X11 window ownership pass. The `ZERO_RGB` frame matches the pinned original Calculator. |
| Calculator `2 + 3 = 5` and return | PASS — the `FIVE_RGB` pin matches and the edge swipe returns to the original Home frame. |
| Default path | PASS — the direct `/usr/bin/invoker` excerpt is rejected in original observations and the existing `--usability-headless-diagnostic` (keyboard, Notes save, Calculator transitions) still passes unchanged. |

Blocked in this draft:

1. **Calculator same-instance resume.** After the edge swipe returns to Home,
   tapping the Calculator icon leaves Home active. The boosted Calculator
   (same PID and window) still owns `com.nokia.calc`; a direct
   `com.nokia.MApplicationIf.launch` method call on `/org/maemo/m` gets no reply
   and does not raise the window, and neither a second Home tap nor a second
   launch produces a new invoker grant. A probe in the same session showed the
   separation: on the direct path `org.freedesktop.DBus.Introspectable.Introspect`
   on `/org/maemo/m` returned XML and the `launch` call returned a method reply;
   on the boosted path both calls time out with `NoReply`. The boosted app's
   incoming D-Bus dispatch is therefore not answering at all, before any
   window-raise detail. Consequently the `reopened` observation fails the strict
   foreground check; the diagnostic stops there.
2. **Notes input.** With the `-showWindow` workaround Notes opens its original
   "Add your first note" screen and its editor, and process/module identity for
   the boosted Notes passes. However the Maliit keyboard window stays unmapped
   (in the same diagnostic the direct path maps it), so no key reaches Notes:
   the English keyboard probe stops at the saved-text check, and the Chinese
   Pinyin probe cannot be validated. Without `-showWindow`, the Notes window
   does not come up at all through the chain.

Because of these two blockers this stage is **not accepted** and the PR is a
draft. Nothing here is a device claim: this remains a QEMU experiment.

## Not covered yet

- Shared theme (PR 2.2): the mode still runs with `-local-theme` and
  `QT_GRAPHICSSYSTEM=raster`. Splash and animation handoff (PR 2.3) stay off.
- E-booster applications, `--type=e`, and any application other than Calculator
  and Notes.
- Chinese Notes typing/saving (blocked by the Missing keyboard above).
- Performance pairs: the stage has no READY / cold-start / warm-resume paired
  timings yet; the Qt prewarm cost during startup is not measured here.
- Physical display/input behavior, frame rate, persistent profiles and
  non-snapshot use.
