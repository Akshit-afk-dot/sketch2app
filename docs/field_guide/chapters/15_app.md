---
num: 15
part: Part I · The app
title: The app and its engineering
lead: The Android app as a user sees it, the pipeline's fallback machinery, the crash breadcrumbs that diagnosed a native crash on a phone with no debugger, the build system that keeps a nearly full disk alive, and every pinned dependency.
---

## What the user sees

![The app: (a) first run, leading with the headline feature; (b) the live preview of a sample, with chips for screens, time and which stage fell back; (c) the generated Flutter code in an editor-style view.](../figures/app_screens.png){w=96% photo}

The app (`app/`, Flutter 3.44, Dart 3.12, package `dev.sketch2app.sketch2app`) is built around three tabs in a **bottom navigation bar**: **Sketch**, **Preview**, **Code**.

| Area | Behaviour |
|---|---|
| **Sketch** | the canvas (chapter 4). Empty, it shows a welcome card that leads with the headline feature: **Take a photo**, **Choose from gallery**, **Draw on the canvas**, plus *Try a sample* and *How to sketch* (the cheat sheet). A **Convert** button appears only once there is ink. |
| **Photo import** | the extracted strokes appear over the faded photo (editable: erase strays), and conversion starts immediately; samples and photo imports open the preview directly |
| **Preview** | the live interactive app inside a phone mockup with a status bar in the generated app's colours, with chips: how many screens, how long the conversion took, and **which stage fell back**, if any. A badge marks a new preview after converting a drawing. |
| **Code** | file chips and an always-dark editor panel with line numbers and syntax colours (a small in-repo Dart tokenizer, because the `flutter_highlight` package is unmaintained and predates Dart 3); **Export** shares the zip through the Android share sheet |
| **Menu** | built-in **samples**, **Collect data**, **Photo study**, Settings |
| **Settings** | auto-convert (1.5 s after the last edit), stylus-only, learned recognizer on/off, show photo under ink, **debug overlay**, **layout engine** (Rules / On-device / LAN, with a Test button), handwriting pack (state + Download), cheat sheet, **recognizer self-test**, **diagnostics** |

**Samples** (four, including Login → list, a Shop with grid + nav + FAB, and a Profile) exist so a demo never depends on handwriting. Their words are programmatic squiggles, so they carry their text (`SketchBuilder.labels`) and convert with the **rule-based recognizer**: the learned ink model, trained on human-like handwriting, misreads machine-drawn shapes (the Shop sample's cards once came out as images).

### The look

Material 3 from one seed colour, the **ink blue `#3B5BDB`**, with the *fidelity* colour-scheme variant (the default variant muted it to grey-blue), light and dark themes; component themes in one file (`lib/ui/theme.dart`) set shapes once. The launcher icon is drawn by a script (`scripts/make_launcher_icon.py`) as an adaptive icon with a monochrome layer for themed icons. On the canvas the paper stays white in dark mode (the recognizer was trained on dark ink on light paper); the cheat sheet's drawings sit on white tiles for the same reason.

## The pipeline's machinery (`pipeline.dart`)

Every stage is an **interface with a heuristic implementation**: `StrokeRecognizer`, `HandwritingReader`, `LayoutEngine`. The `Pipeline` runs them with **per-stage timings** and a **fallback at every ML stage**:

| Stage | Primary | Fallback | Timeout |
|---|---|---|---|
| Recognize | learned ONNX recognizer (photo model first for photos, then the ink model: `FirstWorkingRecognizer`) | rule-based recognizer | **8 s** |
| Handwriting | ML Kit Digital Ink, or OCR for photos | none: labels become generic (`Button`, `Input`…) | |
| Layout | LLM (LAN or on-device) | rule-based layout builder | **30 s** |

Each stage's result is a `StageTiming(stage, engine, elapsed, fellBack, error)`; the debug overlay and the preview chips show them, and the latency tables in the results are built from them. **Rule: a stage that throws or hangs never stops the demo**; the fallback runs and the chips say so.

## One tap, start to finish

What happens between "Take a photo" and a tappable preview, and which part of the system owns each step:

| # | Step | Owner | Produces |
|---|---|---|---|
| 1 | camera or gallery returns a JPEG | `image_picker` | bytes, possibly with an EXIF rotation tag |
| 2 | decode once; rotate if the decoder ignored the tag | `photo_import.dart`, `jpeg_orientation.dart` | one decoded image |
| 3 | vectorize (in a background isolate via `compute`) | `vectorize.dart` | pseudo-strokes (`ink.v1`), pen width, per-step timings; about 100 ms on the laptop |
| 4 | OCR on the same pixels | ML Kit Text Recognition | words with boxes, in the vectorizer's coordinates |
| 5 | the strokes appear over the faded photo | `SketchController` | editable ink; the user can erase strays |
| 6 | recognize | photo model, else ink model, else rules | `elements.v1`: boxes, types, text strokes, arrows |
| 7 | label | `PhotoTextReader`, then `tidyLabel`, then the symbol rule | `text` on each element |
| 8 | layout | rules (default) or the LLM with repair and retry | the UI spec |
| 9 | render | the spec renderer | live preview, with chips for time and any fallback |
| 10 | export (optional) | exporter, `archive`, `share_plus` | a zip through the share sheet |

For a *drawn* sketch, steps 1 to 5 become "draw", step 6 uses the ink model, and Digital Ink reads the handwriting instead of OCR. On the laptop's x86_64 emulator the author's login photo took about 1.5 s from photo to preview.

## Crash breadcrumbs: how a native crash was found on a phone without a debugger

The first real photo on the author's phone closed the app during `onnx run`. A native crash (ONNX Runtime, ML Kit, out of memory) gives Dart **no error**: the process is simply gone. So `lib/diagnostics/run_log.dart` writes breadcrumbs:

1. Every risky step (photo decode, vectorize, OCR, each pipeline stage, ONNX session creation and run, decoding) **writes `start <step>` to a log file and flushes it to disk *before* running**, and `end <step>` after (or `fail <step>: <error>`).
2. On the **next launch**, a step that started but never ended means the app died inside it, and a banner says so.
3. If that step was an ONNX step, the app **switches to the rule-based recognizer automatically** and says so, so the demo survives.
4. **Settings → Diagnostics** shows and shares the log (the last 64 KB of the previous run is kept).

Its first catch: the app died inside `onnx run` with only 55 strokes (so not input size). The story from there is in chapter 17.

## Collect mode and the Photo study

Two in-app data-collection tools exist so *real* numbers can replace synthetic ones:

| | **Collect mode** | **Photo study** |
|---|---|---|
| **Tests** | the stroke recognizer and layout on real *drawn* sketches | **photo mode** on real *paper* sketches |
| **Protocol** | shows a target app (a test-split screen); the participant draws **one part of one element per step** (outline, then label) and taps Next | shows a target app; the participant draws it on paper, photographs it, and the app converts it **exactly as the home screen does** (photo model, OCR, rule-based layout so runs are comparable) |
| **Labels** | every stroke's element and role are known exactly, with **no manual annotation** | **the target spec is the label**; no boxes drawn by hand |
| **Saved** | records in the synthetic-sample format | the photo, the target spec, the device's output with timings |
| **Import** | `python -m s2a.data.collected import <zip>` (validates; splits **by participant**, frozen, ~40% held out) | `python -m s2a.data.real_photos import <zip>` then `evaluate` (scores structure and labels; re-runs the photos on the laptop for model comparisons) |
| **Status** | app done, **real data pending (needs people)** | app done, **results pending (needs people)** |

## Build and release

```text
powershell -ExecutionPolicy Bypass -File scripts/build_apk.ps1 -Mode release
```

:::gotcha Never `flutter build apk` inside the repo
A release build once put **~3 GB of Gradle caches and build output on C:** and filled the drive (2026-10-10). The rule is in `CLAUDE.md`. `scripts/build_apk.ps1` instead **mirrors the app to `D:` with `robocopy`**, sets `GRADLE_USER_HOME` to `D:`, builds there (`kotlin.incremental=false`, because the project and the Pub cache are on different drives), and copies the APK out. It also runs Flutter through `cmd /c`: Windows PowerShell 5.1 turns *any* stderr line of a native tool into a terminating error, which aborted Gradle on a harmless Kotlin-daemon warning. A second reason to stay out of the repo: it lives inside **OneDrive**, which syncs every build file and locks Gradle's cache; moving the repo to `D:` is on the to-do list.
:::

| Build fact | Value |
|---|---|
| Android | `minSdk 30` (LiteRT-LM needs Android 11), **arm64-v8a only**, Java 17 |
| APK size | **202 MB → 119 MB** when other CPU architectures' native libraries were excluded at packaging (the Flutter Gradle plugin overrides `ndk.abiFilters`, so `packaging { jniLibs { excludes … } }` is used); the latest build is about **132 MB** including both recognizers and the OCR models |
| Emulator build | `-Abi x86_64` builds a variant for the laptop's emulator (no on-device LLM there) |
| **No R8** | release builds do **not** shrink code (`isMinifyEnabled = false`): R8 renamed ONNX Runtime's Java classes, which its native code looks up by name, and broke ML Kit OCR (chapter 17). Signed with the debug key for now. |
| Models bundled | `recognizer.onnx` and `recognizer_photo.onnx`: 8,442,486 bytes each, which is the "8.05 MB" quoted elsewhere (that figure is in MiB) |

### Pinned dependencies (`pubspec.yaml`, exact versions; `pubspec.lock` committed)

| Package | Version | Use |
|---|---|---|
| `flutter_onnxruntime` | 1.9.0 | stroke recognizer (ONNX Runtime 1.28.0) |
| `google_mlkit_digital_ink_recognition` | 0.16.1 | drawn handwriting |
| `google_mlkit_text_recognition` | 0.17.1 | OCR for photos |
| `flutter_edge_ai` / `flutter_edge_ai_litertlm` | 2.1.1 / 1.11.0 | on-device LLM (LiteRT-LM) |
| `image_picker` | 1.2.4 | camera and gallery |
| `share_plus` | 13.3.1 | export through the share sheet |
| `archive` | 4.3.0 | zip creation |
| `path_provider`, `shared_preferences`, `http` | 2.1.6, 2.5.6, 1.6.0 | storage, settings, LAN mode |
| `flutter_lints` | 6.0.0 | analyzer rules (dev) |

On the Python side the pins include **torch 2.14.1**, onnx 1.23.2, **onnxruntime 1.28.0**, numpy 2.5.3, jsonschema 4.26.0, **apted 1.0.3**, flask 3.1.3, pytest/ruff/mypy. The rule is "pin every dependency version; verify current APIs before using them".

## Tests and quality gates

| Language | Gate | Count |
|---|---|---|
| Python | `pytest`, `ruff check`, `ruff format --check`, `mypy` (typed code) | **97 tests** |
| Dart | `flutter analyze` (clean), `flutter test` | **100+ tests**, including 11 golden images, spec conformance fixtures, parity tests for features, decoder and prompt, renderer tests and widget tests of the first-run flow |
| Cross-language | shared fixtures: canonical specs, naming, prompts, recognizer features/decoder | both sides must produce the same bytes |

:::viva Viva
**How do you know the app works offline?** ML Kit's pack is downloaded once; the recognizers are bundled; the layout model is pushed to the device; every stage has an offline fallback. The demo script verifies it in **airplane mode**.

**What happens if the model crashes the app?** The breadcrumb log shows the step that never ended on the next launch; the app switches to the rule-based recognizer automatically and tells the user.

**Why not `flutter build apk` in the repo?** The first release build wrote ~3 GB to a nearly full C: drive and failed; builds go through a script that mirrors to D:.
:::

:::remember Remember
- Three tabs (Sketch / Preview / Code), headline feature first; **samples** carry their own labels and use the rule-based recognizer.
- **Fallback at every ML stage**, timeouts **8 s** (recognize) and **30 s** (layout); chips show what fell back.
- **Crash breadcrumbs**: log `start` before, `end` after; an unfinished step is the crash site; ONNX crash → auto-fallback to rules.
- **Collect mode** and **Photo study** exist, with real data **pending people**.
- Build only through **`build_apk.ps1`** (mirror on D:); **arm64-only**, **no R8**, **minSdk 30**; pinned dependencies.
:::
