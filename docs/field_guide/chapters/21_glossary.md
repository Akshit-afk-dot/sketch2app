---
num: 21
part: Part J · Results and defence
title: Glossary A–Z
lead: Every term in this guide, in one place, with the meaning it has in this project.
---

:::glossary
**Adapter (LoRA).** The small trained matrices `A` and `B` added beside a frozen weight matrix. Ours has 516 tensors, 34,881,536 parameters, 139.6 MB (chapter 11).

**AdamW.** An optimiser (Adam with decoupled weight decay). The recognizer uses it at lr 6e-4, weight decay 0.05; the E4B notebook uses an 8-bit version.

**Affinity.** The recognizer's pairwise score for "these two strokes belong to the same element", from a query/key dot product, symmetrised (chapter 8).

**APK.** An Android application package. Ours is arm64-only, about 132 MB, built only through `scripts/build_apk.ps1`.

**APTED.** All Path Tree Edit Distance: the exact algorithm used to compute tree edit distance between spec trees (chapter 13).

**Arc length.** Distance measured along a stroke's path. Strokes are resampled to 32 points equally spaced by arc length.

**Arrow.** A sketched navigation link. The tail finds the element it starts on; the head finds the screen it points into.

**Attention (self-attention).** The transformer operation in which every item (here every stroke) gathers information from every other, weighted by learned relevance.

**Average linkage.** Hierarchical clustering where two clusters' distance is the *average* over all pairs. It resists chaining, unlike connected components.

**Batch size.** Examples per optimiser step. Recognizer 32; LLM effective batch 16 (2 × 8 accumulation for Gemma, 1 × 16 for Qwen).

**bf16.** bfloat16, a 16-bit float format with float32's range. The recognizer trains with bf16 autocast; the T4 lacks it, so Gemma falls back to float32.

**Bottom navigation.** A screen slot: a band at the bottom with 2–5 items; the legend's "band at the bottom with 3–5 icons".

**Bradley–Roth.** An adaptive threshold: a pixel is ink if it is darker than its local mean by a margin (here 15% and ≥ 16 grey levels).

**Breadcrumbs (crash).** Log lines written before and after each risky step so a native crash can be located on the next launch (chapter 15).

**Canonical form.** The unique serialisation of a spec: fixed key order, defaults dropped, no whitespace, integers as integers.

**Card.** A spec node: a boxed group, optionally tappable. The recognizer's hardest class (87.4%).

**Chaining.** In clustering, one confident wrong link merging two groups that should stay apart.

**Checkpoint.** A saved training state (adapter plus early-stopping state) so a stopped run can resume.

**CER (character error rate).** Share of characters wrong in handwriting reading. The LLM noise model assumes 8% until re-measured.

**Collect mode.** The in-app tool that records real drawn sketches with exact labels, one element part per step.

**Context window.** The total tokens (prompt plus answer) a language model can hold. On device: 4,096.

**Contract.** One of the three versioned JSON documents between stages: ink, elements, UI spec.

**Cosine schedule.** A learning rate that falls along a half cosine after warmup, settling smoothly toward zero.

**Cross-entropy.** The standard loss for classification heads.

**Decoder (recognizer).** The code turning model outputs into an element list: clustering, type votes, boxes, arrows (Python and Dart copies).

**Digital Ink (ML Kit).** Google's on-device handwriting recognizer that reads pen trajectories; pack `en-US` ≈ 20 MB; used for drawn sketches.

**Divider.** A long horizontal line. RICO has no divider label, so the data pipeline inserts them.

**Dropout.** Randomly zeroing activations in training to reduce overfitting (0.1 in the recognizer; 0 in LoRA).

**E4B.** Gemma 4's "effective 4 B" model: about 8 B stored parameters, mostly per-layer embedding tables, with ~4 B-parameter compute.

**Early stopping.** Ending training when a validation metric stops improving; here validation tree similarity, patience 3.

**Element.** One recognized UI thing with type, box, strokes and label; 18 types.

**elements.v1.** The element-list contract between recognizer and layout.

**Epoch.** One pass over the training data.

**EXIF orientation.** A tag in a JPEG saying how it should be rotated; the app guards against decoders that ignore it.

**F1.** The harmonic mean of precision and recall, 2PR/(P+R).

**FAB.** Floating action button; a screen slot, drawn as a circle with a plus near the bottom-right.

**Fallback.** The deterministic implementation used when a learned stage fails or times out.

**Fidelity (colour scheme).** The Material 3 variant that keeps the seed colour vivid; the app's `#3B5BDB` ink blue.

**Fixture.** A saved input/expected-output pair shared by Python and Dart tests.

**Flutter.** Google's UI toolkit; the app, the preview and the exported projects are Flutter (3.44, Dart 3.12).

**Frame.** A screen outline: a 360 × 760 template placed with "New screen", or a rectangle drawn by hand.

**GBNF.** llama.cpp's grammar format; the schema is converted to it to force valid JSON in LAN mode.

**GELU.** The smooth activation function used in the recognizer's convolutions and transformer.

**Gemma 4.** Google's open model family (Apache-2.0). The project fine-tunes E4B.

**GGUF.** llama.cpp's model file format. The E4B q4_k_m GGUF is about 5 GB.

**Gold input.** Perfect element lists, used to test the layout stage in isolation.

**GRPO.** A reinforcement-learning method; a planned stretch goal with a reward from schema validity, tree similarity and box IoU. Not started.

**Gradient accumulation.** Summing gradients over several small batches to act like a larger one (Gemma: 8 × 2).

**Gradient checkpointing.** Recomputing activations in the backward pass to save memory.

**Greedy decoding.** Always picking the most likely token (temperature 0), the retry mode.

**Head (model).** A small output layer on a shared representation; the recognizer has three.

**Hershey fonts.** Single-stroke vector fonts used to draw synthetic handwriting; their licence needs an acknowledgement.

**Hugging Face.** The model hub and libraries (transformers, PEFT, TRL) used for the LLMs.

**ink.v1.** The raw-ink contract: strokes of `(x, y, t)` plus optional frames.

**IoU.** Intersection over Union of two boxes; a match needs ≥ 0.5.

**Interpreter (renderer).** The Dart `switch` over spec nodes that builds the live preview.

**JNI.** Java Native Interface, how Android Java code calls native libraries; R8's renaming broke ONNX Runtime's JNI class lookups.

**JSON Schema.** A declarative description of valid JSON; draft 2020-12 defines the spec's structure.

**Key / query / value.** The three projections in attention; the affinity head also uses a query and key.

**KleidiAI.** Arm-optimised kernels in ONNX Runtime. Wrongly suspected for the crash; the cause was R8.

**LAN mode.** Hosting the LLM on the laptop (Flask + llama.cpp) for the phone to call over Wi-Fi.

**Layout.** Turning an element list into a spec tree: rows, cards, repeats, links, slots, names.

**Left padding.** Padding batched prompts on the left so generation continues from the real last token; the source of the E4B bug.

**Legend.** The set of shapes that mean UI elements; the contract between user, data and models.

**LiteRT-LM (`.litertlm`).** Google's on-device LLM runtime and its model bundle format.

**llama.cpp.** A C++ inference engine for GGUF models, with grammar-constrained decoding.

**LoRA.** Low-Rank Adaptation: learn `ΔW = (α/r)·B·A` instead of changing `W`. Ours: r 16, α 32.

**Majority filter.** A 3×3 vote that fills pinholes and removes single-pixel noise in the ink mask.

**Material 3.** Google's design system; the app and exported projects use it.

**ML Kit.** Google's on-device ML SDK; the project uses Digital Ink and Text Recognition.

**NF4.** NormalFloat 4-bit quantisation, used for the frozen base weights in QLoRA.

**NONE (type).** The 19th element-type class: frames, arrows and photo noise have no element type.

**Noise class.** The label for photo pseudo-strokes that belong to no element; dropped by the decoder.

**OCR.** Optical character recognition; ML Kit Text Recognition reads photo labels from pixels.

**ONNX.** Open Neural Network Exchange, the model format; ONNX Runtime 1.28.0 runs the recognizer on the phone.

**Otsu's method.** Automatic threshold that best separates two intensity groups; used for paper detection.

**Padding.** Filler tokens or strokes added to equalise lengths in a batch, hidden by an attention mask.

**Parity test.** A test that two implementations (PyTorch vs ONNX, Python vs Dart) agree.

**PEFT.** Hugging Face's parameter-efficient fine-tuning library; provides LoRA.

**Per-layer embeddings (PLE).** Extra embedding lookup tables per transformer layer in Gemma's small models, which make stored size exceed effective size.

**Photo study.** The in-app protocol that measures photo mode on real paper sketches; pending.

**Pre-norm.** LayerNorm applied before each transformer sub-layer, for stable training.

**Precision / recall.** Share of predictions that are right / share of gold items found.

**Pseudo-stroke.** A stroke extracted from a photo: it has a path but invented order and timing.

**QLoRA.** LoRA on a 4-bit quantised frozen base.

**Qwen3.5-0.8B.** Alibaba's small Apache-2.0 model; the laptop-trained LLM (0.87 B parameters).

**R8.** Android's release-build code shrinker; it renamed ONNX Runtime's classes and crashed the app (chapter 17).

**RDP.** Ramer–Douglas–Peucker line simplification, also the corner counter in the rule recognizer.

**Reading order.** Top to bottom in rows, left to right within a row; used for frames, elements and photo strokes.

**Recognizer.** The model that turns strokes into elements: ink and photo variants, plus a rule-based twin.

**Renderer.** Builds the live preview from the spec.

**Repair.** The stage that fixes common LLM output errors before validation.

**rfw.** Remote Flutter Widgets, evaluated and rejected for the preview.

**RICO.** A public dataset of Android app screens; the project uses its 66,261 semantic annotations (JSON only).

**Rank (LoRA).** The small inner dimension `r` of the correction matrices (16).

**Sample unit.** The distance unit of the recognizer: half the median frame height, about one frame width.

**Schema valid.** Passes the JSON Schema and the semantic rules.

**SFT.** Supervised fine-tuning: training on (prompt, answer) pairs.

**SHA-1 split.** Assigning each app to train/val/test by a hash of its package name.

**Sinusoidal embedding.** Encoding a number as sines and cosines of several frequencies, used for stroke position and order.

**Skeleton.** The one-pixel-wide centre line of a thick stroke (after Zhang–Suen thinning).

**Slots.** The three optional screen parts: app bar, bottom navigation, FAB.

**Spec (UI spec).** The compact JSON description of an app that drives preview and export.

**Spur.** A short false branch on a skeleton, pruned if shorter than a pen width.

**Stroke.** One pen-down-to-pen-up path of `(x, y, t)` points.

**Stylus-only mode.** Palm rejection: only the pen draws; fingers pan and zoom.

**Temperature.** Sampling randomness; 0.3 first attempt, 0 for the retry.

**Token / tokenizer.** The sub-word pieces a language model reads and writes; spec size is measured in Gemma 4 tokens.

**Transformer.** A neural network built from attention and feed-forward layers; here over strokes.

**Tree edit distance (TED).** Minimum node insertions, deletions and relabellings between two trees.

**Tree similarity.** `1 − TED / max(|T_pred|, |T_gold|)`, the layout metric.

**Triton.** A GPU compiler PyTorch ships only for Linux; why TRL's trainer cannot run on the laptop.

**TRL.** Hugging Face's training library (`SFTTrainer`).

**Twin.** The rule-based counterpart of a learned stage: fallback and baseline.

**Typed F1.** Element detection F1 requiring IoU ≥ 0.5 and the right type; the headline recognition metric.

**Unsloth.** A library for fast, memory-efficient LLM fine-tuning; used for Gemma 4.

**Validation.** Checking a spec against the schema and rules; also, the data split used for model selection.

**Vectorizer.** The pure-Dart photo-to-strokes converter (chapter 5).

**Warmup.** Gradually raising the learning rate at the start of training (500 steps for the recognizer, 20 for the LLMs).

**Weight decay.** A regulariser that shrinks weights slightly each step (0.05 for the recognizer).

**Writing area.** The box given to ML Kit with the strokes, telling it the size of the handwriting.

**XY-cut.** A recursive layout-analysis algorithm that splits boxes into horizontal bands then vertical columns; used on RICO.

**Zero-shot.** Using a model on a new task without further training; the ink model on photos scores 0.311.

**Bootstrap interval.** Resample the test samples with replacement 10,000 times and take the middle 95% of the resampled mean differences; used for the layout comparison (`s2a.layout.compare`).

**Paired comparison.** Scoring two methods on the same samples and analysing the per-sample differences, which removes the variation between samples.

**With rules fallback.** The layout score of the app's policy: the model's spec where it validates, the rules' spec where it does not (measured without repair and retry, so conservative).

**Zhang–Suen thinning.** The classic algorithm that peels a binary shape to a one-pixel skeleton.
:::
