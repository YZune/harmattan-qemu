# Cocoa two-finger scrolling

[简体中文](trackpad.zh-CN.md) · [Building](building.md) · [Validation](trackpad-validation.json)

Fresh `--cocoa-interaction` builds map two-finger horizontal and vertical scrolling to the existing guest touchscreen. Wait for `READY`, place the pointer over the guest display or its interactive glass edge, then swipe. Original Home, compositor and application code interprets the touch. Lifting the fingers releases it; the guest retains its own inertia and animation timing.

The adapter consumes host momentum after a captured gesture, preventing a second drag. AppKit deltas already include the user's natural-scrolling preference. Ordinary wheels, precise devices without gesture phases, and scrolling with Command/Option/Control/Shift keep the existing wheel path. Resting fingers do not create a tap. Mouse dragging and edge gestures remain available.

Input is scoped to the guest view in its key window. A gesture can start only after the original startup checks and input-guard release. Focus loss, cancellation, resizing, framebuffer/mouse-mode changes, pause and physical mouse presses release the synthetic touch. Interrupted sequences cannot resume halfway through. Touches stay within the display; reaching an edge does not lift and re-press them.

Use `HARMATTAN_UI_TRACKPAD=off` to compare with previous wheel behavior; the default is `on`. Rebuild and restart to use this change. Existing preview apps and running processes are not updated automatically.

## Implementation and reference

`ports/qemu-n00/n00-trackpad.h` owns gesture state. `qemu-9.1.3-n00-trackpad.patch` integrates with existing Cocoa mouse delivery and interruption paths, after the UART patch. The Linux frontend does not use this adapter. Guest libraries and gesture/kinetic-scroll implementations are unchanged.

The design was informed by [HyperOS-AVD's host adapter](https://github.com/NEORUAA/HyperOS-AVD/blob/main/native/emulator_srgb.m), inspected on 2026-11-10, Git blob `753b104977cbbb06756a1fca406e9cf20e6faa5b`: translate the direct scroll phase into touch and leave inertia to the guest. This implementation integrates into maintained QEMU source using Harmattan's existing coordinate and startup contracts.

## Validation tools and limits

With Python 3.12 or newer, run `python3 -B -m unittest discover -s scripts/harmattan-qemu/tests -p 'test_cocoa_trackpad.py' -v`. Native AppKit tests cover phases, scaled coordinates, cancellation, layout/focus changes, readiness, mouse conflicts, wheel fallback and momentum suppression. These use synthetic events, not physical fingers.

`scripts/harmattan-qemu/tests/post-trackpad-events.m` is an explicit runtime probe, compiled with `clang -framework Cocoa`. Its arguments are the task's running `org.harmattan.qemu.n9` PID, global screen X/Y, per-event X/Y deltas, step count, interval in milliseconds and ending (`end`, `cancel`, `momentum`, `hold`). It rejects another app identity and checks before each system-routed CoreGraphics event that the selected process is foreground and owns the top normal window at the event location. Direct PID posting did not establish the scroll event's AppKit window association in the recorded run. Event-posting access must already be available. Follow a held probe with cancellation or a fresh gesture before leaving the session.

For a private trace, set `N00_COCOA_TRACKPAD_TRACE` to a new file path before launch. The file is exclusively created and records guest-view coordinates (Cocoa bottom-left origin), phases and suppressed host momentum. Existing mouse delivery then applies the guest input transform. Tracing defaults off and does not alter the strict GPU log validator. Timestamps are host event times, not guest presentation times or FPS.

The validation record separates host tests, native graphics, the fresh build, bounded guest regression, synthetic input into the running Cocoa window and physical input. Screenshots alone do not establish inertia or input latency: compare post-release guest movement with the absence of further delivered touch motion.
