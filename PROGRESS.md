# PROGRESS

Living log of what is done, what is next, blockers, and exact commands to reproduce.
Newest phase at the top of "Phase log".

## Status board (2026-10-11)

| Phase | State |
|---|---|
| P0 Recon | done |
| P1 Spec, renderer, exporter | done; 11/11 example exports pass `flutter analyze` and their tests |
| P2 Walking skeleton | done; APK builds; on-device run pending (needs device) |
| P3 Data pipeline | done: 42,266 synthetic samples (by-app splits), legend-coverage augmentation, data report |
| P4 Recognizer | done: typed F1 0.980 vs 0.487 rule-based (synthetic test); ONNX + Dart parity |
| P5 Collect mode | done (app + import + per-participant split); real sketches pending (needs people) |
| P6 Layout LLM | Qwen3.5-0.8B (laptop) and Gemma 4 E4B (Kaggle T4) fine-tuned and scored. Raw outputs do not beat the rules significantly (E4B +0.017 tree similarity, 95% CI [-0.007, +0.038]); with the app's rules fallback for invalid outputs both do (E4B +0.041 [+0.027, +0.056], Qwen +0.025 [+0.009, +0.041]). Rules stay the default (latency) |
| P7 Evaluation | rule-based, Qwen and Gemma rows done (end to end rendered: rules 200/200, Qwen 192/200, Gemma 190/200, before fallback); paired same-sample comparison with bootstrap intervals; real-data rows pending |
| P8 Demo polish | 4 built-in samples, debug overlay, cheat sheet; device rehearsal pending |
| P9 Docs | README, DESIGN, demo script, viva notes, report outline; kept current |
| P10 GRPO (stretch) | not started |
| **P11 Photo input** | working end to end: photo model typed F1 0.773 on synthetic photos (rules 0.179); real-photo study pending |

## Needs you (batched)

1. **Device info**: model, RAM, Android version of your tablet/phone; is an Android smart board available? (LiteRT-LM needs Android 11+, arm64.)
2. **Install and try the APK** (USB debugging on): `"%LOCALAPPDATA%/Android/sdk/platform-tools/adb.exe" install -r D:/sketch2app-data/apk/sketch2app-release.apk`.
   Open once with internet and tap Download (handwriting pack). Then in airplane mode: menu > Sample: Login -> list > Convert; draw something; **camera button > photo of a paper sketch** (plain paper, dark pen, see the cheat sheet). Tell me what breaks.
3. **Photo study** (the real-world number for photo mode): menu > Photo study. 5-10 classmates x 4-6 tasks each, drawn on paper and photographed; then Export and send me the zip (`python -m s2a.data.real_photos import <zip>`).
4. **Collect mode** (real drawn sketches, 100-200): menu > Collect data; export the zip the same way.
5. **Optional: Gemma 4 E4B exports** (q4_k_m GGUF for LAN mode, `.litertlm` for the phone) if the LLM should be in the demo: a separate notebook run from the checkpoint-500 adapter. Its scoring is done (2026-11-09).
6. **Disk**: move the repo out of OneDrive to D: (OneDrive syncs build files and locks Gradle caches).
7. **RICO terms**: you are the "Researcher" under RICO's research terms (LICENSES.md); don't publish RICO-derived data.

---

## P0 Recon findings (2026-10-10)

### Laptop (detected)

| Item | Value |
|---|---|
| OS | Windows 11 Home 25H2 (10.0.26200) |
| CPU | AMD Ryzen 7 4800H, 8 cores / 16 threads |
| RAM | 15.4 GB |
| GPU | NVIDIA RTX 3050 Ti Laptop, **4 GB VRAM**, driver 591.86 (CUDA 13.1) + AMD Radeon iGPU |
| Disk | **C: 9.9 GB free** (critical), D: 175 GB free |
| Repo location | `C:\Users\akshi\OneDrive\Desktop\Mini 7` (inside OneDrive) |

Consequences:
- The 4 GB GPU is enough to **train the stroke recognizer locally** (2-5M params), but not to fine-tune Gemma 4 E2B (Unsloth quotes 8-10 GB for E2B LoRA). LLM training goes to Colab/Kaggle notebooks.
- C: is nearly full. All heavy artefacts (venv, uv cache, RICO, synthetic data, checkpoints, HF cache) go to `D:\sketch2app-data` via `S2A_DATA_ROOT`. Nothing large is written inside the repo.
- OneDrive syncs every file in the repo, including Gradle and Flutter build output. That risks file-lock errors during Android builds. Recommendation in "Needs you".

### Toolchain (detected)

| Tool | Version / state |
|---|---|
| Python | 3.12.10 (system), uv 0.11.2 |
| Project venv | `D:\sketch2app-data\venv` (Python 3.12, created by uv) |
| git / gh | 2.52.0 / 2.96.0 (logged in as Akshit-afk-dot) |
| Flutter | 3.44.0 stable, Dart 3.12.0, DevTools 2.57.0 |
| Android SDK | `%LOCALAPPDATA%\Android\sdk`: platforms 34, 35, 36, 36.1; build-tools 35.0.0-37.0.0; NDK 28.2.13676358; CMake 3.22.1 |
| Android issues | `cmdline-tools` missing; licence status unknown (only `android-sdk-license` present); `adb` 37.0.0 exists but is not on PATH |
| JDK | Android Studio JBR, OpenJDK 21.0.10 |
| Visual Studio | 2026 Community 18.4, install incomplete (only matters for Flutter Windows-desktop builds, which we do not need) |
| WSL | not installed (matters only for litert-torch, which is Linux-only; we run it in Colab) |
| Devices | `adb devices`: none connected |

### Models (verified on the Hugging Face API, 2026-10-10)

| Model | HF id | Licence | Gated | Notes |
|---|---|---|---|---|
| Gemma 4 E2B instruct | `google/gemma-4-E2B-it` @ `3e22461f` | Apache-2.0 | no | 5.12B stored params (2B "effective": per-layer embeddings plus vision/audio encoders); base `google/gemma-4-E2B` |
| Gemma 4 E2B LiteRT-LM (stock) | `litert-community/gemma-4-E2B-it-litert-lm` @ `b3ca0d2f` | Apache-2.0 | no | `gemma-4-E2B-it.litertlm` ~2.58 GB, mixed 2/4/8-bit; CPU and GPU builds |
| Qwen3.5 0.8B instruct | `Qwen/Qwen3.5-0.8B` @ `2fc06364` | Apache-2.0 | no | 0.87B params; base `Qwen/Qwen3.5-0.8B-Base` |
| Unsloth mirror | `unsloth/gemma-4-E2B-it` | Apache-2.0 | no | used by Unsloth notebooks |

### On-device LLM path (verified)

- **Conversion**: Google's "Convert and run a fine-tuned model" tutorial uses
  `litert-torch export_hf --model=<merged HF dir> --output_dir=<out> --externalize_embedder`.
  The litert-torch repo has `export_hf/model_ext/gemma4` and `model_ext/qwen3_5`, so both target models have exporters.
  litert-torch requires **Linux** (README), so conversion runs in the Colab/Kaggle notebook.
  Versions: `litert-torch` 0.9.4 (stable), `litert-torch-nightly` 0.10.0.dev20261009 (what the tutorial installs).
- **Desktop check**: `litert-lm` 0.18.0 CLI: `litert-lm run model.litertlm --prompt=...`.
- **Known risk**: litert-torch issue #1013 reports a fine-tuned Gemma 4 E2B export that loads but loses fidelity versus the HF model. We will measure HF-vs-litertlm parity on our own validation set before trusting it.
- **Flutter**: Google's LiteRT-LM docs list Flutter as "community, via flutter_gemma". flutter_gemma is now renamed **`flutter_edge_ai` 2.1.1** + **`flutter_edge_ai_litertlm` 1.11.0** (MIT, released 2026-10-08/09). It supports `ModelType.gemma4` and `ModelType.qwen35` `.litertlm` files. Constraints: Android **minSdk 30**, **arm64-v8a only**, `maxTokens` is the whole context window (>= 1024).
- **Constrained decoding**: LiteRT-LM advertises constrained decoding for tool calls; no JSON-schema grammar API found. Plan: schema validation -> repair -> retry at lower temperature -> heuristic fallback.

### LLM fine-tuning (verified)

- Unsloth 2026.10.3 officially supports Gemma 4 E2B LoRA (docs: unsloth.ai/docs/models/gemma-4/train; 8-10 GB VRAM). It wraps TRL's `SFTTrainer`.
- TRL 1.15.0, PEFT 0.21.2, transformers 5.19.0, bitsandbytes 0.50.2.
- **Decision**: Unsloth + TRL `SFTTrainer` in the notebook (best-documented Gemma 4 path; fits a free T4 with QLoRA); the notebook keeps a plain TRL + PEFT branch as fallback if Unsloth breaks.

### Stroke recognizer runtime (decision)

| Option | Converter | Flutter plugin | Verdict |
|---|---|---|---|
| LiteRT | litert-torch 0.9.4 (Linux only) | `flutter_litert` 3.9.3 (community) | rejected |
| ONNX Runtime Mobile | `torch.onnx.export` (runs on Windows) | `flutter_onnxruntime` 1.9.0 (2026-10-06; ORT 1.28.0 on Android) | **chosen** |

Why ONNX Runtime: export and parity tests run natively on this Windows laptop; dynamic stroke-count axis without padding tricks; the Python wheel `onnxruntime==1.28.0` is the same runtime version the plugin ships on Android, so the parity test compares like with like; and it avoids loading a second copy of the LiteRT native libraries next to LiteRT-LM.

### Handwriting

- `google_mlkit_digital_ink_recognition` 0.16.1 (2026-08-17), needs Dart ^3.12.0 / Flutter >= 3.44.0 (matches). Android and iOS only. Language pack (`en-US`) downloaded once through `DigitalInkRecognizerModelManager`, then offline.

### Data

- RICO official bucket is live: `https://storage.googleapis.com/crowdstf-rico-uiuc-4540/rico_dataset_v0.1/semantic_annotations.zip` (157.8 MB; JSON hierarchies plus masks). Screenshots (`unique_uis.tar.gz`, 6.5 GB) are **not needed**. App mapping for the by-app split will come from RICO's metadata CSVs (verified in P3).
- Licence: recorded in LICENSES.md after verification in P3.

### Pinned dependency plan

Python (local, `ml/pyproject.toml`; torch from the cu130 index):

| Package | Pin | Use |
|---|---|---|
| torch | 2.14.1 (+cu130) | recognizer training |
| onnx / onnxscript | 1.23.2 / 0.7.2 | export |
| onnxruntime | 1.28.0 | parity with Android ORT 1.28.0 |
| numpy | 2.5.3 | |
| jsonschema | 4.26.0 | spec validation |
| pyyaml | 6.0.3 | configs |
| pillow / matplotlib | 12.3.0 / 3.11.2 | sample grids, charts |
| apted | 1.0.3 | tree edit distance |
| flask | 3.1.3 | LAN server |
| tokenizers | pinned in P1 | token counting |
| pytest / ruff / mypy | 9.1.1 / 0.16.10 / 2.4.0 | tests and linting |

Notebook only (Colab/Kaggle, pinned in the notebook's first cell): unsloth 2026.10.3, trl 1.15.0, peft 0.21.2, transformers 5.19.0, bitsandbytes 0.50.2, datasets 5.1.0, litert-torch-nightly 0.10.0.dev20261009, litert-lm 0.18.0.

Flutter (`app/pubspec.yaml`):

| Package | Pin | Use |
|---|---|---|
| google_mlkit_digital_ink_recognition | 0.16.1 | handwriting |
| google_mlkit_text_recognition | 0.17.1 | OCR for photo labels (bundled `com.google.mlkit:text-recognition:16.0.1`, offline) |
| image_picker | 1.2.4 | camera / gallery for photo mode |
| flutter_onnxruntime | 1.9.0 | stroke recognizer |
| flutter_edge_ai / flutter_edge_ai_litertlm | 2.1.1 / 1.11.0 | on-device LLM |
| share_plus | 13.3.1 | export via share sheet |
| archive | 4.3.0 | zip export |
| path_provider | 2.1.6 | app storage |
| shared_preferences | 2.5.6 | settings |
| http | 1.6.0 | LAN mode |
| rfw | 1.1.4 | evaluated, not used (see DESIGN.md) |

Syntax highlighting: `flutter_highlight` is unmaintained (2021, Dart < 3), so the Code tab will use a small in-repo Dart tokenizer.

---

## Phase log

### UI refresh (2026-10-13)

Brand theme (light and dark), bottom navigation, Convert button, welcome card leading with the photo
feature, phone-mockup preview, editor-style code view, grouped Settings, launcher icon. Samples now show
real labels and convert with the rule-based recognizer. Checked screen by screen on the emulator (release
APK, light and dark); widget tests cover the first-run flow. Details: DESIGN.md section 11b.

### P11 Photo input (2026-10-11/12) — working end to end; real-photo study pending (needs people)

Asked for by the user: take a photo of a paper sketch, upload it in the app, convert locally.
- Design (DESIGN.md section 11): photo -> pseudo-strokes with a pure-Dart vectorizer -> the same
  recognizer/layout pipeline; labels by on-device OCR (ML Kit text recognition, bundled model, offline).
- App: camera/gallery button, strokes shown over the faded photo (editable), conversion right after import,
  EXIF-orientation guard, Photo study page (target app drawn on paper, photographed, scored against its spec).
- Data: 23,893 / 999 / 995 synthetic photos rendered from the v1 specs and vectorized by the app's own code
  (compiled `tool/batch.dart`, ~105 ms per photo); pseudo-strokes labelled by majority element group.
- Results on 995 synthetic test photos (docs/results.md section 5):
  recognizer typed F1 rules **0.179**, ink model zero-shot **0.311**, photo model **0.773** (P 0.84, R 0.72);
  specs (rule-based layout) tree similarity **0.686** (0.782 from perfect elements), screens correct 0.940,
  link F1 0.180; end to end 200/200 valid and rendered, 20/20 exports pass `flutter analyze`.
- What moved the numbers (all measured on val): label vote by element group, not pen stroke (pseudo-strokes wrongly labelled
  noise: 7% -> 0.1%); stray marks as a learnable noise class; arrow ends from the farthest
  pair of points (2.5% -> 31% of arrows correct with perfect grouping); spurs pruned only up to one pen
  width (arrows 30% -> 38%, detection ceiling 0.891 -> 0.905); 20 epochs at lr 6e-4 (0.698 -> 0.747);
  24k instead of 12k training photos (val 0.747 -> 0.772, test 0.751 -> 0.773).
  Tried and dropped: outline tracing for fused thick blobs (+0.0004).
- Known weak points: arrows (link F1 0.15: shafts cut at crossings, heads fused), small handwriting written
  with a thick pen fuses into blobs, ruled paper removed by rules only (no ruled photos in training). The perfect-grouping ceiling is 0.905, so the
  model (0.75) is the main gap; more photos or epochs are the next cheap step.
- First real photo on the user's phone (2026-10-12): the release APK closed during `onnx run`. Reproduced
  on the laptop's emulator with an x86_64 release APK (`build_apk.ps1 -Abi x86_64`): R8 had renamed ONNX
  Runtime's Java classes (JNI abort) and broke ML Kit OCR ("text reading unavailable"). Release builds now
  skip R8. Same emulator run also fixed: inputs wrongly multi-line (rule fired on 82% of synthetic inputs),
  capital-letter OCR misreads ("EMA|L" -> "Email"), Settings layout selector squeezing its title, and the
  app now opens Preview after a photo import. Emulator result for the user's login photo: image, Email,
  Password (secure), Sign in; learned photo model, ~1.5 s from photo to preview.
- Second real photo (BUY NOW card x3, SALE! button, back arrow; 2026-10-12): was "Text", one card, "Isale!".
  Fixed: list marks under an item, drawn top-corner symbols imply an app bar with a back button, box sides
  and same-shape lower-case letters in OCR labels. Emulator result: app bar with back, 3 cards (image +
  "Buy no": OCR reads NOW as "No" where the W touches the box), "Sale!". The three dots (more) are still
  lost: the photo model classes tiny dots as stray marks. Layout timings now exclude file reads (a virus
  scanner made them ~10 ms instead of 0.4 ms).
- Next: Photo study with classmates (Needs you 3); on-device latency; re-run the ink-mode layout and
  end-to-end rows on an idle laptop (arrow rule changed; multi-line rule changed; latency figures).

### P7 Evaluation — rule-based end-to-end done

- `python -m s2a.e2e --n 200 --analyze 20`: spec valid 200/200, **render 200/200** (was 197/200: a secure
  multi-line input asserted in Flutter, a 15-item row overflowed; both fixed in renderer and exporter),
  **20/20 exports pass `flutter analyze`**; laptop medians: recognizer 48.7 ms, rule-based layout 0.46 ms.
- Re-measure on an idle laptop before the final results: recognizer latency (the 2026-10-11 re-run under
  load read 82 ms and was discarded).

### P6 Layout model — Qwen3.5-0.8B (2026-10-12) and Gemma 4 E4B (2026-11-09) fine-tuned and scored

- 2026-10-27: the larger model is **Gemma 4 E4B** (was E2B). Notebook rewritten for a free T4: QLoRA,
  batch 2 x 8 with automatic halving on out-of-memory, checkpoints every 100 steps with resume (Colab via
  Drive, Kaggle via the previous output as an input), results zipped before the optional few-shot baseline
  and exports, exports built in /tmp. `s2a.layout.import_run` scores its predictions on the same samples
  (checked: it reproduces the Qwen rows exactly). Setup and scoring dry-run on the laptop; the GPU part has
  not run yet.
- 2026-11-05/07: first Kaggle run. Training finished (500/500 steps, loss 1.12 -> 0.089; Qwen ended at 0.096),
  but test generation was broken and the session ended during the second test set. Batched generation with left
  padding broke this model on Kaggle: prompts needing no padding 34/38 valid JSON, padded 35/262 (Qwen, batched the
  same way, 256/262). Training was not affected: nearly every batch of 2 had a padded sample and the loss still
  fell to 0.089. Stock transformers Gemma 4 (tiny random model) shows no such break, so the cause is elsewhere in
  the Unsloth/fp16 generation path; not pinned down further, one-prompt-at-a-time generation avoids it. Preview from
  those 38 unpadded outputs (the longest prompts, gold input): E4B 0.673 tree similarity, Qwen 0.679, rules 0.770.
  `notebooks/layout_eval_e4b.ipynb` scores checkpoint-500 without retraining: preflight of GPU, internet and inputs
  (adapter by SHA-256) in seconds, adapter load verified tensor by tensor, every spec flushed to disk, both test sets
  advance together, quality gate after 20 outputs, 8.5 h budget. Its real code ran on the laptop against a tiny
  stand-in model with the real tokenizer and data, through every ending (14 checks), and its zip through
  `import_run`. Real Gemma on the GPU has not run in it yet. Note: neither training nor generation has `<bos>` (this
  tokenizer adds none and the text strips it); they match, 300/300 real rows checked. A retrain should decide this
  deliberately.
- 2026-11-09: E4B scored with `layout_eval_e4b.ipynb` on a Kaggle T4: stopped at its 8.5 h budget after 255 gold /
  254 recognizer-input samples of 300 (59.8 s per spec mean, 47.7 s median; float32 on the T4). The laptop re-score
  (`import_run`) matched the notebook's own numbers. Gold input: JSON valid 0.973, schema valid 0.965, tree
  similarity 0.835, type F1 0.872, link F1 0.855; recognizer input: 0.976 / 0.957 / 0.813 / 0.856 / 0.580. End to
  end 190/200 rendered (before fallback), 20/20 exports pass analyze. Because the rows cover different samples,
  `s2a.layout.compare` puts rules, Qwen and E4B on the same 255/254 samples with paired bootstrap intervals
  (10,000 resamples, seed 1234). Raw outputs: E4B minus rules +0.017 [-0.007, +0.038] (gold) and +0.005 [-0.020,
  +0.029] (recognizer), so not distinguishable from zero, though E4B wins 110 samples and loses 57 (gold); its
  invalid outputs (9 and 11, scored 0) cost about 0.03. With the app's policy measured conservatively (the model's
  spec where it validates, else the rules', no repair or retry): E4B 0.860 vs rules 0.819, +0.041 [+0.027, +0.056]
  (gold) and +0.038 [+0.024, +0.052] (recognizer); Qwen +0.025 [+0.009, +0.041] and +0.020 [+0.006, +0.035].
  E4B minus Qwen (raw): +0.029 [-0.001, +0.059] and +0.014 [-0.015, +0.042]. Rules still lead on type F1, link F1
  and labels and are about 80,000x faster, and synthetic data is their home ground; the default stays rules until
  real sketches and on-device latency are measured. The 38-sample preview (E4B 0.673 vs rules 0.770) was a poor
  guide: those were the longest prompts.

- Result (docs/results.md section 2, same 300 test samples for both): the fine-tuned Qwen does **not** beat
  the rule-based builder on synthetic data. Gold input: tree similarity 0.795 vs 0.814; recognizer input
  0.782 vs 0.802, link F1 0.551 vs 0.674; 95-96% schema-valid outputs vs 100%; end to end 189/200 rendered
  vs 200/200. Laptop generation ~13.4 s per spec (RTX 3050 Ti, PyTorch fallback kernels, batch 8).
- Why, most likely: the synthetic sketches are laid out by our own program, which the rule-based builder
  essentially inverts, so synthetic tests favour the rules. Real sketches (Collect mode, Photo study) are
  the fair comparison; Gemma 4 E4B (notebook) is the larger candidate. The app keeps rules as default.
- Training: 500 steps (4,000 examples x 2 epochs), validation tree similarity rose 0.34 -> 0.68 (step 200)
  -> 0.76 (step 500, best). Resumed twice from checkpoints without loss of progress.


- SFT data from noisy element lists (recognizer error rates measured on val), notebook for Colab/Kaggle
  (Unsloth + TRL), LAN server (llama.cpp with JSON-schema constrained decoding), on-device LiteRT-LM path.
- Local QLoRA of Qwen3.5-0.8B on the 4 GB RTX 3050 Ti (`s2a.layout.train_local`): TRL's trainer needs
  Triton (Linux only), so a plain PEFT loop computes logits only for completion positions in checkpointed
  chunks (peak 1.9 GB). Validation tree similarity 0.34 / 0.54 / 0.58 / 0.68 at steps 50-200. The run was
  interrupted at step 210 by a session end; it now checkpoints at every validation and resumes with
  `--resume` (from step 200, fresh optimizer moments, 10-step LR re-warmup).
- Baselines (synthetic test, rule-based builder): gold input tree sim 0.816, type F1 0.873, link F1 0.934;
  recognizer input 0.801 / 0.865 / 0.687.

### P5 Collect mode — done (needs participants)

- Step-by-step drawing of test-split targets gives exact stroke labels; zip export; Python import with a
  frozen per-participant split (40% held out). Every evaluation script takes `--data real`.

### P4 Recognizer — done

- 1.98M-param stroke transformer, 12 epochs in 44 min on the RTX 3050 Ti; best val typed F1 0.984.
- Synthetic test (1,000 sketches): typed F1 **0.980** (rule-based 0.487), any-type F1 0.983 (0.663),
  stroke accuracy 0.9996 (0.850). ONNX 8.05 MB, PyTorch vs ORT 1.28 max |diff| 9.9e-5, 14.2 ms laptop CPU;
  Dart features/decoder match Python on the fixtures.

### P2 Walking skeleton (heuristic path) — code done, device test pending

- Canvas (pen/finger, stylus-only mode, two-finger pan/zoom, eraser, undo/redo, multiple template frames), heuristic recognizer, ML Kit handwriting reader, heuristic layout builder, pipeline with per-stage timings and fallbacks, split view (>= 840 px) / tabs, live preview, code tab, zip export via share sheet, settings, cheat sheet, built-in sample sketches.
- 85+ Dart tests pass (`flutter test`), analyzer clean. Release APK builds: `D:/sketch2app-data/apk/sketch2app-release.apk` (37.7 MB, arm64).
- Lesson: building inside the repo filled C: (Gradle caches, ~3 GB) and failed. Builds now go through `scripts/build_apk.ps1` (mirror on D:, GRADLE_USER_HOME on D:, `kotlin.incremental=false` because project and Pub cache are on different drives).

### P3 Data pipeline — done

- RICO -> specs: 42,313 of 66,261 screens kept (drops: overlay 10,552; too few elements 7,702; non-Latin 1,980; too many 1,979; empty 1,616; landscape 119); 0 schema-invalid. XY-cut layout recovery + sanitize pass.
- Synthetic sketcher (legend-faithful, smooth pen noise, Hershey text, multi-screen arrows), by-app splits (val 830 apps / test 753 apps), shards + eval exports. 77 Python tests pass.
- Reproduce: `python -m s2a.data.download all && python -m s2a.data.rico_convert && python -m s2a.data.build_dataset --workers 6 && python -m s2a.data.report`
- Full build done (2026-10-10): train 33,560 samples / 6,279 apps, val 4,440 / 830 apps, test 4,265 / 753 apps (48 of 42,313 failed layout). Multi-screen: train 5,311 two-screen + 4,763 three-screen. Strokes per sample median 94, p90 ~271, max 1,086. Size on D: train 1.1 GB, val 142 MB, test 137 MB, eval exports 231 MB (1,000 val + 1,000 test).
- Legend-coverage augmentation (divider, bottom nav, FAB, radio, switch, grids) and `docs/data_report.md` regenerated (2026-10-11).

### P1 Spec, legend, renderer, exporter — done

What exists:
- `spec/schema/ui_spec.v1.schema.json` (refined format; changelog in DESIGN.md section 2).
- 11 hand-written example apps in `spec/examples/` (login, signup, list, grid, profile, settings, chat, detail, form, 2-screen login->list, 3-screen shop).
- Shared conformance fixtures `spec/fixtures/{valid,invalid,canonical}`: 3 valid edge cases, 18 invalid cases (one or more per error code), expected canonical strings.
- Python: `s2a.spec` (validator = JSON Schema + semantic rules, canonical serializer, token counter). 63 pytest tests.
- Dart: `app/lib/spec` (typed sealed model, validating parser, canonical serializer), `app/lib/render` (live preview), `app/lib/export` (pure-Dart exporter with const-aware code IR, Android template). 40 Dart tests incl. 11 goldens.

Results (all from scripts, raw JSON in docs/results/):
- Python and Dart canonical serializers are byte-identical on all 14 valid fixtures (incl. unicode, quotes, backslashes).
- Spec size, 11 examples / 14 screens (`spec_tokens.json`): median **121.5** tokens/screen (Gemma 4 tokenizer), 121.0 (Qwen3.5); max 181. Pretty-printed JSON costs 2.5x more.
- Exported projects (`export_check.json`): **11/11 pass `flutter analyze`** (flutter_lints 6 + prefer_const_constructors, prefer_const_literals_to_create_immutables, prefer_single_quotes) and **11/11 pass their generated `flutter test`**, Flutter 3.44.0. The first run found 6/11 failing (`const AppBar`: AppBar has no const constructor); fixed and covered by a regression test.

Reproduce:
```bash
cd ml && $PY -m pytest -q && $PY -m ruff check s2a tests && $PY -m mypy s2a
cd ml && S2A_DATA_ROOT=D:/sketch2app-data $PY -m s2a.spec.tokens
cd ml && $PY -m s2a.spec.fixtures          # regenerate canonical fixtures after a spec change
cd app && flutter analyze && flutter test   # add --update-goldens after an intended visual change
cd app && dart run tool/gen.dart            # regenerate icons.g.dart / sketch_widgets_source.g.dart
cd app && dart run tool/export_examples.dart --out D:/sketch2app-data/exports --test
```

### P0 Recon — done

Reproduce:
```bash
nvidia-smi
flutter doctor -v
"$LOCALAPPDATA/Android/sdk/platform-tools/adb.exe" devices -l
curl -s https://huggingface.co/api/models/google/gemma-4-E2B-it
```
Venv:
```bash
export UV_CACHE_DIR=/d/sketch2app-data/uv-cache
uv venv /d/sketch2app-data/venv --python 3.12
uv pip install --python /d/sketch2app-data/venv/Scripts/python.exe torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130
uv pip install --python /d/sketch2app-data/venv/Scripts/python.exe -e "ml[dev]"
```

