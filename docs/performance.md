# Startup and responsiveness

[简体中文](performance.zh-CN.md) · [Building](building.md) · [Validation](performance-validation.json)

Normal source launches and the combined usability regression now wait for actual compositor and Home readiness. The old unconditional compositor/Home sleeps are replaced by X11 ownership, original window identity and geometry, real compositor initialization events, and a nonempty Home frame that remains unchanged for five seconds. The original scrollbar must finish fading. Initial guest helpers are uploaded in one compressed archive, pre-Home daemon sockets and logs are polled at 20–50 ms instead of one-second sleeps, and once the five-second Home quiet period finishes, the settled phase collects its second process, service, X11 and framebuffer checkpoint immediately instead of sleeping another five seconds; fixed-wait runs and the early-input diagnostic retain the separate five-second settled wait. Clock masking, the input guard, executable identities, graphics error checks and animation validators remain in place. A missing or unstable desktop fails; it is not reported as a fast startup.

On the Cocoa readiness path with the original input method enabled, Home maps once the original compositor and System UI have started. The controller observes Home pixels while Maliit initializes, reuses unchanged raw readiness captures without repeating rotation or color-counting work, and verifies that the Home and settled checkpoints still match the settled readiness frame. The observation completes after Maliit reports completion and the current Home frame meets the full quiet period. The boot movie starts when Home launches. The interactive launcher validates both services, compares the Home and settled frames, and checks the input barrier through bounded 20 ms log polling before enabling interaction.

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

## Maliit startup variability

On the eMMC sector-copy build, two guest traces observed the original keyboard plugin mapped 0.66–0.89 seconds after launch. The first D-Bus owner query replied in 60–70 ms. The address method first replied 12.02–12.48 seconds after launch. Earlier address calls returned `NoReply` after the two-second reply timeout. The process was sampled waiting for file pages and buffers while the entire guest read 73.1–73.6 MiB through MMC. [D-Bus reply timeout](https://dbus.freedesktop.org/doc/dbus-send.1.html)

The 16.18-second run recorded five one-second process-state waits and three failed address queries. The 11.69-second run recorded three state waits and two failed address queries. The extra two state waits and one two-second reply timeout account for about four seconds of the difference.

Allowing the first address call ten seconds, with the same two-second timeout on retries, reduced failed address calls to one per run. In two runs per variant, the Maliit median moved from 13.52 to 13.09 seconds. The gain was within the observed run-to-run variation.

The [bounded eMMC read patch](../ports/qemu-n00/qemu-9.1.3-n00-mmc-read-window.patch) gathers at most 16 sectors from the remaining blocks in one N00 eMMC `CMD18` request. The controller still receives each sector at its original FIFO and DMA boundaries. New commands and resets discard the pending data. Each sector goes through the existing path when batching is unavailable or a backing read fails.

Four runs per variant alternated on the same experimental binary, M5 Max and PR1.3 guest. Each run used an independent snapshot with audio and networking disabled.

| Reads from the backing device | Startup median | Startup range | Maliit median | Maliit range |
| --- | ---: | ---: | ---: | ---: |
| One sector at a time | 37.28 s | 35.67–39.29 s | 11.58 s | 11.29–14.06 s |
| Up to 16 sectors within a command | 35.47 s | 33.11–37.10 s | 9.94 s | 8.84–10.96 s |

In a second comparison using the maintained invalidation and fallback logic, two runs per variant moved the startup median from 37.37 to 36.67 seconds and the Maliit median from 11.50 to 10.04 seconds. The ordinary clean build reached `READY` in 38.82 and 43.23 seconds headlessly, with Maliit using 11.01 and 16.51 seconds. A default Cocoa window reached `READY` in 43.28 seconds, with 10.25 seconds in Maliit, and exited cleanly. In that run, post-Home checks accounted for most of the difference from the earlier 40.32-second Cocoa run.

The audio-enabled Cocoa usability and profile restart diagnostics passed. Single-sector and 64 KiB reads matched the host clone by checksum. Two writes to the same 256 KiB guest file each matched their expected checksum after sync and a guest page-cache drop.

## Post-Home readiness checks

In the baseline measurements on the bounded eMMC read build (`cb35bf8`), post-`home_settle` checks still took 6.35 seconds headlessly (36.74 s total; 9.33 s in Maliit) and 7.93 seconds in a default Cocoa window (35.61 s total; 9.29 s in Maliit). After the five-second `home_settle` quiet period had already verified unchanged Home pixels, `settled` slept another five seconds; in Cocoa, that five-second idle pause after the boot movie ended also allowed host idle throttling to slow `settled`, `final`, lock-screen inspection and input release by roughly 3x, while one-second shell sleeps on the startup-input FIFO log could add whole seconds when a single-vCPU check ran before the guard process woke.

Removing the duplicate five-second sleep on non-input `ready` launches (while retaining it for `fixed` waits and `--exercise-startup-input`), polling the startup-input guard log at 20 ms in the same Perl FIFO helper, and replacing per-pixel Python rotation loops in `native_ppm` with slice rotation produced these timings on the same M5 Max, QEMU binary and PR1.3 guest:

| Mode | Before (`post-home_settle`) | After (`READY`) | After (`Maliit`) | After (`post-home_settle`) |
| --- | ---: | ---: | ---: | ---: |
| Headless `--startup-headless-diagnostic` | 36.74 s (6.35 s) | 28.91, 29.10 s | 9.00, 8.52 s | 1.54, 1.53 s |
| Default Cocoa window | 35.61 s (7.93 s); earlier 43.28 s | 30.70, 30.47 s | 10.08, 10.51 s | 1.35, 1.65 s |

Even with Maliit taking 10.08–10.51 seconds, both default Cocoa window runs reached `READY` in 30.47–30.70 seconds and exited cleanly, saving about 6.3–6.6 seconds in post-`home_settle` checks (and about 12.6–12.8 seconds relative to the earlier 43.28-second Cocoa observation). The `ready` early-input diagnostic retained its 5.36-second `settled` wait, discarded four early clicks and passed the Calculator check.

## Pre-Home polling and helper upload

In the 30.47–30.70-second Cocoa runs above, pre-Home preparation still uploaded 10–11 guest files one serial heredoc at a time (`guest_preparation`: 1.31 s), waited in one-second shell loops for `dsme`/`iphb`, the D-Bus/Xorg sockets, the startup-input guard log (`bootstrap`: 3.45 s), the virtual orientation provider (`orientation_start`: 1.31 s) and the theme daemon socket (`theme`: 1.08–2.10 s), and ran early `md5sum`/`dbus-send` polls on `sysuid` and `meego-im-uiserver` before their X11 statusbar pixmap or keyboard plugin and abstract socket existed.

Uploading the initial guest helpers in one length-prefixed gzip archive, replacing the one-second socket, log and orientation waits with 20–50 ms Perl checks, and waiting on the `ready` path for `sysuid` X11 statusbar readiness and `meego-im-uiserver` plugin/socket readiness before entering their unchanged D-Bus report loops produced these timings on the same M5 Max, QEMU binary and PR1.3 guest:

| Mode | Before (`02e7909`) | After (`READY`) | `bootstrap` | `orientation_start` | `Maliit` (`home_settle`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Headless `--startup-headless-diagnostic` | 28.91, 29.10 s | 26.13, 25.02 s | 1.24, 1.29 s | 0.36, 0.42 s | 9 s (12.92 s), 8 s (10.77 s) |
| Default Cocoa window | 30.70, 30.47 s | 25.26, 24.93 s | 1.21, 1.30 s | 0.37, 0.37 s | 8 s (12.16 s), 8 s (11.83 s) |

`guest_preparation` dropped from 1.31 to 0.62–0.67 seconds, `bootstrap` dropped by about 2.2 seconds, `orientation_start` dropped by about 0.9 seconds, and `Maliit` finished within the overlapping `home_settle` window so Home's scrollbar fade plus its required five-second quiet period governed completion. Both default Cocoa window runs reached `READY` in 24.93–25.26 seconds and exited cleanly. The `ready` early-input headless diagnostic and the audio-enabled Cocoa usability diagnostic passed.

## CPU frequency and memory

This board currently accepts exactly **512 MiB**, one **Cortex-A8**, and runs the ARM32 guest through TCG on the native ARM64 host. See the maintained [board patch](../ports/qemu-n00/qemu-9.1.3-n00.patch). `-m 1G` and additional vCPUs do not fit this board model. More RAM would first require compatible SDRAM mapping, boot information and guest-kernel validation.

TCG is not cycle-accurate hardware simulation. Changing a virtual clock or an instruction-counting ratio does not give the guest more host execution capacity; it can change device timing. The [QEMU TCG documentation](https://www.qemu.org/docs/master/devel/tcg-icount.html) explains that distinction. This change does not alter CPU clocks, guest RAM, animation duration or the original UI resources.

The observed Home baseline has substantial free guest memory and no swap. Extra RAM has no demonstrated benefit for that workload. Larger application working sets may behave differently and need their own pressure measurements. Further response work should use the existing input/framebuffer and CPU probes to identify execution, graphics-copy or service-wait costs. Those probes report sampled guest frames, not physical display FPS.

Existing downloaded preview applications do not acquire source changes automatically. This milestone validates the selected native source runtime; updated prebuilt packaging, native input latency and long sessions are separate checks.
