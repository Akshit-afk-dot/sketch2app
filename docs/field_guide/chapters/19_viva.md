---
num: 19
part: Part J · Results and defence
title: The viva drill
lead: Sixty-odd questions in the order an examiner tends to ask them, with the answer you can give in under a minute and the chapter to reread when you cannot. The last group are traps: questions whose premise is slightly wrong, which a careful answer must correct.
---

## How to use this chapter

Cover the answer, say yours aloud, then compare. If your answer has the *number* and the *reason*, you are in good shape; if it only has one, reread the chapter in brackets. Answers are deliberately short.

## A · The big picture

:::qa What does the system do, end to end?
You sketch an app on paper (photographed) or on the tablet canvas. Strokes (or the photo's extracted pseudo-strokes) go to our transformer recognizer, which finds elements and arrows; ML Kit reads the handwriting; a layout stage (rules by default, or a fine-tuned LLM) writes a compact JSON UI spec; a Dart interpreter renders it live and a code generator exports a Flutter project. All on the device, offline. *(Ch. 1)*
:::

:::qa Why not one end-to-end model, image in and code out?
Each stage can then be tested, measured and replaced alone, and each has a deterministic fallback, so a failure degrades quality instead of breaking the demo. It also fits a phone: a 2 M-parameter recognizer plus a small LLM writing ~120-token specs, instead of a large vision-language model writing code. *(Ch. 1)*
:::

:::qa Why offline and on-device?
Classrooms have poor connectivity, sketches may be private, and there is no cloud cost. The recognizer ships in the APK (8 MB), ML Kit's pack downloads once, the layout model is pushed once or hosted on the user's own laptop, and every stage has an offline fallback. *(Ch. 1, 15)*
:::

:::qa Which models did you use, and which did you build?
Built by us: the **ink stroke recognizer** (1.98 M parameters) and the **photo recognizer** (the same network fine-tuned on synthetic photos); we fine-tuned **Gemma 4 E4B** and **Qwen3.5-0.8B** with LoRA. Used as is: **ML Kit Digital Ink** (drawn handwriting) and **ML Kit Text Recognition** (photo OCR). Plus rule-based twins of the recognizer and the layout. *(Ch. 1)*
:::

:::qa What is your contribution?
A stroke-level transformer recognizer with pairwise grouping; a compact closed-vocabulary UI spec with a fine-tuned small LLM and a rules twin; a fully offline Android pipeline with fallbacks; a programmatic dataset and real-data collection protocols; and photo mode: a deterministic vectorizer plus a recognizer fine-tuned on its output. *(Ch. 18)*
:::

:::qa What are the "twins", and why have them?
Every learned stage has a rule-based implementation: it is the safety net (the demo never dead-ends) and the baseline the learned model is measured against. The recognizer's twin is `heuristic_recognizer.dart`; the layout's is `heuristic_layout.dart`; handwriting's twin is "generic labels". *(Ch. 7, 10, 15)*
:::

:::qa How is the photo model different from the ink model?
Same architecture, features, decoder and ONNX shape. The photo model starts from the ink model and is fine-tuned on pseudo-strokes from 23,893 synthetic photos vectorized by the app's own code, so it learns the vectorizer's quirks (invented order and timing, merged or split lines). Typed F1 on synthetic photos: 0.773, versus 0.311 for the ink model zero-shot. *(Ch. 5, 8)*
:::

## B · The UI spec

:::qa Why a UI spec instead of generating Dart directly?
Four reasons: tokens (generated Dart costs 3.9× the spec; decode time is linear in tokens), validity (a closed vocabulary can be validated and repaired; there is no Dart compiler on the phone), two consumers (one spec drives both preview and export), and measurability (trees compare with tree-edit distance; code does not). *(Ch. 3)*
:::

:::qa What is the canonical form, and why have one?
Fixed key order, defaults omitted, no whitespace, integers as integers: one spec, one string. It makes LLM targets deterministic, exact-match meaningful, and lets Python and Dart be tested byte-for-byte on shared fixtures. *(Ch. 3)*
:::

:::qa How do you validate a spec?
A JSON Schema (draft 2020-12) for structure plus semantic rules a schema cannot say (unique screen ids, navigation targets that exist, no list inside a repeated item, depth ≤ 10), in both Python and Dart, with shared fixtures. Six error codes: `json schema dup_id bad_go nesting depth`. *(Ch. 3)*
:::

:::qa Why a direct interpreter for the preview instead of `rfw`?
The vocabulary is closed and typed with Dart sealed classes, so the interpreter's `switch` is exhaustive; `rfw` would add a translation layer, still need local widgets for state and navigation, and its server-pushed UI strength does not apply offline. *(Ch. 14)*
:::

:::qa How do you guarantee the preview and the exported app behave identically?
Both implement one widget table, and the helper widgets (`sketch_widgets.dart`) are copied verbatim into every export; a test fails if the embedded copy drifts. *(Ch. 14)*
:::

:::qa Why are the keys abbreviated (`t`, `c`, `v`)?
Every key costs tokens and on-device decode time is proportional to output tokens; the spec is about 122 tokens per screen. The cost is readability for humans, not for the phone. *(Ch. 3)*
:::

## C · Strokes and photos

:::qa Why strokes and not a rendered image?
Ink arrives segmented, ordered and timed: an outline is one quick closed stroke; a word is many small strokes close in time. A pixel image discards that, and ~100 strokes are far cheaper than a megapixel canvas. *(Ch. 1, 8)*
:::

:::qa Why turn a photo into strokes instead of training an image detector?
One recognizer, decoder, layout and editing path serves both inputs; the user can erase stray strokes before converting; and the vectorizer is deterministic and testable. Its weaknesses (touching lines merge, a box can split) are handled by training the photo model on exactly its output. *(Ch. 5)*
:::

:::qa Walk me through the vectorizer.
Decode and grayscale; downscale to 1280 px; find the paper (Otsu on an 8-px grid, largest bright region, shrunk one cell); Bradley–Roth adaptive threshold (15% and ≥ 16 grey levels below the local mean); 3×3 majority smoothing; speck and blob removal; ruled-line removal; Zhang–Suen thinning; skeleton graph; spur pruning; join strokes straight through junctions (< 45°); Ramer–Douglas–Peucker; reading order with synthetic timing. *(Ch. 5)*
:::

:::qa How do you handle ruled notebook paper?
Find the paper's angle by the sharpest projection profile (±10°), measure each line's coverage, accept ruling if ≥ N evenly spaced lines each span half the page, fit a grid to recover hidden lines, refine each line in 8 stretches, and erase line pixels except where a pen stroke crosses. On the first real photo: 11 lines removed, 333 → 224 strokes. *(Ch. 5)*
:::

:::qa How do you get labels for strokes extracted from photos?
Each synthetic sample is rendered as a photo, run through the app's vectorizer, and every pseudo-stroke takes the label of the element group under most of its points (voting by group, because one traced loop can merge four pen strokes). Strokes mostly over blank paper are labelled noise and dropped by the decoder. *(Ch. 5)*
:::

:::qa Why OCR for photos but Digital Ink for drawings?
Digital Ink needs real pen trajectories; a photo's pseudo-strokes have none, so OCR reads the pixels instead. *(Ch. 6)*
:::

:::qa Why is the vectorizer written in Dart rather than Python?
It must behave identically when producing training data and on the device; a Python copy would drift. The data pipeline calls the app's own code compiled to an executable (~100 ms per photo). *(Ch. 5)*
:::

:::qa What does photo mode not handle?
Squared or coloured paper, strong perspective (> ~10° off top-down), drawings touching the paper's edge; arrows are fragile (synthetic link F1 0.180) and tiny marks like three dots are lost. *(Ch. 5, 16)*
:::

## D · The recognizer

:::qa Describe the recognizer.
Per stroke: 32 arc-length-resampled points through a 1-D CNN plus 16 geometry/timing features; add 2-D sinusoidal position and drawing-order encodings; a 4-layer pre-norm transformer (d 192, 6 heads) over all strokes; heads for stroke class (4), element type (18 + NONE) and pairwise same-group affinity. 1.98 M parameters, 8.05 MB ONNX. *(Ch. 8)*
:::

:::qa Why a transformer over strokes?
A stroke's meaning depends on its neighbours: a rectangle is a button if text is inside, an image if an X is inside, an input if a label sits above. Self-attention lets every stroke see every other, so context is learned instead of hard-coded. *(Ch. 8)*
:::

:::qa How do you group strokes when you do not know how many elements there are?
Predict, for every pair, whether the strokes belong together; cluster with average-linkage agglomerative clustering, merging while the average affinity exceeds 0.5. Average linkage resists chaining: one wrong confident pair cannot glue two elements together, as connected components would. *(Ch. 8)*
:::

:::qa Why no bounding-box regression head?
An element's box is exactly the union of its strokes, which we have after grouping; a regression head would only add error. *(Ch. 8)*
:::

:::qa What is the loss, and what is `pos_weight 5` for?
Cross-entropy on stroke class + cross-entropy on element type + 2 × binary cross-entropy on all stroke pairs. Same-group pairs are a few percent of all pairs, so positives are weighted ×5 to stop the model getting 97% right by always answering "different". Affinity has weight 2 because a grouping error ruins an element. *(Ch. 8)*
:::

:::qa How do you pick the checkpoint?
By typed element F1 on 1,000 decoded validation sketches after every epoch, the metric we report, not the loss. *(Ch. 8)*
:::

:::qa How do you know the phone runs the same model as Python?
Three checks: PyTorch vs ONNX Runtime outputs (max difference 9.9 × 10⁻⁵), Python vs Dart features and decoder on fixtures, and an in-app self-test running a fixture through ONNX Runtime on the device. *(Ch. 8)*
:::

:::qa Why ONNX Runtime and not LiteRT?
`litert-torch` export is Linux-only while we develop on Windows; ONNX exports and is tested natively, keeps a dynamic stroke axis, the Python and Android runtimes are the same version (1.28.0), and it avoids a second LiteRT native library next to LiteRT-LM. *(Ch. 8)*
:::

:::qa Which class is weakest and why?
`card`, at 87.4% on matched elements: a rectangle containing other elements is genuinely ambiguous (one card? two? a container?). All other classes are above 98%. *(Ch. 8)*
:::

:::qa How do you tell a circle from a rectangle in the rule-based baseline?
Enclosed area ÷ bounding-box area: about π/4 ≈ 0.785 for any ellipse, about 1 for a rectangle; `> 0.88` → rectangle, `> 0.6` → ellipse, for closed strokes. *(Ch. 7)*
:::

## E · The data

:::qa Where does the training data come from?
RICO's semantic annotations (66,261 Android screens, JSON only) are converted into UI specs (42,313 kept), then each spec is drawn as a synthetic sketch by our own program with human-like pen noise, so every stroke's class and group are known exactly. *(Ch. 9)*
:::

:::qa Why is all the data programmatic? Why never LLM-generated?
Labels are exact by construction, there are no LLM mistakes in the data, and everything is reproducible from a seed. It is a stated project rule. *(Ch. 9)*
:::

:::qa How do you avoid train/test leakage?
Splits are by app (SHA-1 of the package name, 80/10/10): no app's screens appear in two splits. Real sketches are split by participant. *(Ch. 9)*
:::

:::qa Why lay the sketch out yourselves rather than at RICO's pixel positions?
Our spec simplifies the app; drawing at the app's positions would leave gaps and mismatches. Our own layout guarantees sketch = gold spec, and whatever changes to fit (a shortened label, a dropped trailing element) changes the gold too. *(Ch. 9)*
:::

:::qa RICO has no dividers and almost no bottom navs. How does the model learn them?
Legend-coverage augmentation inserts dividers (35%), bottom navs (12%), FABs, radios, switches (10% each) and grids (30% of card lists) before sketching, with labels from the corpus. *(Ch. 9)*
:::

:::qa Why XY-cut for converting RICO?
Greedy row grouping flattened nested layouts (thumbnail + title + description became one row). Recursive XY-cut, a classic document layout algorithm, recovers rows of columns from component boxes. *(Ch. 9)*
:::

:::qa Your data is synthetic. Why should results transfer to real drawings?
The noise model covers the main human variations, but it is an assumption. The real-sketch rows from Collect mode and the Photo study are the check; they are pending and reported separately. *(Ch. 9, 18)*
:::

## F · The layout model

:::qa What does the LLM see and produce?
A compact element list (type, integer-percent box and label per element, reading order, resolved links `L 2>S2`) and it outputs the canonical spec JSON. Arrows are resolved geometrically before the model sees them. *(Ch. 11)*
:::

:::qa Why fine-tune instead of just prompting?
The base model with three examples is a reported baseline (pending for Gemma). Fine-tuning teaches the exact format, the id rule and our layout conventions, and is cheap with LoRA. *(Ch. 11)*
:::

:::qa What is LoRA, and what are your hyper-parameters?
Freeze the weights; learn a low-rank correction ΔW = (α/r)·B·A. Rank 16, α 32, dropout 0, on all attention and MLP matrices of the language layers: 34.9 M trainable parameters (0.44% of 8 B stored). lr 2e-4, cosine with 20 warmup steps, effective batch 16, 500 steps (4,000 examples × 2 epochs). *(Ch. 11)*
:::

:::qa What is QLoRA?
LoRA on a frozen 4-bit (NF4) quantised base, dequantised on the fly, so a 16 GB T4 can fine-tune an 8 B-stored model and a 4 GB laptop GPU can fine-tune a 0.8 B one. *(Ch. 11)*
:::

:::qa Why are the training inputs deliberately noisy?
At test time the input comes from a recognizer and handwriting reader that make mistakes. We replay the recognizer's measured per-type miss rates, confusions, false positives and box jitter on gold element lists (20% stay clean), so the model learns to recover. *(Ch. 11)*
:::

:::qa What happens when the LLM outputs invalid JSON?
Repair (strip prose, balance brackets, remove trailing commas, drop unknown keys/types, fix one-option radios, drop dangling links) → validate → retry at temperature 0 → rule-based layout. In LAN mode llama.cpp can also constrain decoding to the schema. *(Ch. 12)*
:::

:::qa Why Gemma 4 E4B, and why Qwen3.5-0.8B as well?
Qwen3.5-0.8B is the small model that trains on the laptop; since it did not beat the rules, the larger Gemma 4 E4B (4 B effective, 8 B stored, Apache-2.0, runs on LiteRT-LM) is the next candidate. Both are fine-tuned on identical data and scored on the same 300 samples. *(Ch. 11)*
:::

:::qa What does "E4B" mean?
"Effective" 4 B parameters: the model stores about 8 B numbers, much of them per-layer embedding lookup tables, so its compute behaves like a ~4 B transformer. *(Ch. 11)*
:::

:::qa Does the fine-tuned LLM beat the rules?
Raw outputs: not distinguishably. On the same 255 synthetic samples Gemma 4 E4B scores tree similarity 0.835 against 0.819 (+0.017, 95% interval −0.007 to +0.038); Qwen scores 0.807. With the rules as fallback for outputs that fail validation, which is how the app runs it: yes, 0.860 vs 0.819 (+0.041, interval +0.027 to +0.056). The rules still lead on types, links, labels and speed, and synthetic data favours them, so rules stay the default until real sketches decide. *(Ch. 11, 16)*
:::

:::qa What happened on Kaggle?
Training finished (loss 1.12 → 0.089). The first evaluation broke: batched generation with left padding gave valid JSON for 35/262 padded prompts against 34/38 unpadded, and the partial outputs were lost. The fix was one-prompt-at-a-time generation, a preflight, saving each output immediately and a quality gate. The re-run used its full 8.5-hour budget and scored 255 / 254 of the 300 samples at about a minute per spec. *(Ch. 12)*
:::

:::qa How does the model run on the phone?
LiteRT-LM via `flutter_edge_ai`, using a `.litertlm` bundle (3.0–3.7 GB for E4B) pushed once with adb, Android 11+ and arm64. Or from the laptop over Wi-Fi (LAN mode, llama.cpp with a ~5 GB GGUF split between GPU and CPU). *(Ch. 12)*
:::

## G · Evaluation

:::qa Explain each metric.
Detection P/R/F1 at IoU ≥ 0.5 (any-type and typed); stroke accuracy; JSON and schema validity; tree similarity `1 − TED/max(|T|)` (APTED, structure only); leaf-type F1; link F1 over samples that have links; label accuracy; latency; model size; `flutter analyze` pass rate. *(Ch. 13)*
:::

:::qa Why tree-edit distance?
A spec is a tree; TED is the minimum insertions, deletions and relabellings to turn one into the other, so a mostly-right answer scores high rather than zero. *(Ch. 13)*
:::

:::qa Why evaluate the layout on gold input and on recognizer output?
Gold input isolates the layout stage; recognizer output includes upstream errors. The gap is the cost of recognition errors. *(Ch. 13)*
:::

:::qa Why is tree similarity at most 0.816 even with perfect input?
The spec carries details a sketch cannot show (icon identity, heading level, paragraph line count), so even a perfect layout stage cannot reach 1. *(Ch. 10, 13)*
:::

:::qa Did you compute confidence intervals?
For the layout comparison, yes: paired differences on the same samples with 95% bootstrap intervals (10,000 resamples, `s2a.layout.compare`). They show the raw LLM-versus-rules gap is noise and the with-fallback gain is real. The recognizer's margin (0.980 vs 0.487) needs no interval to be convincing. *(Ch. 13)*
:::

:::qa What were the ablations?
Spec vs direct Dart (tokens measured: 3.9×); noise on/off for the layout model; recognizer with/without real-data fine-tuning (the last two pending). *(Ch. 16)*
:::

## H · Engineering

:::qa How do you know the app works offline?
ML Kit's pack is downloaded once, the recognizers are bundled, the layout model is pushed to the device, and every stage has an offline fallback; the demo script runs the whole flow in airplane mode. *(Ch. 15)*
:::

:::qa How did you debug the phone crash?
Breadcrumb logging showed the app died inside `onnx run`. A first guess (Arm kernels) was wrong; an x86_64 release build on the emulator reproduced it and its log showed R8 had renamed ONNX Runtime's Java classes that native code looks up by name. Release builds now skip R8. Lesson: test the release APK. *(Ch. 17)*
:::

:::qa Why do you never run `flutter build apk` in the repo?
The first release build wrote ~3 GB of caches to a nearly full C: drive and failed; `build_apk.ps1` mirrors to D: with Gradle's home there (and the repo is in OneDrive, which locks Gradle's cache). *(Ch. 15)*
:::

:::qa How is the project tested?
97 Python tests (pytest, ruff, mypy) and 100+ Dart tests (`flutter analyze`, `flutter test`) including goldens and cross-language fixtures; 11/11 exported example projects pass `flutter analyze` with stricter lints and their generated tests. *(Ch. 15)*
:::

## I · Traps

Each of these has a premise that is slightly false. The skill is to say so calmly and give the right fact.

:::trap "Your LLM beats the rule-based layout, right?"
Not on its own: Gemma's raw outputs are +0.017 tree similarity on the same samples, with an interval that includes zero, and Qwen is slightly below. Combined with the rules as fallback, which is how the app runs it, the LLM is better: +0.041 with an interval that excludes zero. But the rules still lead on types, links, labels and speed, and this is synthetic data. *(Ch. 11, 16)*
:::

:::trap "The with-fallback number is cheating: you used the rules' answers."
No. The switch uses only schema validation, which the app has at run time without the gold answer, so it measures exactly the deployed policy, and it is conservative because it skips the app's repair and retry. The raw numbers are reported right next to it. *(Ch. 13)*
:::

:::trap "You got 98% on real sketches."
No: 0.980 is typed element F1 on 1,000 *synthetic* test sketches from apps never seen in training. Real-sketch rows are pending (Collect mode). *(Ch. 8, 16)*
:::

:::trap "Typed F1 0.980 is accuracy."
It is an F1 score for element detection: a prediction counts only if its box overlaps a gold element at IoU ≥ 0.5 *and* its type is right; it balances precision (0.986) and recall (0.973). Stroke accuracy (≈ 1.000) is the separate per-stroke class measure. *(Ch. 13)*
:::

:::trap "Photo model 0.773 means 77% of photos convert correctly."
No: it is typed element F1 on 995 *synthetic* photos, not a per-photo success rate. *(Ch. 5, 16)*
:::

:::trap "You trained on RICO screenshots."
No. Only RICO's JSON semantic annotations were downloaded (158 MB); the screenshots (6.5 GB) were neither needed nor downloaded. The sketches are drawn by our own program from the converted specs. *(Ch. 9)*
:::

:::trap "So you did not build a handwriting recognizer."
Correct, deliberately: reading arbitrary handwriting needs far more real data than the project could collect; ML Kit does that offline. Our models decide *which strokes are text and which element they label*. *(Ch. 6)*
:::

:::trap "Your final language model is Gemma E2B."
No: it was the first plan; on 2026-10-27 the project moved to Gemma 4 **E4B**. Some older figures still say E2B. *(Ch. 1, 11)*
:::

:::trap "The app runs the LLM on the phone by default."
No: the default layout engine is the rule-based builder. The LLM (on-device or LAN) is an option, protected by repair and fallback. *(Ch. 12, 15)*
:::

:::trap "LoRA trains the whole network."
No: it freezes the base weights and trains small low-rank matrices: 34.9 M parameters, about 0.44% of the model's stored parameters. *(Ch. 11)*
:::

:::trap "You used an AI to make your training data."
No: training data is programmatic only, by project rule. The conversion uses RICO's real screens and hand-written rules; the sketches come from a randomised drawing program; text is taken from the corpus and from Hershey single-stroke fonts. *(Ch. 9)*
:::

:::remember Remember
- Always give **the number and the reason**.
- Correct false premises calmly: **synthetic vs real**, **default = rules**, **E4B not E2B**, **F1 is not accuracy**, **JSON only from RICO**.
- Where the honest answer is "pending", say what it needs: **people** (Collect, Photo study) or **a device** (latency).
:::
