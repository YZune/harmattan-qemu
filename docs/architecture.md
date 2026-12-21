# Architecture and patch ownership

[简体中文](architecture.zh-CN.md)

## Boundaries

| Layer | Ownership | Main source |
| --- | --- | --- |
| Host emulator | QEMU 9.1.3 plus forward-ported Nokia N00 devices | `ports/qemu-n00/` |
| Host graphics | Nokia DGLES with Cocoa FBO or Linux OSMesa adaptation | `ports/dgles2/` |
| Experimental Linux window | Godot framebuffer/input frontend; private local bridge to the controller | `ports/linux-native-ui/`, `linux-live-bridge.py`, `native-supervisor.py`; see [native design](linux-native.md#design-and-scope) |
| Guest kernel and adaptation | User-supplied PR1.0 emulator kernel and graphics ABI | External inputs |
| Experimental PR1.3 kernel | Original DVD kernel plus QEMU adaptation and build compatibility | `ports/guest-kernel/`, `build-pr13-kernel.sh`; see [kernel](kernel.md) |
| Guest product software | User-supplied PR1.3 original libraries and applications | External inputs |
| Guest compatibility | Small, scoped helpers loaded into disposable runs | `scripts/harmattan-qemu/*-guest.c` and guest scripts |
| Validation | Host unit tests, QMP input, guest identity and pixel checks | `scripts/harmattan-qemu/tests/` and diagnostic scripts |

`n00-port-spike` is an experimental machine. It directly boots an ARM32 kernel; it does not recompile Harmattan for AArch64. The display follows Nokia's generic DPI path, not the retail DSI panel transport. Power behavior includes direct-boot presets and limited idle compatibility, not a complete power-off/resume model.

## Maintained QEMU patch order

The prefix below is `qemu-9.1.3-n00`. The builder selects only the appropriate optional stages for each mode.

| Order | Suffix | Purpose |
| --- | --- | --- |
| 1 | `.patch` | Board, SDRC, MMC, ARM boot, OMAP DMA |
| 2 | `-display.patch` | I²C, TWL, DSS and framebuffer decoding |
| 3 | `-gles.patch` | Guest graphics protocol and host worker bridge |
| 4 | `-gles-render.patch` | Limited GLES2 shader/texture/buffer drawing |
| 5 | `-gles-public.patch` | Original public EGL/GLES lifecycle |
| 6 | `-gles-shell.patch` | Calls required by original Qt/Home |
| 7 | `-input.patch` | MXT/GPIO and single-touch input |
| 8 | `-portrait.patch` | Display rotation and input transform |
| 9 | `-idle.patch` | WFI and limited clock/power compatibility |
| 10 | `-profile.patch` | Optional timing instrumentation |
| 11 | `-scanout-probe.patch` | Optional refresh experiments |
| 12 | `-activity-probe.patch` | Optional Cocoa activity experiment |
| 13 | `-interaction-activity.patch` | Input activity acquisition and expiry |
| 14 | `-n9-skin.patch` | Optional host view and edge input geometry |
| 15 | `-cocoa-shutdown.patch` | Asynchronous AppKit termination and cleanup |
| 16 | `-n9-frame.patch` | Original code-drawn frame for prebuilt distribution |
| 17 | `-boot-animation.patch` | Host presentation of the user's original boot movie |
| 18 | `-network.patch` | SDK SMC91C111 Ethernet on GPMC CS1/GPIO54, with SLIRP |
| 19 | `-storage-shutdown.patch` | Defer Cocoa profile exit until the controller flushes guest files |
| 20 | `-sdk-power.patch` | Experimental SDK chargers, gauge and TWL battery ADC |
| 21 | `-sdk-cal-storage.patch` | Experimental volatile OneNAND, mapped DMA access and diagnostic output |
| 22 | `-ssi.patch` | Opt-in one-port SSI, PIO/IRQ and basic unlinked GDD; no modem peer |
| 23 | `-control-status.patch` | Original GP CONTROL_STATUS strap and byte lanes; no ROM/monitor |
| 24 | `-gp-cache-monitor.patch` | Opt-in GP cache API 1 monitor; unsupported SMC calls stop |
| 25 | `-uart-offset.patch` | OMAP UART extended offsets and physical byte fallback |
| 26 | `-trackpad.patch` | Cocoa two-finger touch scrolling and interruption cleanup; guest-owned inertia |
| 27 | `-mmc-block-read.patch` | Bulk copy for complete N00 eMMC sectors with the original command, FIFO and DMA boundaries |
| 28 | `-mmc-read-window.patch` | Batch backing reads within one bounded N00 eMMC command |

The normal `--cocoa-interaction` build includes the idle/input activity path and the host view/shutdown code. It does not require artwork. The DGLES patch applies to a different source archive; never apply it to the QEMU tree.

The explicit `--linux-interaction` mode applies the maintained board/graphics stack, then the Linux OSMesa and early-cleanup patches. It disables Cocoa/GTK/SDL/VNC. The DGLES OSMesa patch follows the existing Cocoa patch in the separate DGLES source tree; host selection keeps the backends distinct. See the [Linux design](linux.md#design) for ownership, teardown and transport details.

## Guest graphics and UI

Original guest EGL/GLES libraries call the old kernel graphics interface. The QEMU bridge decodes the supported call subset, copies bounded guest memory, and executes host graphics work through DGLES. This is not a full PowerVR SGX implementation or complete EGL/GLES conformance.

Original Xorg, Qt, Home, and compositor remain in the guest. Small helpers adapt verified matrix, pixmap, stacking, handoff, and orientation behavior. ABI-sensitive helpers pin the guest library hashes; a different image requires new source/ABI verification. The normal path retains original animation transforms and timing, while splash remains disabled.

The opt-in [Simplified Chinese session](chinese.md) restores the PR1.3 locale, MHei font, Sogou engine mapping and dual English/Pinyin keyboard selection through scoped guest setup and host validators; it does not change QEMU or DGLES source.

An opt-in [original PR1.3 launcher stage](launcher.md) adds a QEMU-only credential adapter and a separate activation/identity path for the stock invoker, applauncherd and M Booster, limited to Calculator and Notes. Its host validators pin component digests and require booster module mappings, a single mapped managed X11 window per observation (counted by PID and WM_CLASS before geometry, including signed offsets), complete X11 inspection markers, Notes-above-Home / Home-above-Notes managed stacking order, exactly one application grant per audit period, and an ordered immutable invoker audit history in which a single-instance re-tap adds one previously unseen positive invoker PID (never an invoker PID already live earlier in the period, including the period's initial snapshot, and never the Home, app, daemon or booster PID) while the original application PID and window stay unchanged (a verified invoker may exit between observations); the default direct-invoker path is unchanged. The stage is validated for Calculator and Notes; shared theme, splash and paired performance remain out of scope, and the launcher refuses a persistent user profile before opening it.

The [boot presentation](boot-animation.md) is a separate Cocoa overlay. It reads the original movie from the private disk clone and leaves guest pixels, QMP captures and startup validators intact. It does not enable application splash composition or restore the complete retail boot/service graph.

## Changes made for the public source distribution

- No-skin default; the build accepts an absent optional artwork file.
- Kernel and main guest disk can be selected through environment variables.
- Guest compiler/debugfs selection no longer assumes one developer's IDE installation.
- Skin geometry tests use a synthetic transparent image instead of redistributing artwork.
- Explicit input import/check tools and paired English/Chinese entry documents.

No original firmware or existing research checkout is modified by exporting this repository.
