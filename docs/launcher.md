# Original PR1.3 launcher and M Booster — draft stage

[简体中文](launcher.zh-CN.md) · [Building](building.md) · [Status](status.md) · [Validation record](launcher-validation.json)

This is a work-in-progress, opt-in experiment. It restores the original PR1.3
`invoker → applauncherd → M/E Booster → application` launch chain in this QEMU
guest without changing the default direct-invoker path. **The Calculator
diagnostic now passes end to end; the Notes keyboard diagnostic is still
blocked, so the stage is not complete**: see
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

## The QEMU-only credential adapter

The stock invoker aborts with `Security credential check failed` on this
kernel/userspace pairing: the Aegis launch grant used by the real device is not
available. `n00-launcher-compat.so` is preloaded into **applauncherd** (not
invoker) and is the only QEMU-specific piece of the chain:

- it redirects `applauncherd-launcher::access` to `UID::user`;
- it implements `creds_getpeer` for a same-UID peer whose `/proc/<pid>/exe` is
  `/usr/bin/invoker`, and `creds_confine2` for `/usr/bin/calc` and
  `/usr/bin/notes` only;
- it logs `N00_LAUNCHER_COMPAT event=invoker value=<pid> [exe_md5=<md5>]` and
  `N00_LAUNCHER_COMPAT event=app name=<calc|notes> value=<pid>`.

`LD_PRELOAD` is inherited by the forked boosted application, so the adapter is
also mapped in it. After the two reviewed confinement requests have been
decided, the adapter stops intercepting: every further `creds_*` call in the
application process is forwarded to the real `libcreds.so.2`, so the app's own
credential use is unchanged. Only the invoker/daemon exchange above is
adapted. The invoker audit line carries the pinned executable digest because a
single-instance activation invoker exits before the host inspects it again.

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

Two documented workarounds complete the dispatch:

- `calc.desktop` gains `--single-instance --wait-term` and its
  `X-Maemo-Service=com.nokia.calc` line is removed in the snapshot. Without
  that, Home uses the MApplication D-Bus `launch` call, which gets no reply in
  the boosted process; the original invoker's `--single-instance` option instead
  uses the pinned `single-instance` plugin, whose X11 `_NET_ACTIVE_WINDOW`
  activation raises the existing Calculator window and keeps its PID.
- `notes.desktop` also gains `--single-instance` and loses its
  `X-Maemo-Method=...openNote` line in the snapshot, so Home executes its Exec
  line directly like Calculator rather than calling the notes service. The
  Notes service Exec line additionally gets `-showWindow`; through the original
  chain the D-Bus `openNote` activation request did not bring up the Notes
  window without it. The resulting Exec lines are compared exactly by the
  validator.

Because the single-instance invoker exits as soon as it has raised the existing
window, the adapter records the invoker executable digest in its audit line
(`event=invoker value=<pid> exe_md5=<md5>`). A dead invoker PID is accepted
only with the pinned `/usr/bin/invoker` digest; a live invoker still has its
`/proc/<pid>/exe` and `/proc/<pid>/exe` MD5 checked as before.

Two more environment details are part of the same QEMU adaptation:

- the daemon receives `DBUS_STARTER_BUS_TYPE=session` and
  `DBUS_STARTER_ADDRESS=unix:path=/tmp/n00-shell-session-bus`, because
  applauncherd does not forward the activation markers that invoker received;
- `/var/run/single-instance-locks` (0700) and `/var/run/applauncherd.lock`
  (0600) are created for UID 29999, as the original single-instance plugin
  expects.

## Run it

These commands are implemented as an opt-in mode and are not part of the
default regression set. Calculator passes; the Notes-based ones still stop at
the keyboard blocker below:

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
| Default path | PASS — the direct `/usr/bin/invoker` excerpt is rejected in original observations and the existing `--usability-headless-diagnostic` (keyboard, Notes save, Calculator transitions) still passes unchanged. |
| Chinese launcher run | BLOCKED — `--launcher-chinese-headless-diagnostic` starts the original launcher and boosted Notes (PID 528), but the keyboard window is `map=0` in all seven stages. After `layout_en` the active window is Home instead of Notes (a tap meant for the missing keyboard), so the validator stops at "original Notes window is not focused in Chinese run". |

Still blocked in this draft:

1. **Notes keyboard input.** With the `-showWindow` workaround Notes opens its
   original "Add your first note" screen and its editor, and process/module
   identity for the boosted Notes passes (`QT_IM_MODULE=MInputContext` in its
   environment, `libminputcontext.so` mapped). However the Maliit keyboard
   window stays unmapped (in the same diagnostic the direct path maps it), so
   no key reaches Notes: the English keyboard probe stops at the saved-text
   check, and the Chinese Pinyin probe cannot be validated. Without
   `-showWindow`, the Notes window does not come up at all through the chain.

What the current evidence shows about that blocker:

- the boosted Notes process owns the `com.nokia.notes` name on the session bus
  (GetConnectionUnixProcessID answers with its PID), yet an Introspect call to
  that name times out with `NoReply`; the direct-mode instance answers. The
  same holds for the MApplication `launch` call that Calculator used to hit;
  the Calculator resume path now avoids that call through the original
  single-instance option;
- the M-input context is created during **M booster prewarm**, before the Notes
  icon tap: with `QDBUS_DEBUG=1` the launcher log already shows the
  `Properties.Get` on `org.maliit.server` `/org/maliit/server/address`
  succeeding before the tap, and `/proc/<booster-m>/maps` already contains
  `libminputcontext.so` while `QT_IM_MODULE=MInputContext` is in its
  environment. After the tap `pidof notes` is the same PID as `booster-m`: the
  booster process itself becomes the application, so it carries that
  prewarmed input context. The booster is also connected to the advertised
  Maliit private bus;
- the Maliit server log is byte-identical before and after the editor tap: the
  keyboard styles and MIm* widgets are already built when the IME starts. After
  the tap the IME log gains no line, the keyboard window (`00a00002`) stays
  `map=0`, and none of the recorded motion frames during the show interval
  contains a keyboard (the same probe on the direct path maps `00c00002`);
- instrumentation inside the **real** diagnostic flow (temporary probe-only
  libraries loaded through the launcher adapter for testing, with the repo
  left clean afterwards) recorded the complete client-side path after the
  editor tap: `MInputContext::setFocusWidget(view)` → `activateContext` +
  `updateWidgetInformation` → `QApplication::inputContext`/`focusWidget` (the
  same view) → `MInputContext::setFocusWidget(view)` →
  `MInputMethodState::requestSoftwareInputPanel` →
  `Maliit::requestInputMethodPanel` → `MInputContext::filterEvent` with event
  type 199 (`RequestSoftwareInputPanel`) → `GlibDBusIMServerProxy::showInputMethod`.
  So the boosted process does reach the client-side show call; this is not an
  IME-side map refusal;
- that show call did not produce a D-Bus message in the same process: no
  `dbus_connection_send`/`dbus_message_new_method_call` followed the
  `showInputMethod` entry, although the same process logs them for its other
  QDBus traffic and the interposed real symbols were verified non-null. Later
  in the same run the proxy reconnects: `GlibDBusIMServerProxy::connectToDBus`
  → address `Get` → `openDBusConnection` → `dbus_g_proxy_new_for_peer` →
  `MInputContext::onDBusConnection`, roughly 44 s after the tap. The working
  interpretation is that the private D-Bus-glib connection created during
  M-booster prewarm is not usable by tap time, so the client-side show request
  never leaves the process.

So the plugin initialisation and the private-bus connection existed at prewarm,
the whole MeeGoTouch show path runs after the editor gains focus and the show
request is made — but the client's connection to the Maliit server is not
usable at that moment. Why the prewarmed connection is lost and how to
re-establish it before the user types is unresolved.

A caution about earlier observations: a reduced probe harness that skipped the
virtual orientation provider (so the screen stayed rotated and taps at the
keyboard-probe coordinates hit nothing) had suggested that the show path was
never reached. Those observations are retracted; the diagnostics above were
re-run inside the real diagnostic with the orientation state intact and with
timestamped probes. (Interposing `QApplication::notify` had also stalled the M
booster prewarm and was removed.)

Because of the Notes blocker this stage is **not accepted** and the PR is a
draft. Nothing here is a device claim: this remains a QEMU experiment.

## Not covered yet

- Shared theme (PR 2.2): the mode still runs with `-local-theme` and
  `QT_GRAPHICSSYSTEM=raster`. Splash and animation handoff (PR 2.3) stay off.
- E-booster applications, `--type=e`, and any application other than Calculator
  and Notes.
- Chinese Notes typing/saving: the original-launcher run reaches the same keyboard
  blocker (see the table); the direct `--chinese-headless-diagnostic` baseline is
  unchanged.
- Performance pairs: the stage has no READY / cold-start / warm-resume paired
  timings yet; the Qt prewarm cost during startup is not measured here.
- Physical display/input behavior, frame rate, persistent profiles and
  non-snapshot use.
