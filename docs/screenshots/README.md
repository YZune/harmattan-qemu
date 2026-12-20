# Runtime screenshots

[简体中文](README.zh-CN.md) · [Project](../../README.md)

These five PNGs are unedited captures from QEMU guest runs on an Apple Silicon Mac. The first three are from the clean-build guest regression on 2026-09-05; the last two are from the bounded Simplified Chinese/Sogou Pinyin diagnostic on 2026-12-20.

| Capture | What it shows | Original output filename |
| --- | --- | --- |
| [home.png](home.png) | Original Home launcher, including partially visible next-row icons | `settled.png` |
| [calculator.png](calculator.png) | Calculator after the diagnostic entered `2 + 3 =`, displaying `5` | `calculator-sum.png` |
| [notes-keyboard.png](notes-keyboard.png) | Notes after typing `Qemux` and deleting the last character, with the original Maliit keyboard and word suggestion | `keyboard-deleted.png` |
| [chinese-home.png](chinese-home.png) | Simplified Chinese Home labels on the 480×864 QEMU surface | `settled.png` |
| [chinese-pinyin.png](chinese-pinyin.png) | Original Notes with `nihao` typed on the Sogou Pinyin layout and its candidate ribbon (`你好` first) | `pinyin-candidates.png` |

The Notes content is test input. No account data or personal notes were used for these captures. The statusbar is the original UI; its battery and cellular indicators do not represent real simulated device services.

## Capture provenance

### English desktop captures (2026-09-05)

- Host: Apple Silicon ARM64, macOS 26.6.2.
- Emulator: clean QEMU 9.1.3 build with the port's Cocoa-interaction support; this run selected `-display none`.
- QEMU SHA-256: `0454a1243cf6ca38924bf818b4761e14c8100404d753d19c9bd49201fe8c68f5`, matching [release-validation.json](../release-validation.json).
- Guest: PR1.0-era emulator kernel/adaptation with prepared PR1.3 userspace, as described in [Building](../building.md).
- Run identifier: `run.E1swqs/ui`; QEMU exited with status 0 after the joint usability diagnostic.
- Capture: the `capture()` helper in [diagnose-arm64-shell.py](../../scripts/harmattan-qemu/diagnose-arm64-shell.py) pauses guest execution, exports PNG/PPM through QMP `screendump`, then resumes it.
- Files: 480 × 864 pixels each, copied byte-for-byte from the original outputs. No cropping, compositing, skin artwork, retouching, or generated replacement UI was added.

### Simplified Chinese captures (2026-12-20)

- Host: Apple Silicon ARM64, macOS 27.2.1 (26B131).
- Emulator: the existing QEMU 9.1.3 Cocoa-interaction build used for the surrounding regression; QEMU SHA-256 `e91b31dd54a717388148e796503ff6d0327ae1ba5a9f67bd978d7502166fac17`; the run selected `-display none`.
- Guest: PR1.0-era emulator kernel and adaptation with the prepared PR1.3 userspace, as described in [Building](../building.md).
- Run identifier: `run.QN5s1k/ui`; the bounded `--chinese-headless-diagnostic` run exited with status 0.
- Capture: the same `capture()` helper in [diagnose-arm64-shell.py](../../scripts/harmattan-qemu/diagnose-arm64-shell.py) pauses guest execution, exports PNG/PPM through QMP `screendump`, then resumes it.
- Files: 480 × 864 pixels each, copied byte-for-byte from the original outputs. The Chinese labels, MHei glyphs and Sogou candidates are original guest software; `你好` is diagnostic input entered through QMP touches on the original Maliit keyboard.
- Scope: see [Simplified Chinese and Sogou Pinyin](../chinese.md) and its [validation record](../chinese-validation.json).

These are QEMU guest-surface screenshots, not captures of a macOS window or the separate browser prototype. They demonstrate those guest states. They do not measure animation FPS, input latency, macOS window rendering, or physical mouse interaction. Static screenshots do not establish compatibility for other applications.

After completing the build and input setup, run:

```sh
sh scripts/harmattan-qemu/run-arm64-ui.sh --usability-headless-diagnostic
sh scripts/harmattan-qemu/run-arm64-ui.sh --chinese-headless-diagnostic
```

Look for the three original filenames in the new run's `ui/` directory. Timestamps and runtime state may differ; a rerun is not expected to reproduce identical screenshot hashes. The publication check pins the current reviewed bytes in [check-public-tree.py](../../scripts/check-public-tree.py). Replacing a screenshot requires inspecting the new capture, updating its provenance, and updating that hash explicitly.

## Attribution

The depicted interface, icons, typography, and trademarks are the original work of Nokia and their respective rights holders. These captures document the emulator's behavior. The project's GPL notice does not relicense the depicted content; see [NOTICE](../../NOTICE). No firmware, font file, or standalone theme asset is supplied by this gallery.
