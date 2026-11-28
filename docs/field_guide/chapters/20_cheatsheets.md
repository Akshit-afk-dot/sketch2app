---
num: 20
part: Part J · Results and defence
title: Cheat sheets
lead: The numbers, constants, commands, files and dates in dense tables, for the last half hour before a viva or a demo.
---

## The numbers to know cold

| Topic | Number |
|---|---|
| RICO screens → kept specs | **66,261 → 42,313** |
| Synthetic sketches (train / val / test) | **33,561 / 4,440 / 4,265** (total 42,266); apps 6,279 / 830 / 753 |
| Synthetic photos (train / val / test) | **23,893 / 999 / 995** |
| LLM training examples built / used | 33,269 / **4,000** × 2 epochs = 500 steps |
| Elements per RICO screen (median, p10, p90) | 9, 3, 19 |
| Spec tokens: examples / RICO screens / direct Dart / pretty JSON | **122** per screen / 144 median / **3.9×** / **2.5×** |
| Node types / icon names / element types | **17 / 39 / 18** |
| Recognizer parameters / ONNX size | **1.98 M / 8.05 MiB** (8,442,486 bytes) |
| Recognizer typed F1, pen ink: rules → learned | **0.487 → 0.980** |
| Recognizer typed F1, photos: rules / ink zero-shot / photo model | **0.179 / 0.311 / 0.773** |
| Weakest recognizer class | `card` **87.4%** |
| Training time, recognizer | **12 epochs, 44 min**, RTX 3050 Ti; best val typed F1 0.984 |
| ONNX parity (max abs difference) | **9.9 × 10⁻⁵** ink, 5.7 × 10⁻⁵ photo; ONNX Runtime **1.28.0** |
| Layout tree similarity, gold input: rules / Qwen | **0.814 / 0.795** (300 samples); rules on 1,000: 0.816 |
| Layout tree similarity, recognizer input: rules / Qwen | **0.802 / 0.782**; rules on 1,000: 0.801 |
| Qwen schema-valid | **0.947** (gold) / **0.950** (recognizer) |
| Gemma 4 E4B, same samples (gold 255 / recognizer 254) | tree similarity **0.835 / 0.813** vs rules **0.819 / 0.808**; schema-valid 0.965 / 0.957 |
| Paired Δ vs rules, Gemma (gold): raw / with rules fallback | +0.017 [−0.007, +0.038] / **+0.041 [+0.027, +0.056]** (fallback score 0.860) |
| Paired Δ vs rules, Qwen (gold, same 255): raw / with fallback | −0.012 [−0.040, +0.014] / +0.025 [+0.009, +0.041] |
| Photo specs link F1 (photo model output) | **0.180** (perfect elements: 0.920) |
| Exported projects pass `flutter analyze` | **11/11** (and tests 11/11); end to end **200/200** rendered |
| LoRA | rank **16**, α **32**, scale 2; **34,881,536** trainable parameters (0.44% of 7.996 B); adapter 139.6 MB |
| Gemma 4 E4B | **≈4 B effective / 8.0 B stored**; 42 layers; hidden 2,560; `.litertlm` 3.0–3.7 GB; GGUF q4_k_m ≈ 5 GB |
| E4B first run | 500/500 steps, loss **1.12 → 0.0889**; padded generation **35/262** valid vs unpadded **34/38** |
| E4B scoring run (2026-11-09) | stopped at the **8.5 h** cap: **255 / 254** of 300 samples; **59.8 s** per spec mean (47.7 s median), float32 on a T4; end to end 190/200 rendered before fallback |
| Tests | **97** Python, **100+** Dart |
| APK | arm64 only, minSdk 30, ≈ **132 MB** (119 MB earlier; 202 MB with all ABIs) |

## Constants and thresholds

| Area | Constant |
|---|---|
| Matching | **IoU ≥ 0.5**; boxes padded 2 px; greedy highest-IoU first |
| Grouping | average linkage, merge while average affinity **> 0.5** |
| Features | resample **32** points; **16** geometry features; sample unit = half the median frame height (or ink height) |
| Model | d 192, **6** heads, **4** layers, FFN 768, dropout 0.1, affinity dim 64 |
| Loss | 1·CE(class) + 1·CE(type) + **2**·BCE(affinity, pos_weight **5**) |
| Optimiser | AdamW, lr **6e-4**, weight decay 0.05, warmup **500** steps, cosine, batch 32, bf16, clip 1.0, seed 1234 |
| Photo vectorizer | long side **1280**; paper grid **8 px**; adaptive window ≈ 1/24, **15%** and **16** grey levels; spurs < **1** pen width; join < **45°**; order bands **3%**; ruled search ±**10°** in 0.5° |
| Rule recognizer | closed if closure < 0.25; rect if areaRatio > **0.88**; ellipse > **0.6**; frame needs ≥ **3** enclosed strokes, aspect 1.2–3 |
| Rule layout | row overlap > **½** of smaller height; multi-line if h > **0.3** u; mark beside ±**3%**, under ≤ **12%** u; arrow pad **4%** u (nearest within **15%** u); implied app bar: top **10%**, outer **25%**, symbol < **12%** u |
| Spec limits | screens ≤ 8; children ≤ 40; list n ≤ 50; grid n ≤ 60, 2–4 cols; depth ≤ 10; strings 1–80 |
| Pipeline | recognize timeout **8 s**; layout timeout **30 s**; auto-convert **1.5 s** |
| LLM inference | temperatures **0.3 → 0.0**; reply ≤ 1,536 tokens; context 4,096; LAN port **8765** |
| LLM training | lr **2e-4**, effective batch **16**, eval every **100** steps (32 specs), patience **3**, max length **2,048** |
| Data noise | jitter 0.3–1.2 px; rotation ±3°; scale 0.92–1.08; shuffled order 20%; drawn frame 25%; multi-screen 30% |
| Augmentation | divider **35%**, bottom nav **12%**, FAB 10%, radio 10%, switch 10%, grid 30% |

## Key commands

```bash
# environment (this laptop)
PY=/d/sketch2app-data/venv/Scripts/python.exe
export S2A_DATA_ROOT=D:/sketch2app-data UV_CACHE_DIR=D:/sketch2app-data/uv-cache

# checks
$PY -m pytest ml/tests -q ; $PY -m ruff check ml ; $PY -m mypy ml/s2a
cd app && flutter analyze && flutter test
cd app && dart run tool/export_examples.dart       # export every example, run analyze on each

# data → models → results
$PY -m s2a.data.download all && $PY -m s2a.data.rico_convert
$PY -m s2a.data.build_dataset --workers 6 && $PY -m s2a.data.report
$PY -m s2a.recognizer.cache && $PY -m s2a.recognizer.train --name v1
$PY -m s2a.recognizer.export --ckpt $S2A_DATA_ROOT/runs/recognizer/v1/best.pt
$PY -m s2a.layout.sft_data                          # LLM data + the Kaggle bundle
$PY -m s2a.layout.train_local --name qwen35-0.8b-lora-v1 --examples 4000 --epochs 2
$PY -m s2a.layout.import_run <results.zip> --name gemma4_e4b   # score a Kaggle run + regenerate results.md
$PY -m s2a.layout.compare --input gold --pred finetuned_gemma4_e4b=<jsonl> --pred finetuned_qwen=<jsonl>   # paired, same samples
$PY -m s2a.results                                  # docs/results.md from the JSON files

# photo mode
$PY -m s2a.data.build_photo                         # synthetic photos -> the app's vectorizer -> labelled pseudo-strokes
export S2A_DATASET=v1-photo                         # the commands below now read the photo dataset
$PY -m s2a.recognizer.cache
$PY -m s2a.recognizer.train --name photo-v1 --config ml/configs/recognizer_photo.yaml --init $S2A_DATA_ROOT/runs/recognizer/v1/best.pt
$PY -m s2a.recognizer.export --ckpt $S2A_DATA_ROOT/runs/recognizer/photo-v1/best.pt --name recognizer_photo
unset S2A_DATASET
$PY -m s2a.data.real_photos import <sketch2app_photo_study.zip> && $PY -m s2a.data.real_photos evaluate

# app
powershell -ExecutionPolicy Bypass -File scripts/build_apk.ps1 -Mode release
"$LOCALAPPDATA/Android/sdk/platform-tools/adb.exe" install -r D:/sketch2app-data/apk/sketch2app-release.apk
$PY -m s2a.layout.server --backend llamacpp --model <file.gguf>   # LAN LLM on the laptop
```

## Where things live

| Topic | File |
|---|---|
| UI spec schema, examples, fixtures | `spec/schema/*.json`, `spec/examples/`, `spec/fixtures/` |
| Spec vocabulary, validator, canonical form (Python) | `ml/s2a/spec/{vocab,validate,canonical,naming}.py` |
| Spec model, parser, canonical form (Dart) | `app/lib/spec/{model,parse,vocab}.dart` |
| Recognizer features / model / decode / train | `ml/s2a/recognizer/{features,model,decode,train}.py` |
| Dart port of features and decoder; ONNX wrapper | `app/lib/recognize/{features,decode,onnx_recognizer}.dart` |
| Rule-based recognizer | `app/lib/recognize/{heuristic_recognizer,geometry}.dart` |
| Photo vectorizer, OCR matching, orientation | `app/lib/photo/{vectorize,photo_text,photo_import,jpeg_orientation}.dart` |
| Handwriting, `tidyLabel` | `app/lib/handwriting/handwriting.dart` |
| Rule-based layout | `app/lib/layout/heuristic_layout.dart` |
| Prompt format (both languages) | `ml/s2a/layout/prompt.py`, `app/lib/layout/prompt.dart` |
| LLM policy, repair, on-device | `app/lib/layout/{llm_layout,repair,on_device_llm}.dart` |
| LAN server | `ml/s2a/layout/server.py` |
| LLM data, noise, local training, notebooks | `ml/s2a/layout/{sft_data,noise,train_local}.py`, `notebooks/` |
| RICO conversion, sketcher, pen, augmentation, photos | `ml/s2a/data/{rico_convert,sketch_layout,synth,strokes,augment,photo}.py` |
| Metrics | `ml/s2a/recognizer/metrics.py`, `ml/s2a/layout/metrics.py` |
| Paired comparison with bootstrap intervals | `ml/s2a/layout/compare.py` |
| Renderer / shared widgets / exporter | `app/lib/render/`, `app/lib/export/` |
| Pipeline, crash log | `app/lib/pipeline/pipeline.dart`, `app/lib/diagnostics/run_log.dart` |
| Design reasons / progress / results / data | `DESIGN.md` / `PROGRESS.md` / `docs/results.md` / `docs/data_report.md` |
| Demo script, viva notes, report outline | `docs/demo_script.md`, `docs/viva_notes.md`, `docs/report_outline.md` |
| Licences and RICO terms | `LICENSES.md` |

## Timeline

| Date | Event |
|---|---|
| 2026-10-10 | P0 recon; P1 spec/renderer/exporter; P2–P4 skeleton, data pipeline, recognizer; P5 Collect mode; P6–P9 LLM tooling, evaluation, docs |
| 2026-10-11 | P11 photo mode begins: vectorizer, synthetic photos, photo study, demo script |
| 2026-10-12 | photo model v3 (typed F1 0.773); Qwen result; first real-photo crash found and fixed (R8); second real photo |
| 2026-10-13 | UI refresh (Material 3, bottom navigation, welcome card, launcher icon) |
| 2026-10-16 | synopsis report in the university template |
| 2026-10-27 | switch to Gemma 4 E4B; Kaggle notebook |
| 2026-11-04 | notebook checks for a GPU before the slow steps |
| 2026-11-05 | one-prompt-at-a-time generation; evaluate-only mode |
| 2026-11-05/07 | first Kaggle run: training done, evaluation broken by padding |
| 2026-11-07 | evaluation-only notebook; findings recorded |
| 2026-11-09 | E4B evaluation finished (8.5 h, 255 / 254 samples), imported and compared paired; this guide |

## Environment

| Item | Value |
|---|---|
| Laptop | Windows 11, Ryzen 7 4800H (8 cores/16 threads), 15.4 GB RAM, RTX 3050 Ti Laptop **4 GB**, C: nearly full, D: for all heavy data |
| Toolchain | Flutter 3.44.0 / Dart 3.12.0, Python 3.12.10 + `uv`, JDK 21 (Android Studio), NDK 28.2 |
| Python pins | torch **2.14.1**, onnx 1.23.2, **onnxruntime 1.28.0**, numpy 2.5.3, jsonschema 4.26.0, apted 1.0.3, flask 3.1.3 |
| Kaggle (eval notebook) | unsloth 2026.10.3, transformers 5.17.0, trl 1.13.0, peft 0.21.2, bitsandbytes 0.50.2 |
| Android | minSdk 30, arm64-v8a, package `dev.sketch2app.sketch2app` |
