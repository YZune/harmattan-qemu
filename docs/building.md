# Build and run

[简体中文](building.zh-CN.md) · [Input provenance](sources.md) · [Status](status.md)

Original retail boot/modem payload preparation is a separate [boot-chain input step](boot-chain.md); it does not replace the documented direct-kernel launcher.

## Supported starting point

This build/run guide targets **Apple Silicon macOS on APFS**. The experimental **Linux x86_64** path has separate [dependencies, design and commands](linux.md), plus an opt-in [Godot native window](linux-native.md); use those guides on Linux. The remainder of this page describes the macOS path. QEMU 9.1.3 is pinned because its OMAP foundations match this port, not because it is the newest QEMU release.

The separate [experimental PR1.3 kernel build](kernel.md) uses a Linux build environment and preserves the original Aegis implementation. It does not change the default SDK kernel or establish full device-service readiness.

There are two independent entry points:

1. **Source work:** host tests and building QEMU/DGLES from public source inputs.
2. **System execution:** additionally supply the historical kernel, adapted PR1.3 guest disk, and read-only guest filesystem used for linking helpers.

For the supported original SDK installer and PR1.3 firmware, [Get guest inputs](guest-inputs.md) provides exact downloads and a local disk preparation script. A source DVD is not a bootable image. You can also contribute through host tests and source builds without guest inputs.

## 1. Host tools

Install Xcode Command Line Tools and provide Python 3.12, Ninja, pkg-config, GLib, Pixman, libslirp, libpng (for guest diagnostic screenshots), and a native C compiler. Homebrew users can install missing tools with:

```sh
brew install python@3.12 ninja pkgconf glib pixman libslirp libpng
export PATH="$(brew --prefix python@3.12)/libexec/bin:$PATH"
```

Guest helper builds additionally need an LLVM Clang with the ARM backend and `ld.lld`, plus `debugfs` from e2fsprogs. Apple's system linker alone is insufficient. One installation option is:

```sh
brew install llvm lld e2fsprogs
export HARMATTAN_ARMEL_CLANG="$(brew --prefix llvm)/bin/clang"
export HARMATTAN_DEBUGFS="$(brew --prefix e2fsprogs)/sbin/debugfs"
export PATH="$(brew --prefix lld)/bin:$PATH"
```

These commands describe a portable tool selection; the original research used an LLVM toolchain bundled with DevEco Studio. `HARMATTAN_ARMEL_CLANG` accepts that compiler too. A different compiler must pass the guest helper and runtime checks before its output is considered validated. Use `HARMATTAN_PYTHON`, `HARMATTAN_NINJA`, and `HARMATTAN_BUILD_JOBS` to select Python, Ninja, and parallelism.

```sh
python3 scripts/check-environment.py
python3 -B -m unittest discover -s scripts/harmattan-qemu/tests -p 'test_*.py'
```

## 2. Public source inputs

Place these files under the ignored `downloads/tools/` directory, or use the named environment variables:

| Input | Location | Override |
| --- | --- | --- |
| QEMU 9.1.3 release archive | `downloads/tools/qemu-9.1.3.tar.xz` | `HARMATTAN_QEMU_TARBALL` |
| PR1.3 DGLES source package | `downloads/tools/gles-libs_1.4.2-3+0m6.tar.gz` | `HARMATTAN_GLES_TARBALL` |

Obtain QEMU from its [official release archive](https://download.qemu.org/qemu-9.1.3.tar.xz). The DGLES package is in the Harmattan PR1.3 source DVD's `sources/` directory and the project's Preview 1 source kit; the [exact source-kit download, member and hash](linux.md#2-obtain-the-pinned-public-sources) provide a reproducible acquisition route. [sources.md](sources.md) and [inputs.json](inputs.json) provide the exact checksums. Both build scripts reject mismatched archives before extraction.

## 3. Native build

```sh
# Optional: board/display build without the host GLES bridge.
sh scripts/harmattan-qemu/build-arm64-port.sh --headless

# Normal interactive path: build the host library, then QEMU.
sh scripts/harmattan-qemu/build-dgles2-host.sh
python3 -B scripts/harmattan-qemu/smoke-dgles-host.py
sh scripts/harmattan-qemu/build-arm64-port.sh --cocoa-interaction
```

DGLES execution needs a macOS graphics session. Build-only success does not validate rendering. Output lives under ignored `extracted/qemu-arm64-port/`; `HARMATTAN_PORT_WORKSPACE` changes the QEMU workspace and `HARMATTAN_DGLES_WORKSPACE` changes the DGLES workspace. With a custom DGLES location, set `HARMATTAN_DGLES_ROOT` to its built `gles-libs-1.4.2/dgles2` directory when building QEMU.

The maintained patch order is in [architecture.md](architecture.md). The build script applies it. Use a fresh workspace after changing patches; do not replace its pinned archive with another QEMU version.

The first QEMU configure may fetch pinned subprojects from the upstream locations declared in the release's Meson wrap files. Network access is needed when those dependencies are absent. If a fetch is interrupted and leaves a partial subproject, retry in a fresh workspace; archive hash verification does not validate an incomplete dependency checkout.

The local `.app` still references the selected DGLES and Homebrew libraries. Moving those dependencies requires rebuilding. Use the separate [release packager and prebuilt guide](releases.md) for a relocatable application with bundled dependencies.

## 4. User-supplied guest inputs

The normal launcher expects this layout:

```text
extracted/
  pr1.0-qemu-adaptation/
    zImage-2.6.32.26-qemu
    qemu-adaptation.tar.gz
    usr/lib/libEGL.so.1.3.0
    usr/lib/libGLES_CM.so.1.4.5
    usr/lib/libGLESv2.so.1.4.9
    usr/lib/xorg/modules/drivers/omapfb_drv.so
  hybrid-pr1.3-qemu/
    arm-qemu-rm680-image-pr1.3-ui.raw
    pr1.3-rootfs-qemu-rescue.ext4
```

`inputs.json` describes required and optional files. If you have an existing research workspace with this layout, import an explicit allowlist into the new checkout:

```sh
python3 scripts/import-local-inputs.py /path/to/your/research-workspace
python3 scripts/import-local-inputs.py /path/to/your/research-workspace --apply
python3 scripts/check-environment.py --guest
```

The first command is a dry run. The second refuses existing destination files, validates pinned inputs, and APFS-clones large disk files. It never imports logs, accounts, arbitrary folders, or firmware into Git. The main guest disk is prepared local state and has no universal release checksum; the importer records its size and does not claim to validate its contents. Use a trusted, quiescent source copy without personal data.

For manual placement, `HARMATTAN_KERNEL`, `HARMATTAN_GUEST_IMAGE`, and `HARMATTAN_PUBLIC_ROOTFS` can override the kernel, main disk, and helper-linking filesystem. Adaptation libraries retain the documented relative location.

To use the output of [Get guest inputs](guest-inputs.md) for a source build, select that output and copy only the three required SDK link libraries into the ignored layout. `cp -n` preserves any existing files; the builders reject mismatched hashes.

```sh
HARMATTAN_PREPARED="$PWD/extracted/guest-from-original-media"
export HARMATTAN_KERNEL="$HARMATTAN_PREPARED/zImage-2.6.32.26-qemu"
export HARMATTAN_GUEST_IMAGE="$HARMATTAN_PREPARED/harmattan-pr1.3.raw"
export HARMATTAN_PUBLIC_ROOTFS="$HARMATTAN_PREPARED/pr1.3-rootfs-qemu-rescue.ext4"
mkdir -p extracted/pr1.0-qemu-adaptation/usr/lib
for library in libEGL.so.1.3.0 libGLES_CM.so.1.4.5 libGLESv2.so.1.4.9; do
  cp -n "$HARMATTAN_PREPARED/overlay/usr/lib/$library" extracted/pr1.0-qemu-adaptation/usr/lib/
done
```

Keep these environment selections for the build and run commands. The separate preparation script has already applied the UI overlay to its output disk; do not apply it again to an original image.

### What a prepared disk contains

The research layout uses an MBR disk with the PR1.3 ext4 root on partition 2 and home data on partition 3. The original research commands address partition 2 as `root=0xB302`. The Cocoa readiness launcher can wait for the same partition as `/dev/mmcblk0p2`. The disk must contain the QEMU rescue `preinit` and the applied PR1.0 adaptation plus UI startup scripts. Raw capacity must be nonzero and at most 32 GiB. The recorded baseline is a sparse 30 GiB disk.

The source helpers for this stage are `preinit-rescue.sh`, `scripts/build-pr13-qemu-ui-overlay.sh`, and `apply-pr13-ui-overlay.sh`. The overlay builder requires the extracted historical adaptation files above. The apply script runs **inside a derived Harmattan guest only**: it writes guest `/usr`, `/lib`, and service permissions. Do not execute it against the host or a physical phone. It does not extract retail firmware or assemble the disk's partitions for you.

## 5. Run and diagnose

```sh
# Wait for READY before interacting. Default: portrait, no artwork.
sh scripts/harmattan-qemu/run-arm64-ui.sh

# Bounded combined regression; starts its own guest and exits.
sh scripts/harmattan-qemu/run-arm64-ui.sh --usability-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --usability-diagnostic
```

By default the launcher builds helpers as needed, creates a private APFS clone plus a qcow2 layer, and uses `-snapshot`; guest writes are discarded at exit. Explicit [user profiles](storage.md) retain saved files across launches. Each run's diagnostic files remain in a uniquely named ignored directory. Close the source disk's writer before cloning it.

Normal interaction enables WFI, input-driven activity, the original keyboard and animations, and display handoff. Splash stays disabled.

For the opt-in [Simplified Chinese session](chinese.md), set `HARMATTAN_UI_CHINESE=on` (the original Maliit keyboard is required), or run the bounded Pinyin diagnostic. The default remains the original UK English session.

```sh
HARMATTAN_UI_CHINESE=on sh scripts/harmattan-qemu/run-arm64-ui.sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-profile-diagnostic
```

The [original PR1.3 launcher](launcher.md) is an opt-in experiment and is off
by default. The launcher modes require the original System UI and Maliit
keyboard, portrait `--device-orientation display`, no splash and a disposable
snapshot; they are validated for Calculator and Notes. Because the launcher
rewrites the snapshot's invoker and application entries, the launcher rejects
`HARMATTAN_USER_PROFILE` before opening the profile: `HARMATTAN_UI_LAUNCHER=original`
cannot be combined with a persistent profile.

Fresh Cocoa interaction builds support [two-finger horizontal and vertical scrolling](trackpad.md), with gesture recognition and inertia retained in the guest.

For a Finder shortcut, generate an ignored `artifacts/local/Run N9.command` with your verified build and tools. This example explicitly enables networking, CoreAudio output (install PulseAudio first), and the selected Python's CA trust store for HTTPS:

```sh
python3 scripts/create-local-launcher.py \
  --build-root "$HARMATTAN_PORT_WORKSPACE/qemu-9.1.3-interaction/build-arm64-interaction" \
  --armel-clang "${HARMATTAN_ARMEL_CLANG:-clang}" \
  --debugfs "${HARMATTAN_DEBUGFS:-debugfs}" --network user --audio pulse --ca-certificates host
```

Add `--replace` to update an existing shortcut while retaining its exact previous contents in a private backup. The generator records the chosen build separately from the run workspace, checks both the plain and Cocoa binaries for the networking patch, and retains explicit environment overrides. It prints the selected network/audio/browser modes at launch. Non-audio diagnostics keep audio off. Existing windows retain their original settings until restarted; updating source alone does not update an older shortcut or binary. See the [entry validation record](local-launcher-validation.json). The separate [browser](browser-validation.json) and [ringtone](ringtone-validation.json) records cover the original application paths; HTTP/PCM diagnostics alone do not establish those results.

To add a separate [basic web](networking.md#optional-basic-web-mode) shortcut, repeat the generator command with `--browser-mode basic --name 'Run N9 Basic Web.command'`. This leaves the original shortcut intact. Basic mode disables webpage JavaScript; the default remains `original`. The name must be a plain `.command` filename inside `artifacts/local`.

[Startup readiness](performance.md) replaces fixed waits in normal interaction and combined usability runs. `--startup-headless-diagnostic` checks that same startup and exits without opening a window.

Fresh Cocoa interaction builds show the [original boot movie](boot-animation.md) over the startup checks by default. The prepared disk supplies the movie; the source and app contain no boot artwork. Diagnostics keep the real framebuffer visible. This presentation does not shorten the existing guest waits.

Useful overrides:

| Variable | Values / use |
| --- | --- |
| `HARMATTAN_USER_PROFILE` | Private persistent profile directory; unset by default; interactive use only; rejected with `HARMATTAN_UI_LAUNCHER=original` |
| `HARMATTAN_UI_NETWORK` | `off` (default) / `user`; [SDK Ethernet, DHCP and user networking](networking.md) |
| `HARMATTAN_UI_CA_CERTIFICATES` | `off` (default) / `host`; [temporary CA trust from the selected Python](networking.md) |
| `HARMATTAN_UI_BROWSER_MODE` | `original` (default) / `basic`; [optional browsing with webpage JavaScript disabled](networking.md#optional-basic-web-mode), requires `user` networking |
| `HARMATTAN_UI_AUDIO` | `off` (default) / `pulse`; [private CoreAudio output](audio.md), with SDK networking |
| `HARMATTAN_UI_MEDIA_LIBRARY` | `off` (default) / `on`; [original Music library](audio.md#original-music-library) in a disposable PR1.3 session |
| `HARMATTAN_UI_STARTUP_WAITS` | `ready` (interactive/usability/startup diagnostic default) / `fixed` (historical diagnostic default) |
| `HARMATTAN_UI_INPUT_ACTIVITY` | `on` / `off`; activity releases after 8 seconds without input |
| `HARMATTAN_UI_SKIN` | `off` (source default) / `frame` (code-drawn, release default) / `black` (requires separately obtained artwork and rebuild) |
| `HARMATTAN_UI_LOCKSCREEN` | `on` (interactive default) / `off`; [original standby clock, lock screen and shell side key](lockscreen.md) |
| `HARMATTAN_UI_CALL_LOCKSCREEN` | `off` (default) / `on`; requires call simulation and lockscreen, see [locked incoming calls](call-simulation.md#locked-incoming-calls) |
| `HARMATTAN_UI_KEYBOARD` | `on` / `off` |
| `HARMATTAN_UI_CHINESE` | `off` (default) / `on`; [Simplified Chinese locale, MHei font and Sogou Pinyin](chinese.md), requires the original keyboard |
| `HARMATTAN_UI_LAUNCHER` | `direct` (default) / `original`; [original PR1.3 invoker/applauncherd/booster chain](launcher.md), limited to Calculator/Notes diagnostics, validated for Calculator and Notes; requires a disposable snapshot and is rejected with `HARMATTAN_USER_PROFILE` |
| `HARMATTAN_UI_TRACKPAD` | `on` (default) / `off`; [Cocoa two-finger touch scrolling](trackpad.md) |
| `HARMATTAN_UI_BOOT_ANIMATION` | `on` (interactive default) / `off` (show startup directly); requires a fresh Cocoa interaction build |
| `HARMATTAN_UI_HANDOFF` | `on` / `off` |
| `HARMATTAN_UI_RUNTIME` | `responsive` (default) / `legacy` (diagnostic comparison) |

Some historical diagnostic modes intentionally use older defaults. A passing combined usability run does not imply every legacy mode passes. `run-pr13-ui.sh` is the historical x86/Rosetta route and writes a persistent derived disk; it is not the recommended native snapshot launcher.

## Troubleshooting

- **Missing archive:** use the exact source package and verify its hash; do not substitute a nearby version.
- **Missing guest input:** consult the manifest. Building QEMU does not create the guest disk.
- **APFS clone failure:** keep the source and runtime workspace on a compatible APFS volume.
- **Guest linker failure:** select LLVM with ARM support and lld; verify `debugfs` and pinned libraries.
- **No graphics session:** run the native graphics test in a logged-in macOS desktop session.
- **Artifact moved:** rebuild the `.app` with the desired library locations.
- **Blank startup:** wait for `READY`, inspect the new run directory, and report the exact command plus a short sanitized failure excerpt.

Optional [sound output](audio.md) uses a separate host PulseAudio installation: `brew install pulseaudio`, then `HARMATTAN_UI_AUDIO=pulse`. The audio diagnostic also uses the existing guest linking prerequisites.

See the [device-service experiment](device-services.md) for original BME hardware prerequisites and the standalone diagnostic. It is disabled by default and does not make complete cellular and power services ready.

The same page documents the independently opt-in SSI controller (`HARMATTAN_N00_SSI=on`) and its firmware-free MMIO/GDD diagnostic. SSI defaults to off and has no modem peer.
