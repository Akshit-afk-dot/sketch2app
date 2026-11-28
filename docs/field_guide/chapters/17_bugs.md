---
num: 17
part: Part J · Results and defence
title: The bug museum
lead: The failures that taught the most, each with its symptom, the wrong guess if there was one, the real cause, the fix, and the lesson. "How did you debug it?" is an examiner's favourite question, and these are real answers.
---

## Three stories worth knowing by heart

### 1 · The phone crash that was not what it looked like (2026-10-12)

**Symptom.** The author's first real photo on a phone: the release APK closed itself during `onnx run`. No error, no stack trace: the process was simply gone. The photo had **55 strokes**, so it was not an oversized input.

**Making the crash findable.** Since a native crash gives Dart no exception, the app got **breadcrumbs** (chapter 15): a log line before and after each risky step, flushed to disk. The next launch pointed straight at `onnx run`.

**The wrong guess.** ONNX Runtime ships hand-optimised Arm kernels called **KleidiAI**. They were the obvious suspect, and a commit disabled them ("disable ONNX Runtime's KleidiAI kernels; auto-fallback after a runtime crash"). That was a *hypothesis committed as if it were a diagnosis*.

**The reproduction.** An **x86_64 emulator** build of the *release* APK (`build_apk.ps1 -Abi x86_64`) crashed the same way. The emulator's logcat named the cause plainly:

```text
JNI DETECTED ERROR ... java_class == null ... OrtSession.run
```

**The real cause.** **R8**, Android's release-build code shrinker, had *renamed* ONNX Runtime's Java classes. ONNX Runtime's native code finds those classes **by name** through JNI, so with renamed classes the lookup returned null and the process aborted. R8 had also broken **ML Kit text recognition** (a `NullPointerException` in merged internal classes), which explained the "text reading unavailable" message seen on the phone.

**Why nothing caught it earlier.** **Debug builds do not shrink code**, so every earlier on-device test, all run as debug builds, passed.

**The fix.** Release builds skip R8 (`isMinifyEnabled = false`): all three native SDKs (ONNX Runtime, ML Kit, LiteRT-LM) cross JNI, and the app's own Java code is a few classes, so shrinking saves little. The KleidiAI change was reverted; the automatic fallback stayed.

:::why The lesson
**Reproduce before you fix; test the thing you ship.** A guessed cause that "sounds right" is not a cause. And a debug build passing is not evidence about a release build. The rule is now in the notes: test the release APK, not only `flutter run`.
:::

### 2 · The batching bug that only the generation path had (2026-11-05)

Detailed in chapter 12. The one-line version: Gemma 4 E4B produced valid JSON for **34/38** unpadded prompts but only **35/262** padded ones when generated in batches with left padding; Qwen under the same batching was fine; training (which also used padded batches) was fine. **Fix:** generate one prompt at a time, save every output immediately, stop automatically when quality is obviously bad.

**The lesson:** a model can be right in one code path (training forward) and wrong in another (batched generation); evaluate the path you will *use*.

### 3 · The disk that filled (2026-10-10)

The first `flutter build apk` run inside the repo wrote about **3 GB** of Gradle caches and build output to **C:** (under 10 GB free) and the build failed. The repo also lives in **OneDrive**, which syncs every build file and locks Gradle's cache files. **Fix:** a build script that mirrors the app to D: and sets `GRADLE_USER_HOME` there; all heavy data goes under `S2A_DATA_ROOT`; a hard rule in `CLAUDE.md`. Later the same disk pressure caused a pagefile warning during emulator work, so the emulator and Gradle daemons are stopped around builds.

## The rest of the museum

| Date | Symptom | Cause | Fix and lesson |
|---|---|---|---|
| 10-10 | 6 of 11 exported projects failed `flutter analyze` | `const AppBar(...)` is illegal; `AppBar` has no const constructor | const-capability table fixed; regression test. *Verify exports with the real analyzer.* |
| 10-11 | end-to-end render success 197/200 | a secure **multi-line** input tripped a Flutter assertion; a 15-item row overflowed | fixed in renderer **and** exporter; `SketchRow` wraps. *Run the whole pipeline, not just parts.* |
| 10-10 | TRL's trainer would not run on the laptop | its fused loss needs **Triton**, shipped by PyTorch only on Linux | custom QLoRA loop with chunked, completion-only loss (peak 1.9 GB). *Know your platform's missing pieces.* |
| P6 | Qwen run stopped at step 210 (session end) | long job, no checkpoint of optimiser state | checkpoint at every validation; `--resume` with a 10-step LR re-warm. *Long jobs must be resumable.* |
| P11 | pseudo-strokes wrongly labelled noise (7% of strokes) | the label vote counted by *pen stroke* | vote **by element group**: 7% → 0.1%. |
| 10-12 | real photo: **478 strokes**, mostly ruling | notebook lines look like ink to a threshold | ruled-line removal (chapter 5). *Real data breaks synthetic assumptions.* |
| 10-12 | inputs came out multi-line | a "taller than 0.15 of the width" rule fired on **82%** of single-line fields (the element box includes the label above) | threshold 0.3; measured the distribution first. |
| 10-12 | `EMA\|L`, `SIGN (N`, `BUy`, `SALE!\|` from OCR | hand capitals confuse OCR | `tidyLabel` (chapter 6). |
| 10-12 | list mark written **under** an item was ignored | the legend (and the synthetic data) put it beside | accept it in the gap; a first looser rule *stole* marks between text lines, so it must lie wholly in the gap (3 of 1,000 layouts change; 0.8159 → 0.8158). |
| 10-12 | top-corner icons should imply an app bar | but applied to *all* icons it cost **0.037** tree similarity | limited to OCR-confirmed symbols. *A fix that helps one case can hurt the data; measure it.* |
| 10-12 | layout timings read ~10 ms instead of 0.4 ms | the stopwatch included **file reads**, slowed by a virus scanner | start the timer after the read. |
| 10-11 | a recognizer latency re-run under load read 82 ms | the laptop was busy | discarded; re-measure on an idle machine. *Numbers from a loaded machine are not numbers.* |
| P1 | card content overflowed in grids | `GridView` forces a fixed cell aspect ratio | `GridOf` sizes rows to their content. |
| any | Python and Dart prompts could disagree | `round()` is half-to-even in Python, half-away-from-zero in Dart | `half_up` helper; shared fixtures. |
| any | canonical JSON `2.0` vs `2` | Python floats vs Dart ints | `_scalar` helper; byte-identical fixtures. |
| any | `replaceAll(..., r'$1')` wrote the text `$1` | Dart does not expand group references there | `replaceAllMapped`. |
| any | Windows PowerShell 5.1 aborted a Gradle build | it turns any stderr line from a native tool into a terminating error, including a harmless Kotlin warning | run Flutter through `cmd /c`. |
| 11-04 | Kaggle: the GPU choice was greyed out and a run started on CPU only | the accelerator was not enabled for the run (Kaggle's GPU needs a verified account and must be selected before the run), and a CPU run wastes hours silently | the notebook now checks `nvidia-smi` in seconds, before the slow install and model download, and stops with a message. |
| 11-07 | a comment claimed "the tokenizer adds `<bos>`" | it does not | corrected; a 300-row prefix check added so training and generation provably match. |

:::viva Viva
**Tell me about a bug you found hard.** The release-APK crash: first mis-attributed to ONNX Runtime's Arm kernels, finally reproduced on an emulator with a release build, where the log showed R8 renaming ONNX Runtime's Java classes. Debug builds do not shrink, which is why nothing caught it. The fix was to skip R8, and the lesson was to test what you ship.

**What process changes did the Kaggle problems cause?** Check inputs before anything slow, write results the moment they exist, add a quality gate that stops a bad run, and pin library versions to the ones that worked.
:::

:::remember Remember
- **R8** renamed ONNX Runtime's JNI-looked-up classes → crash only in **release** builds; fix: no R8; **reproduce before fixing**.
- **Padding** broke only Gemma's *generation* path → one prompt at a time; evaluate the path you use.
- **C: filled** → build mirror on D:, rules in `CLAUDE.md`.
- Real photos broke synthetic assumptions (ruled paper, capitals, list marks under items): each fix was **measured**, and one was *rolled back to OCR-confirmed symbols only* after it cost 0.037.
:::
