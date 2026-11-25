# Startup and responsiveness

[简体中文](performance.zh-CN.md) · [Building](building.md) · [Validation](performance-validation.json)

Normal source launches and the combined usability regression now wait for actual compositor and Home readiness. The old unconditional compositor/Home sleeps are replaced by X11 ownership, original window identity and geometry, real compositor initialization events, and a nonempty Home frame that remains unchanged for five seconds. The original scrollbar must finish fading. The separate five-second settled phase, clock masking, input guard, executable identities, graphics error checks and animation validators remain in place. A missing or unstable desktop fails; it is not reported as a fast startup.

On the Cocoa readiness path with the original input method enabled, Home maps once the original compositor and System UI have started. The controller observes Home pixels while Maliit initializes. The observation completes after Maliit reports completion and the current Home frame meets the full quiet period. The boot movie starts when Home launches. The interactive launcher validates both services, compares the Home and settled frames, and checks the input barrier before enabling interaction.

The Cocoa controller reads PPM during the overlapping observation and captures both PPM and PNG at the Home and settled checkpoints. The ready launcher uses `root=/dev/mmcblk0p2 rootwait` to mount the second MMC partition when it becomes available. The fixed-wait launcher and call simulation use the numeric root argument expected by the call guest identity check.

`HARMATTAN_UI_STARTUP_WAITS=ready` selects this path; `fixed` retains the former 8-second compositor and 25-second Home waits for comparison. Historical diagnostics keep `fixed` unless explicitly overridden. The boot movie only covers startup; it does not make the guest faster.

## Reproduce a bounded comparison

Keep the same native build, guest inputs and tool selections from the build guide. Close other emulator runs first, leave the user profile unset, and run one guest at a time:

```sh
unset HARMATTAN_USER_PROFILE
for waits in fixed ready fixed ready fixed ready; do
  HARMATTAN_UI_STARTUP_WAITS="$waits" HARMATTAN_UI_NETWORK=off \
    HARMATTAN_UI_AUDIO=off sh scripts/harmattan-qemu/run-arm64-ui.sh --startup-headless-diagnostic
done
```

Each run creates an independent disk snapshot and exits after the normal interactive readiness checks. Compare `startup_wall_seconds` in its `ui/ready.json`; `phases` and `startup_observations` explain the waits. This timer starts with the QEMU process, excluding source/helper builds and disk preparation. It includes diagnostic observations. Guest memory is recorded in the final serial report. The headless result does not measure Cocoa presentation, physical input latency, cold host filesystem caches or a different Mac.

The paired measurements, exact runtime identity and regression scope are recorded in [performance-validation.json](performance-validation.json). A startup improvement does not establish a higher animation FPS or faster execution inside every application.

Three alternating pairs in the initial M5 Max readiness experiment produced these timings.

| Wait mode | Median startup | Range |
| --- | --- | --- |
| `fixed` | 68.839 s | 68.662–69.391 s |
| `ready` | 51.464 s | 51.441–51.677 s |

The median reduction was **17.375 seconds (25.24%)**. The separate audio-enabled regression opened original Notes in 2.493 seconds and observed a median 0.220-second key response in guest RAM. That key measurement includes a 120 ms press and sampling overhead; it is a current observation, not a before/after input improvement.

## Overlapping Cocoa startup checks

Two headless runs per configuration on the same M5 Max used the same QEMU 9.1.3 build and prepared PR1.3 guest, with audio and networking disabled. Every run reached `READY` after the normal checks.

| Configuration | Median | Range |
| --- | ---: | ---: |
| Sequential Home and Maliit checks | 53.32 s | 53.10–53.54 s |
| Overlapping Home and Maliit checks | 47.17 s | 46.66–47.68 s |
| Final source with overlap, MMC readiness and PPM observations | 45.20 s | 44.94–45.46 s |

Waiting for the MMC partition reduced time to the guest serial shell by about two seconds. Launching Maliit before System UI raised System UI readiness from roughly six to twenty seconds in both trials. Launching it immediately after System UI and before Home also prolonged startup in the observed trial. The default starts Maliit after Home maps and overlaps the Home observations with its initialization. In the final runs Maliit took 16.5–16.9 seconds to start. The guest reported six or seven one-second process-state waits and one or two failed D-Bus address queries.

## N00 eMMC block reads

Guest samples during Maliit startup captured page and buffer I/O waits while the MMC device read about 73 MiB system-wide. The host sample captured the OMAP DMA path calling the SD device one byte at a time, including a repeated backing-device check. The [eMMC read patch](../ports/qemu-n00/qemu-9.1.3-n00-mmc-block-read.patch) copies the payload of a complete 512-byte eMMC `CMD18` block in one operation. The byte path handles the first and last bytes, which retain the backing read, media checks, and block-count advancement. Short transfers, other devices and per-byte tracing use the existing path.

A single experimental QEMU binary switched between byte and block copying on the same M5 Max and PR1.3 guest. The four headless runs used independent snapshots with audio and networking disabled.

| eMMC reads | Startup to `READY` | Median | Maliit startup |
| --- | ---: | ---: | ---: |
| Per byte | 45.23, 45.25 s | 45.24 s | 16.62–16.96 s |
| Per block | 38.76, 36.72 s | 37.74 s | 10.99–12.54 s |

A clean build of the maintained patch reached `READY` in 37.89 and 40.60 seconds under the same headless diagnostic. The two runs spent 11.69 and 16.18 seconds in Maliit startup.

A default Cocoa window reached `READY` in 40.32 seconds and exited cleanly. The Cocoa usability diagnostic passed with audio enabled. The storage diagnostic verified identical system and home files after a profile restart and isolation of an independent snapshot. The checksums of two single-sector reads and one 64 KiB read matched the host disk clone.

## CPU frequency and memory

This board currently accepts exactly **512 MiB**, one **Cortex-A8**, and runs the ARM32 guest through TCG on the native ARM64 host. See the maintained [board patch](../ports/qemu-n00/qemu-9.1.3-n00.patch). `-m 1G` and additional vCPUs do not fit this board model. More RAM would first require compatible SDRAM mapping, boot information and guest-kernel validation.

TCG is not cycle-accurate hardware simulation. Changing a virtual clock or an instruction-counting ratio does not give the guest more host execution capacity; it can change device timing. The [QEMU TCG documentation](https://www.qemu.org/docs/master/devel/tcg-icount.html) explains that distinction. This change does not alter CPU clocks, guest RAM, animation duration or the original UI resources.

The observed Home baseline has substantial free guest memory and no swap. Extra RAM has no demonstrated benefit for that workload. Larger application working sets may behave differently and need their own pressure measurements. Further response work should use the existing input/framebuffer and CPU probes to identify execution, graphics-copy or service-wait costs. Those probes report sampled guest frames, not physical display FPS.

Existing downloaded preview applications do not acquire source changes automatically. This milestone validates the selected native source runtime; updated prebuilt packaging, native input latency and long sessions are separate checks.
