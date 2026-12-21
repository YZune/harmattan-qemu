# Original PR1.3 launcher and M Booster

[简体中文](launcher.zh-CN.md) · [Building](building.md) · [Status](status.md) · [Validation record](launcher-validation.json)

This is an opt-in experiment. It restores the original PR1.3
`invoker → applauncherd → M/E Booster → application` launch chain in this QEMU
guest without changing the default direct-invoker path. **The original-mode
Calculator, English Notes and Chinese Sogou Pinyin diagnostics pass end to
end**, including the strict keyboard show/hide and Calculator transition
motion gates: see
[what is verified](#what-is-verified) and the
[resolution of the earlier keyboard flash and Calculator cold-open gap](#resolved-keyboard-showhide-flash-and-calculator-cold-open-gap).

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
first try (the earlier run `run.Ou8nhs`, historical and before display handoff).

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
default regression set. The Calculator, English Notes and Chinese Sogou Pinyin
diagnostics pass end to end in original mode:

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

The original launcher rewrites the snapshot's invoker and application entries,
so it refuses a persistent profile in both the shell launcher and the Python
controller before opening or creating any profile or run directory:
`HARMATTAN_UI_LAUNCHER=original` cannot be combined with
`HARMATTAN_USER_PROFILE` (with the lock screen on or off). Use a disposable
snapshot. Every English, Chinese and resume observation must also carry exactly
one `N00_X11_INSPECT_OK` completion marker, and a non-zero X11 inspector status
fails the command before the Notes database read can run. Mapped Notes and
Calculator windows are counted by PID and WM_CLASS before any geometry filter,
including signed/negative X11 offsets such as `864x480+-8+0`: exactly one
mapped, managed window per observation is required, then its XID, 864×480
geometry, foreground state and stacking order are checked, and unmapped helper
windows are ignored. For Notes the managed client stacking order (bottom to
top) must put Notes above Home while Notes is active and Home above Notes at
`returned`, in original and direct modes; an input-method window may remain
above Notes while typing. Audit history is checked across every observation of
one application audit period (the keyboard period ends before the Calculator
period starts): exactly one matching `event=app` grant, the initial observation
exactly one invoker activation plus that grant, and later observations must
extend the ordered immutable `(event, name, value, exe_md5)` list by an exact
prefix. Only the re-tap may add one invoker event, and only with a positive PID
that has never appeared in that audit period, either in the audit events or as
a live invoker process in an earlier observation. The initial snapshot of each
period is included in that live set: the Calculator `before` state and the
Notes launcher startup state seed any already-running invoker PIDs (they still
have no audit event), so a re-tap cannot present one of them as fresh. The PID
must not collide with the boosted app, daemon, boosters or the Home PID. A still-running Home PID
cannot stand in for an exited invoker even with the pinned digest. A
short-lived invoker may be live at one sample and exited at the next (its
`live` flag is derived per sample and is not part of the immutable history),
while live-process identity and exited-invoker digest evidence are still
validated in every sample.

## What is verified

Verified in the recorded runs (see the [validation record](launcher-validation.json)):

| Area | Result |
| --- | --- |
| Startup identity | PASS — daemon + e/m/q/d boosters, Qt prewarm in the M booster, booster→daemon PPID, pinned binaries, `/tmp/boost*` sockets, no app before the tap. |
| Calculator cold open | PASS — Home icon tap reaches the original invoker (adapter grant) → applauncherd → M booster. Boosted PID/exe (`applauncherd.bin`), app module mapping, same PID and X11 window ownership pass. The `ZERO_RGB` frame matches the pinned original Calculator. |
| Calculator `2 + 3 = 5` and return | PASS — the `FIVE_RGB` pin matches and the edge swipe returns to the original Home frame. |
| Calculator same-instance resume | PASS — after returning to Home, the Calculator icon tap starts a second original invoker which the snapshot `--single-instance` path lets the pinned single-instance plugin raise the existing window (`01000002`, same PID 502). The activation invoker (PID 2556, or 6040 in the joint run) is recorded with the pinned executable digest and must be a new distinct event in the ordered invoker history; it may still be alive at the `reopened` sample and have exited by `final`, as long as each sample's process evidence is valid and the immutable audit fields agree. The final edge swipe returns to Home. |
| Default path | PASS — the direct `/usr/bin/invoker` excerpt is rejected in original observations and the existing `--usability-headless-diagnostic` (keyboard, Notes save, Calculator transitions, and the same Notes re-tap resume check) still passes unchanged (`run.vcyim2`: `PASS: original keyboard, Notes, Calculator transitions and GPU`, motion `black_free=True`). |
| Persistent-profile guard | PASS — `--launcher-headless-diagnostic` with `HARMATTAN_USER_PROFILE` (lock screen off) is refused with exit 2 by the shell launcher before a run directory exists, and `--launcher original --profile ...` is refused by the Python controller before the output directory or profile is opened. The temporary profile tree is byte/mode/mtime unchanged; the direct launcher is unaffected. |
| X11 inspection failure propagation | PASS — `keyboard-inspect` calls `inspect_keyboard_notes` directly and the function returns the `perl /tmp/n00-shell-x11.pl` status before the database read; a stub harness runs the real guest shell source with a partial X11 report and exit 17 and observes exit 17, no database helper call and no launcher state. English, Chinese and resume validators require exactly one `N00_X11_INSPECT_OK` per observation. |
| Immutable invoker history | PASS — the ordered immutable audit events are compared across every observation of an audit period: exactly one matching `event=app` grant, the first observation exactly one invoker activation plus that grant, and each later observation an exact prefix extension. Only the re-tap adds one invoker event, with a positive PID never seen in that period (Notes 1040 → 1040 + 4109; Calculator 4851 → 4851 + 6040). Live invoker process PIDs from earlier observations and from the initial snapshot of the period (Notes launcher startup, Calculator `before`) are tracked alongside the audit events: a re-tap PID that was already running as an invoker process before its first audit event fails, and the Home PID is excluded from invoker identity in every sample (a dead invoker event carrying the pinned digest but using the still-running Home PID fails). A verified invoker that is live at `reopened` and exits by `final` is accepted because only immutable fields (PID, event order, executable digest) are compared; a missing/repeated/stale event, duplicate grant, lost history, reappearing PID, invalid PID, Home-PID collision or altered digest fails for both apps. The audit period resets between Notes and Calculator. |
| Calculator mapped-window evidence | PASS — mapped Calculator windows are counted by PID/class before geometry (same shared helper as Notes): a second managed `map=2` Calculator window at `854x480+0+0`, `864x480+-8+0`, `864x480+0+-8` or `480x864+0+0` is rejected while the original XID stays focused and topmost; a single wrong-geometry window, an unmanaged window and bad stacking order are rejected; an unmapped helper window is ignored. |
| Mapped Notes window evidence | PASS — mapped Notes windows are counted by PID/class before any geometry filter, including signed/negative offsets (`864x480+-8+0`, `864x480+0+-8`); exactly one mapped, managed Notes window is required per observation and its ID, 864×480 geometry and foreground state are then checked. The inspector's managed client stacking order is also verified: Notes above Home while Notes is active and Home above Notes at `returned`, across English, Chinese, original resume and direct resume. The input-method window may remain above Notes while typing; swapping only the Home/Notes order while keeping the same active XID is rejected. A second mapped Notes window at another size or offset is rejected ([`duplicate Notes window`]); unmapped helper windows are ignored. |
| Notes through the original chain | PASS — boosted Notes (PID 510 in `run.fQaCZH`) opens its original "Add your first note" screen and editor; after the editor tap the Maliit keyboard window (`00a00002`) is mapped (`map=2`), the probe types `Qemu` with real text responses and Backspace, the saved note is read back from the real Notes database (`51656D75`), the uppercase/lowercase/symbol/reopen keyboard pixel hashes match the pinned layouts, the popup band is clean, and the original launcher/Notes identity checks pass for every stage. |
| Notes same-instance resume | PASS — after the keyboard probe returned to Home, re-tapping the Notes icon went through the original invoker → applauncherd → `--single-instance` chain: the same boosted Notes process (PID 510 in `run.fQaCZH`) and the same X11 window (`00e00002`, `map=2`, 864×480) came back to the foreground, no second Notes process or window appeared, the saved text `51656D75` was still in the real Notes database, and the resume launcher state passed `validate_app_block` with a second, fresh adapter invoker event (invoker PID 4109, pinned exe digest). The probe then swiped back to Home and closed Notes for the Calculator transition phase. The default direct path validates the same re-tap (PID 621, window `01000002` in `run.vcyim2`). |
| Notes keyboard show/hide transitions | PASS — with display handoff enabled (see below) the strict show/hide motion gate reports zero black samples in all four transitions of `run.fQaCZH`: show 0/422 samples, hide-save 0/270, show-again 0/274, hide-cancel 0/191 (maximum non-black pixels stay around 25k of 414720). |
| Calculator transitions (original mode) | PASS — the original launcher's Calculator transition probe reports intermediate frames and zero black samples in all four stages of `run.fQaCZH`: `open` 0/369, `return` 0/131, `restore` 0/98, `final` 0/131. The run ends with `PASS: original keyboard, Notes, Calculator transitions and GPU`. |
| Chinese launcher run | PASS — `run.S33vGl` (display handoff enabled): original launcher, System UI typography, Chinese locale/catalogs and Sogou Pinyin in original mode; the Maliit keyboard maps in all seven pinyin stages, the layout switch, candidates and commit work, the saved note reads back as 你好 from the real Notes database, the launcher identity blocks pass for every stage, and the original Home frame returns. |

## Resolved: keyboard show/hide flash and Calculator cold-open gap

Earlier drafts of this stage failed the strict keyboard show/hide motion gate
on full-black frames in every transition (show 18–20 samples, hide-save 5–7,
show-again 26–29, hide-cancel 4–5; the direct baseline has zero) and the
Calculator cold open left a ~0.55 s black gap after the Home slide-out. Both
are resolved; the recorded post-review run `run.fQaCZH` passes every gate:

- **Keyboard show/hide.** With the full-screen self-composited Maliit input
  method window on the software Xorg, the compositor's map handler redirects
  the application before mapping the IM window without calling
  `showOverlayWindow(true)`, and on IM unmap the application is still
  redirected until `possiblyUnredirectTopmostWindow()` runs. In both gaps the
  server exposes and paints the black root. This is what the existing
  display-handoff adaptation (`compositor-handoff-guest.c` and
  `compositor-input-handoff-guest.c`) was written for, and what the default
  usability diagnostic already enables with `--display-handoff on`; the new
  launcher diagnostics did not pass that option. `--launcher-headless-diagnostic`
  and `--launcher-chinese-headless-diagnostic` now enable display handoff
  too: the strict motion gate reports zero black samples in all four
  transitions (`run.fQaCZH`: show 0/422, hide-save 0/270, show-again 0/274,
  hide-cancel 0/191), with 11 completed overlay handoff pairs and 2 completed
  input handoff presentations/restores for the Maliit window
  (`N00_COMPOSITOR_INPUT_HANDOFF_*`). A temporary compositor trace probe
  (LD_PRELOAD next to the matrices helper; reverted) had shown the same
  compositor state sequence in original and direct runs, ruling out a
  compositor clear, overlay switch, display-off or animation-helper artefact.
- **Calculator cold open.** The stock `calc.desktop` (and the two `.service`
  entries) carry `--splash <path>` arguments. With the original invoker the
  original applauncherd publishes the stock MeeGoTouch splash to the
  compositor; without the splash adaptation of the later stage the screen
  stayed black for ~0.55 s before the boosted Calculator painted. Splash is
  out of scope here, so the snapshot-local Exec lines now drop the splash
  arguments — leaving the rest of the original launch contract untouched.
  The Calculator transition probe then reports intermediate frames and zero
  black samples in all four stages (`open` 0/369, `return` 0/131, `restore`
  0/98, `final` 0/131).
- After the keyboard phase the probe re-taps the Notes icon from Home
  (single-instance resume), then closes Notes and clears only the adapter
  audit lines recorded for the keyboard phase, so the Calculator transition
  exercise starts from an initial launcher state (applauncherd and its four
  prewarmed boosters keep running).

A caution about earlier observations: a reduced probe harness that skipped the
virtual orientation provider (so the screen stayed rotated and taps at the
keyboard-probe coordinates hit nothing) had suggested that the show path was
never reached. Those observations are retracted. (Interposing
`QApplication::notify` had also stalled the M booster prewarm and was removed.)

Nothing here is a device claim: this remains a QEMU experiment.

## Not covered yet

- Shared theme (PR 2.2): the mode still runs with `-local-theme` and
  `QT_GRAPHICSSYSTEM=raster`. The original splash stays off (the snapshot-local
  Exec lines drop the stock `--splash` arguments) and the splash/animation
  handoff of PR 2.3 stays out of scope; the existing QEMU display handoff is
  enabled for the launcher diagnostics.
- E-booster applications, `--type=e`, and any application other than Calculator
  and Notes.
- Performance pairs: the stage has no READY / cold-start / warm-resume paired
  timings yet; the Qt prewarm cost during startup is not measured here.
- Physical display/input behavior, frame rate, and non-snapshot use; the
  original launcher refuses `HARMATTAN_USER_PROFILE` before opening a profile.
