# Original PR1.3 launcher and M Booster — draft stage

[简体中文](launcher.zh-CN.md) · [Building](building.md) · [Status](status.md) · [Validation record](launcher-validation.json)

This is a work-in-progress, opt-in experiment. It restores the original PR1.3
`invoker → applauncherd → M/E Booster → application` launch chain in this QEMU
guest without changing the default direct-invoker path. **The Calculator
and Chinese original-mode diagnostics pass end to end. In original mode the
English Notes keyboard probe now shows the Maliit keyboard and passes every
typing, save, read-back and pixel check; the strict keyboard show/hide motion
gate still fails because each transition contains a short full-black flash, so
the stage is not accepted yet**: see
[what is verified and what is blocked](#what-is-verified-and-what-is-blocked).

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

## The QEMU-only launcher adapter

The stock invoker aborts with `Security credential check failed` on this
kernel/userspace pairing: the Aegis launch grant used by the real device is not
available. `n00-launcher-compat.so` is preloaded into **applauncherd** (not
invoker) and is the only QEMU-specific piece of the chain. It has two narrow
jobs:

1. **Credential grant** — it redirects `applauncherd-launcher::access` to
   `UID::user`; implements `creds_getpeer` for a same-UID peer whose
   `/proc/<pid>/exe` is `/usr/bin/invoker`, and `creds_confine2` for
   `/usr/bin/calc` and `/usr/bin/notes` only; and logs
   `N00_LAUNCHER_COMPAT event=invoker value=<pid> [exe_md5=<md5>]` and
   `N00_LAUNCHER_COMPAT event=app name=<calc|notes> value=<pid>`.
2. **Local theme for the prewarmed MApplication** — it interposes the two
   `MTheme` constructor entry points and maps `MTheme::RemoteTheme` (the ARM
   default the M booster uses when it prewarms the cached MApplication) to
   `MTheme::LocalTheme`. The direct invoker gets the same local theme through
   `-local-theme`; see
   [snapshot-local launch arguments](#snapshot-local-launch-arguments-and-the-prewarmed-mapplication).

`LD_PRELOAD` is inherited by the forked boosted application, so the adapter is
also mapped in it. After the two reviewed confinement requests have been
decided, the credential side stops intercepting: every further `creds_*` call
in the application process is forwarded to the real `libcreds.so.2`, so the
app's own credential use is unchanged. Only the invoker/daemon exchange above
is adapted. The invoker audit line carries the pinned executable digest because
a single-instance activation invoker exits before the host inspects it again.

Any rejected credential or confinement request, an unexpected event name, an
invoker PID that is not a live pinned invoker, or an app grant for another PID
fails validation. The adapter does not replace Aegis and does not emulate the
real device's security model; it is a bounded, two-application experiment.
`launcher-compat-guest.c` is built for ARMv7 by `build-launcher-compat.sh` and
also registered in the release prebuilt-helper manifest.

## Snapshot-local launch arguments and the prewarmed MApplication

The PR1.3 `.desktop` and D-Bus `.service` Exec lines do not carry the
local-theme option that this 480×864 QEMU surface needs yet (shared theme is
the next stage). The guest setup appends `-local-theme` to the four
snapshot-local files only:

- `/usr/share/applications/calc.desktop`
- `/usr/share/dbus-1/services/com.nokia.calc.service`
- `/usr/share/applications/notes.desktop`
- `/usr/share/dbus-1/services/com.nokia.notes.service`

The Qt graphics system is **not** passed as a `-graphicssystem` argument. The
applauncherd environment carries `QT_GRAPHICSSYSTEM=raster` (and
`M_FORCE_LOCAL_THEME=1`), which Qt reads for the prewarmed MApplication and for
the boosted application alike. This matters because
`MComponentCachePrivate::canUseCachedApp()` treats `-graphicssystem` as an
"extra parameter": with that argument Notes/Calculator discard the prewarmed
MApplication and construct a fresh QApplication after the M booster
hand-over. That destroys the prewarm event dispatcher that owns the QtDBus
session-bus socket notifiers; the new `MInputContext` sends its Maliit address
lookup over the old connection but never receives the reply (the 25 s timeout
and its 6 s retry delayed the first usable connection to roughly a minute after
the editor tap), so the first `showInputMethod()` was a no-op. Letting the
cache be reused keeps the prewarmed MApplication, its QtDBus dispatch and its
already connected input context: the editor tap now maps the keyboard on the
first try (run `run.Ou8nhs`).

The reuse path has one side effect that the adapter's theme shim repairs: the
cached `MTheme` instance was created during prewarm with
`MTheme::RemoteTheme` (the ARM default), and `MComponentData::reinit()` parses
the `-local-theme` argument but does not apply the parsed theme service on the
reuse path. Remote theme pixmap delivery is not available in this QEMU
environment, so the window painted the red "invalid pixmap" fill. Forcing
`LocalTheme` at `MTheme` construction gives the boosted application the same
local Blanco theme the direct invoker creates with `-local-theme`.

Two documented workarounds complete the dispatch:

- `calc.desktop` gains `--single-instance --wait-term` and its
  `X-Maemo-Service=com.nokia.calc` line is removed in the snapshot. Without it
  Home uses the MApplication D-Bus `launch` call, which has no reply in the
  boosted process; the original invoker's `--single-instance` option lets the
  pinned single-instance plugin raise the existing Calculator window through
  X11 `_NET_ACTIVE_WINDOW` and keeps its PID.
- `notes.desktop` also gets `--single-instance` and loses
  `X-Maemo-Method=...openNote`, so Home executes its Exec line directly like
  Calculator instead of calling the notes service. The notes service Exec line
  gains `-showWindow`, because the D-Bus `openNote` activation request did not
  bring up the Notes window through the chain.

Two further environment details belong to the same QEMU adaptation:

- the daemon receives `DBUS_STARTER_BUS_TYPE=session` and
  `DBUS_STARTER_ADDRESS=unix:path=/tmp/n00-shell-session-bus`, because
  applauncherd does not forward the activation markers that invoker received;
- `/var/run/single-instance-locks` (0700) and `/var/run/applauncherd.lock`
  (0600) are created for UID 29999, as the original single-instance plugin
  expects.

## Run it

These commands are implemented as an opt-in mode and are not part of the
default regression set. Calculator and the Chinese session pass; the English
Notes probe shows the keyboard and passes the functional checks but still fails
the keyboard transition gate described below:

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
launcher state block and the matching app PID. When an application takes over a
booster, applauncherd forks a fresh booster whose task name still reads
`applauncherd*` for a moment; the guest state report waits up to 2 s (0.1 s
steps) for that transient name to become `booster-*` before classifying
processes, so the exact-one-daemon rule stays strict without a fork race.

## What is verified and what is blocked

Verified in the recorded runs (see the [validation record](launcher-validation.json)):

| Area | Result |
| --- | --- |
| Startup identity | PASS — daemon + e/m/q/d boosters, Qt prewarm in the M booster, booster→daemon PPID, pinned binaries, `/tmp/boost*` sockets, no app before the tap. |
| Calculator cold open | PASS — Home icon tap reaches the original invoker (adapter grant) → applauncherd → M booster. Boosted PID/exe (`applauncherd.bin`), app module mapping, same PID and X11 window ownership pass. The `ZERO_RGB` frame matches the pinned original Calculator. |
| Calculator `2 + 3 = 5` and return | PASS — the `FIVE_RGB` pin matches and the edge swipe returns to the original Home frame. |
| Calculator same-instance resume | PASS — after returning to Home, the Calculator icon tap starts a second original invoker which the snapshot `--single-instance` path lets the pinned single-instance plugin raise the existing window (`01000002`, same PID 480). The new invoker exits; its adapter grant is accepted only with the pinned executable digest. The final edge swipe returns to Home. |
| Default path | PASS — the direct `/usr/bin/invoker` excerpt is rejected in original observations and the existing `--usability-headless-diagnostic` (keyboard, Notes save, Calculator transitions, and the same Notes re-tap resume check) still passes unchanged (`run.1UwSGh`: `PASS: original keyboard, Notes, Calculator transitions and GPU`, motion `black_free=True`). |
| Notes through the original chain | PARTIAL — boosted Notes (PID 492 in `run.MZkelD`, 493 in `run.Ou8nhs`) opens its original "Add your first note" screen and editor; after the editor tap the Maliit keyboard window (`00a00002`) is mapped (`map=2`), the probe types `Qemu` with real text responses and Backspace, the saved note is read back from the real Notes database (`51656D75`), the uppercase/lowercase/symbol/reopen keyboard pixel hashes match the pinned layouts, the popup band is clean, and the original launcher/Notes identity checks pass for every stage. |
| Notes same-instance resume | PASS — after the keyboard probe returned to Home, re-tapping the Notes icon went through the original invoker → applauncherd → `--single-instance` chain: the same boosted Notes process (PID 492 in `run.MZkelD`) and the same X11 window (`00e00002`, `map=2`, 864×480) came back to the foreground, no second Notes process or window appeared, the saved text `51656D75` was still in the real Notes database, and the resume launcher state passed `validate_app_block` with a second adapter invoker event (invoker PID 4226, pinned exe digest). The probe then swiped back to Home for the Calculator run. The default direct path validates the same re-tap (PID 605, window `01000002` in `run.1UwSGh`). |
| Notes keyboard show/hide transitions | FAIL — the strict show/hide motion gate finds full-black frames in all four transitions of `run.MZkelD`: show 18 samples / 0.27 s, hide-save 5 / 0.05 s, show-again 28 / 0.37 s, hide-cancel 5 / 0.06 s (direct baselines `run.8pLBxg`, `run.WFfsA7`: 0 samples). The black frame is a whole-screen clear that appears right after the Notes page-transition animation ends, before the cursor and keyboard appear; after it the previous frame returns. Cause not yet identified. |
| Chinese launcher run | PASS — `run.O71Qat`: original launcher, System UI typography, Chinese locale/catalogs and Sogou Pinyin in original mode; the Maliit keyboard maps in all seven pinyin stages, the layout switch, candidates and commit work, the saved note reads back as 你好 from the real Notes database, the launcher identity blocks pass for every stage, and the original Home frame returns. |

Still blocked in this draft:

1. **Keyboard show/hide black flash.** The keyboard appears and every typing /
   save / pixel / identity check passes (and the Chinese Pinyin probe passes
   end to end), but the English probe's motion gate, which the default path
   passes with zero black samples, reports a full-black flash in every
   keyboard transition. The gate is kept strict.

What the current evidence shows about the show-path root cause:

- With `-graphicssystem raster` in the Exec line (the state before this
  change), temporary probe libraries loaded into the real diagnostic showed
  the complete client-side show path after the editor tap —
  `MInputContext::setFocusWidget(view)` → `activateContext` +
  `updateWidgetInformation` → `QApplication::inputContext`/`focusWidget` →
  `MInputContext::setFocusWidget(view)` → `MInputMethodState::requestSoftwareInputPanel`
  → `Maliit::requestInputMethodPanel` → `MInputContext::filterEvent` (type 199)
  → `GlibDBusIMServerProxy::showInputMethod` — but no `dbus_connection_send`
  followed the show entry, and the D-Bus-glib address reply arrived roughly
  25–50 s after the tap. The recreated QApplication was the cause: its new
  event dispatcher did not own the QtDBus session-bus `QSocketNotifier`
  instances created during prewarm, so replies never dispatched in time.
- Dropping the `-graphicssystem` argument keeps the cached MApplication (the
  `MComponentCache` reuse path). The prewarmed `MInputContext`, created during
  M booster prewarm and connected to the advertised Maliit private bus, is
  then still alive when the editor gains focus; the first tap's
  `showInputMethod()` sends and the keyboard maps. With the `MTheme` shim the
  original local Blanco theme returns (title bar, Save, `+` icon) instead of
  the red placeholder fill caused by the broken remote theme pixmap path.
- Why each keyboard transition then clears the whole screen to black for
  0.05–0.39 s is not known yet. The IME server is identical in both modes and
  the X11 window geometry/map state of Notes, keyboard and the pid-0 overlay
  window matches the direct baseline at every observation.
- A temporary compositor trace probe (LD_PRELOAD next to the matrices helper;
  reverted after the experiment) interposed the non-virtual
  `MCompositeManagerPrivate`/`MCompositeWindow`/`MTexturePixmapItem` entry
  points and `glClear` frame starts of the original compositor. It found the
  same compositor state sequence in the direct baseline and the original run
  for every keyboard stage (`SETVISIBLE` toggles, unredirect/redirect,
  `ENABLE_COMPOSITING`, overlay show/hide, end-of-animation, direct-FB
  rendering): briefly after the editor tap both runs let the compositor hand
  the screen to the full-screen window via direct FB rendering, and the page
  transition then runs without any compositor scene frame. The black frame is
  therefore not a compositor clear, overlay switch, display-off or animation
  helper artefact. In the original run the editor appears without a cursor for
  ~0.1 s, the whole screen goes black for ~0.3 s, the same frame returns and
  the keyboard follows; the direct baseline shows the cursor immediately and
  reaches the keyboard later. The remaining difference is in the application
  / input-method timing inside that direct-rendered interval.

A caution about earlier observations: a reduced probe harness that skipped the
virtual orientation provider (so the screen stayed rotated and taps at the
keyboard-probe coordinates hit nothing) had suggested that the show path was
never reached. Those observations are retracted. (Interposing
`QApplication::notify` had also stalled the M booster prewarm and was removed.)

Because of the transition flash this stage is **not accepted** and the PR is a
draft. Nothing here is a device claim: this remains a QEMU experiment.

## Not covered yet

- Shared theme (PR 2.2): the mode still runs with `-local-theme` and
  `QT_GRAPHICSSYSTEM=raster`. Splash and animation handoff (PR 2.3) stay off.
- E-booster applications, `--type=e`, and any application other than Calculator
  and Notes.
- Performance pairs: the stage has no READY / cold-start / warm-resume paired
  timings yet; the Qt prewarm cost during startup is not measured here.
- Physical display/input behavior, frame rate, persistent profiles and
  non-snapshot use.
