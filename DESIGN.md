# DESIGN

Architecture, decisions, trade-offs and rejected alternatives. Each section says *why*, because every
choice here has to be defended in the viva. Status and numbers live in PROGRESS.md and docs/results.md.

## 1. Architecture

```
photo of paper ──► vectorizer (paper, threshold, thinning, tracing) ──► pseudo-strokes ─┐   (section 11)
ink strokes (x,y,t) ─────────────────────────────────────────────────────────────────────┤
                                                                                          ▼
               stroke recognizer (ink model, or photo model for photos) ──► elements (type, box, stroke ids) + arrows
                              (own model; heuristic fallback)
text groups ──► ML Kit Digital Ink (drawn) / ML Kit OCR on the photo ──► labels
elements + labels + arrows ──► layout model ──► UI spec JSON ──► validate/repair
                              (fine-tuned Gemma 4 E4B / Qwen3.5-0.8B; heuristic fallback)
UI spec ──► renderer (live preview)       UI spec ──► exporter (Flutter project zip)
```

Every ML stage has a deterministic heuristic twin. The twin is (a) the demo safety net and (b) the
baseline the trained model is measured against.

## 2. UI spec v1

Source of truth: `spec/schema/ui_spec.v1.schema.json`. Validators: `ml/s2a/spec/validate.py`,
`app/lib/spec/parse.dart`. Canonical serializers: `ml/s2a/spec/canonical.py`, `app/lib/spec/canonical.dart`.

### Why a spec instead of generating Dart

- **Tokens.** Measured on the 11 example apps (`python -m s2a.spec.tokens`, docs/results/spec_tokens.json):
  median ~122 tokens per screen in canonical form with the Gemma 4 tokenizer. On-device decode time grows
  linearly with output tokens, so the representation size directly sets latency. The spec-vs-Dart token
  ratio is measured in P7 (ablation).
- **Validity by construction.** A closed vocabulary can be validated and repaired. Free-form Dart can
  fail to compile in unbounded ways, and we cannot run the Dart compiler on the phone.
- **Two consumers.** The same spec drives the live preview (interpreted) and the export (code-generated).
- **Evaluation.** A tree is comparable with tree-edit distance; code is not.

### Changes from the starting format (changelog)

| Change | Reason |
|---|---|
| `appbar`, `bottomnav`, `fab` are screen slots, not body nodes | They map 1:1 to `Scaffold.appBar/bottomNavigationBar/floatingActionButton`; a body containing an appbar has no meaning, so the schema forbids it instead of the renderer guessing. |
| Defaults are omitted in canonical form (`text.s=body`, `btn.variant=primary`, `input.secure/multiline=false`) | Shorter targets, and one spelling per meaning so exact-match and SFT targets are unambiguous. |
| Fixed key order per node type; no whitespace | Unique serialization. Python and Dart produce byte-identical output (shared fixtures). |
| Closed icon set (39 names) mapped to Material icons | The model picks from a list instead of inventing names the exporter cannot resolve. `circle` is the generic doodle. |
| `go` also allowed on `card`, `text`, `icon`, `avatar`, nav items and `fab` | Sketches draw arrows from any element; list cards opening a detail screen is the most common case. |
| `img.h` is percent of screen height (5-100) | Resolution-independent and already quantized for the LLM. |
| `appbar.icons` (0-4 icon nodes) | Search/menu/cart icons in the top band are very common in sketches and in RICO. |
| Limits: 1-8 screens, 1-40 children, list n <= 50, grid n <= 60 / 2-4 cols, depth <= 10, no list/grid inside a repeated item | Bounds keep generation short and rendering safe; nested repetition has no clean sketch convention. |
| Strings: 1-80 chars, no control characters | Keeps escaping identical across languages and blocks prompt-injected newlines in labels. |

### Error codes (shared by both validators)

`json` (Dart only, malformed text), `schema` (structure), `dup_id`, `bad_go`, `nesting`, `depth`.
Semantic checks run only when the structure is valid, in both languages.

## 3. Renderer: direct interpreter, not rfw

Decision: `app/lib/render/spec_renderer.dart` interprets the typed spec with one `switch` over a sealed
class hierarchy.

rfw (`package:rfw` 1.1.4) was evaluated and rejected:
- rfw needs its own library format plus a "local widget library" that we would have to write anyway
  for stateful controls (checkbox, radio, switch) and navigation, so it adds a translation layer
  (spec -> rfw text -> widgets) with no gain for a closed, 17-type vocabulary.
- Type safety: Dart 3 sealed classes make the interpreter's `switch` exhaustive, so adding a node type
  is a compile error until both renderer and exporter handle it. rfw's dynamic data model loses that.
- rfw's strength (server-pushed UI updates without app releases) does not apply to an offline app.

Preview fidelity tricks:
- The preview owns a `Navigator` (screens are routes, so the system back gesture and app bar back
  arrow work) and a `MediaQuery` sized to the preview pane, so `img` heights match a phone.
- `lib/render/sketch_widgets.dart` (stateful controls, grid, placeholder image, paragraph, `goTo`) is
  copied verbatim into every exported project. A test fails if the embedded copy drifts, so preview
  and exported app behave identically.

## 4. Exporter

`app/lib/export/` is pure Dart (no Flutter imports): `exportProject(spec)` returns a sorted
path -> content map. Deterministic: same spec, same bytes.

- **Code IR.** Widgets are built as a small expression tree (`code.dart`) that knows which nodes are
  const-capable. The printer places `const` only on the outermost const-capable node, which satisfies
  `prefer_const_constructors` without triggering `unnecessary_const`, and breaks lines in the same
  tall style as `dart format` (one argument per line, trailing comma, 80 columns).
- **Exported lint level is stricter than the Flutter template** (`prefer_const_constructors`,
  `prefer_const_literals_to_create_immutables`, `prefer_single_quotes` on top of flutter_lints 6), so
  "zero analyzer issues" is a meaningful claim.
- **Android folder** is the Flutter 3.44 template reduced to text files: the Gradle wrapper jar and
  scripts are regenerated by the Flutter tool (the template itself gitignores them), and the PNG
  launcher icons are replaced by a vector drawable. The zip stays small and fully text-diffable.
- **Routes**: first screen is `/`, others `/<id>`; `goTo(context, route)` in sketch_widgets.dart.

## 5. Spec -> widget mapping (shared contract)

Renderer (`spec_renderer.dart`) and exporter (`screen_codegen.dart`) implement exactly this table.

| Spec | Widget |
|---|---|
| screen | `Scaffold(appBar?, body: SafeArea(SingleChildScrollView(padding 16, child: body)), bottomNavigationBar?, floatingActionButton?)` |
| appbar | `AppBar(leading: IconButton, title: Text, actions: [IconButton...])`; `leading` only when the first icon is `back` or `menu` (Material convention) |
| bottomnav | `NavigationBar` (selected = item whose `go` is this screen), tap -> `goTo(replace: true)` |
| fab | `FloatingActionButton(child: Icon)` |
| col | `Column(stretch, spacing 12)` |
| row | `SketchRow` (lib/sketch_widgets.dart): a `Row(spacing 8)` with children in `Expanded` except icon/avatar; when the icons/avatars (at most 48 px each) do not fit the width the row actually gets, or it has more than 6 items, a `Wrap` instead, so nested rows in narrow cards never overflow (found end to end on a synthetic photo) |
| card | `Card(Padding 12, Column(stretch, spacing 8))`; with `go`: `InkWell` inside, `Clip.antiAlias` |
| list | `Column(stretch, spacing 8, [for i < n: item])` |
| grid | `GridOf(columns, count, itemBuilder)` (rows of `Expanded`, content-sized) |
| text | h1 `headlineSmall`, h2 `titleLarge`, body default, caption `bodySmall`, link `TextButton`; non-link with `go`: `InkWell` |
| para | `Paragraph(lines)` (lorem ipsum, `maxLines`) |
| btn | primary `FilledButton`, secondary `OutlinedButton`, text `TextButton` |
| input | `TextField(OutlineInputBorder, labelText, obscureText if secure, 3-5 lines if multiline)` |
| check / radio / switch | `CheckField` / `RadioField` (`RadioGroup` API) / `SwitchField` |
| img | `PlaceholderImage(heightFactor = h/100)` |
| icon | `IconButton(Icon(Icons.<material id>))` |
| avatar | `CircleAvatar(Icon(Icons.person))`; with `go`: `InkWell(customBorder: CircleBorder())` |
| divider / spacer | `Divider()` / `SizedBox(height: 24)` |

Unlinked buttons stay enabled (`() {}`) so the preview feels like a real app.

## 6. Runtime choices (from P0 recon)

- **Stroke recognizer runtime: ONNX Runtime** (`flutter_onnxruntime` 1.9.0, ORT 1.28.0 on Android)
  over LiteRT. Export and parity tests run on the Windows dev laptop (litert-torch is Linux-only), the
  stroke axis can stay dynamic, the Python wheel `onnxruntime==1.28.0` equals the Android runtime for
  parity, and it avoids a second copy of LiteRT native libraries next to LiteRT-LM.
- **On-device LLM runtime: LiteRT-LM** through `flutter_edge_ai` + `flutter_edge_ai_litertlm`, the
  Flutter path Google's LiteRT-LM docs point to. Requires Android minSdk 30 and arm64-v8a.
- **Fine-tuning: Unsloth + TRL** (documented Gemma 4 E2B support, fits a free T4 with QLoRA).

## 7. Recognition (P2-P4)

**Rule-based recognizer** (`app/lib/recognize/heuristic_recognizer.dart`): each legend line is one rule
over per-stroke features (closedness, area ratio, straightness, y-turns, RDP corners), all relative to the
frame width so zoom does not matter. Key feature: enclosed area / bbox area is pi/4 for *any* ellipse and
~1 for a rectangle, an aspect-invariant circle-vs-box test. It is the fallback and the baseline.

**Learned recognizer** (`ml/s2a/recognizer/`, 1.98M parameters, 8 MB ONNX):
- *Why strokes, not pixels:* ink arrives already segmented, ordered and timed. A sequence of ~100 strokes
  is cheaper than a CNN on a megapixel canvas and keeps information an image loses (an outline is one fast
  closed stroke; letters are many small strokes close in time).
- *Per-stroke encoder:* 32 arc-length-resampled points (shape relative to the stroke's own box + direction)
  through a 1D CNN, plus 16 geometric/timing features. *Context:* 4-layer pre-norm transformer over strokes
  with 2D sinusoidal position (stroke centre/size) and drawing-order encodings: a stroke's meaning depends on
  its neighbours (text inside a box -> button; an X inside -> image).
- *Heads:* stroke class (frame/text/shape/arrow), element type per stroke (pooled per group), and a
  pairwise affinity q_i . k_j ("same element?"). The number of elements is unknown, so grouping is
  framed as pair classification + **average-linkage clustering** (resists chaining, unlike connected
  components). Element boxes are the union of grouped strokes: exact, so no box regression head.
- *Training:* AdamW + warmup/cosine, bf16 autocast, length-bucketed batches; model selection on typed
  element F1 of decoded val sketches (the reported metric, not the loss).
- *Runtime:* ONNX Runtime 1.28 (same version in Python and in the Android plugin). Features and decoder are
  Dart ports tested against Python fixtures; an in-app self-test compares on-device ORT outputs with PyTorch.

## 8. Data (P3)

- **RICO -> spec:** recursive **XY-cut** (classic document layout analysis) recovers nested rows/columns
  from component bounds; greedy row grouping flattened thumbnail+title+description into one row.
  A final `sanitize` pass makes every tree schema-valid. 42,313 of 66,261 screens kept.
- **Our own layout, not the app's pixels:** the sketcher lays out each spec with sampled sizes/gaps, so the
  sketch always matches its gold spec; whatever had to change (truncated labels, dropped overflow, a list
  drawn as 2 repeats instead of "xN") changes the gold too.
- **Legend-coverage augmentation:** RICO has *no* divider label and 115 bottom navs in 42k screens; we insert
  dividers, bottom navs, FABs, radio and switch rows (labels from the corpus) so every legend item is
  learnable. Recorded in configs/data.yaml and the data report.
- **Splits by app** (hash of the package name): no app in two splits, so layouts cannot leak.
- **Human-like noise:** correlated pen jitter (smoothed, not white noise), corner overshoot/rounding,
  multi-stroke and re-traced outlines, broken strokes, per-frame rotation/scale/shear, sloppy per-element
  offsets, shuffled drawing order, realistic timing; Hershey single-stroke fonts for text.

## 9. Layout model (P6)

- **Prompt format** (`prompt.py` / `prompt.dart`, shared fixtures): integer-percent coordinates per frame,
  reading order, short ids; arrows resolved geometrically to "element k -> screen n" before the model sees
  them (geometry is not the LLM's job). ~8 tokens per element.
- **Training inputs are noisy on purpose:** the trained recognizer's measured errors on val (per-type miss
  rate, type confusions, false positives, box jitter) are replayed on gold element lists, plus handwriting
  typos; 20% stay clean. Otherwise the model never learns to recover from real recognizer output.
  The rates (docs/results/recognizer_noise_val.json) are measured on *synthetic* val sketches, so they
  understate real-sketch errors; once Collect-mode data exists they are re-measured on the real fine-tuning
  split (`noise measure --pred` on it) and the SFT data rebuilt.
- **Local training** (`train_local.py`, 4 GB laptop GPU, Windows): QLoRA on Qwen3.5-0.8B with a plain PEFT
  loop. TRL's trainer needs Triton (Linux only); the loop also builds vocabulary logits only for the
  completion, in checkpointed chunks, which keeps 2k-token examples under 2 GB. Colab/Kaggle runs use the
  notebook (Unsloth + TRL) with identical data, LoRA settings and early-stopping rule.
- **Inference policy** (`llm_layout.dart`), identical for LAN and on-device: generate at T=0.3 -> validate
  -> repair (strip prose, close truncated JSON, drop unknown keys/types, one-option radio -> checkbox,
  drop dangling links) -> retry at T=0 (greedy) -> the pipeline falls back to the rule-based builder.
- **LAN server** only hosts the model; with llama.cpp the output is grammar-constrained to the spec's JSON
  Schema, so syntax errors and unknown node types cannot occur.
- **On-device:** fine-tuned model -> merged -> `litert-torch export_hf` -> `.litertlm`, run by LiteRT-LM via
  `flutter_edge_ai` (Android 11+, arm64). Not bundled in the APK (GBs); pushed once with adb.
- **Gemma 4 E4B instead of E2B (decided 2026-10-27).** The larger Gemma: 4B effective, 8.0B stored
  parameters (per-layer embeddings; Hugging Face API), Apache-2.0. It cannot be fine-tuned on the 4 GB
  laptop GPU, so the notebook runs QLoRA on a free Kaggle/Colab T4: batch 2 x accumulation 8 (halved
  automatically on out-of-memory), a checkpoint every 100 steps plus the early-stopping state, so a
  disconnect or Kaggle's 12-hour limit costs only the steps since the last checkpoint. Same 4,000
  examples, LoRA settings and early stopping as the Qwen run, scored on the same 300 test samples
  (`s2a.layout.import_run`). Running it: the q4_k_m GGUF is about 5 GB (per-layer embeddings stay at
  higher precision), more than the laptop's 4 GB GPU, so LAN mode splits layers between GPU and CPU
  (`--gpu-layers`); the stock E4B `.litertlm` is 3.0-3.7 GB (E2B: 2.0-2.6 GB), so on-device it needs a
  phone with about 8 GB of RAM. The large exports are built in /tmp (the merged 16-bit model is about
  16 GB) and only the final files are kept. Rules stay the default until real-sketch numbers say otherwise.
- **E4B generation runs one prompt at a time.** In the first Kaggle run, batched generation with left padding gave
  valid JSON for 13% of padded prompts against 89% of unpadded ones; Qwen, batched the same way, was unaffected.
  Slower, but correct. Evaluation has its own notebook (`layout_eval_e4b.ipynb`) because training did not need
  repeating; it checks its inputs first and saves each spec as it is generated, since the first run lost a whole
  test set by writing predictions only at the end.
- **Measured (2026-11-09), and what it means for the default.** On the same 255 synthetic test samples, E4B's raw
  outputs score tree similarity 0.835 against the rules' 0.819, a difference whose 95% bootstrap interval includes
  zero ([-0.007, +0.038]); Qwen's 0.807 is below. The models lose mostly through invalid outputs (scored 0). The
  app never shows those: it validates, repairs, retries and falls back to the rules. Measured that way (without
  repair and retry, so conservatively), LLM + rules beats rules alone: E4B +0.041 [+0.027, +0.056], Qwen +0.025
  [+0.009, +0.041]; similar with recognizer input. So the fallback policy is not just a safety net, it is what makes
  the LLM worth having. Rules stay the default for now: they lead on type F1, link F1 and labels, are always valid,
  run in under a millisecond against ~48 s per spec on a T4, and synthetic data favours them; real sketches and
  on-device latency decide. Comparison code: `s2a.layout.compare` (paired, same samples, fixed seed).

## 10. Collect mode (P5)

Participants draw one *part* of one element per step (outline, then label) and tap Next, so every stroke's
element and role are labelled exactly with no manual annotation. Records use the synthetic sample format.
Targets come from test-split apps. Real data is split **by participant** (frozen, ~40% held out), so the
real test set never shares a drawing style with fine-tuning data.

## 11. Photo input (P11)

Users can photograph a sketch drawn on paper; the app converts it on the device like a drawn one.

- **Photo -> strokes, not a second model family.** `lib/photo/vectorize.dart` turns the photo into
  pseudo-strokes: paper detection on an 8 px grid (Otsu on cell means, largest bright region, holes
  filled, shrunk one cell so the sheet's edge is never a line), Bradley-Roth adaptive threshold (15% and
  at least 16 grey levels below the local mean: survives uneven light and shadows), 3x3 majority
  smoothing, speck and blob removal, Zhang-Suen thinning, a skeleton graph (diagonals only where no
  orthogonal pixel connects, so staircases are not junctions), spur pruning (< 2 pen widths), strokes
  joined straight through junctions (< 45 degrees), Ramer-Douglas-Peucker, reading order with synthetic
  timing (time follows arc length; the pause before a stroke grows with pen travel). Everything
  downstream (recognizer, decoder, layout, export, canvas editing) is reused, and the user can erase stray
  strokes before converting.
- **One vectorizer for training and the device.** It is pure Dart; `tool/batch.dart vectorize`, compiled
  with `dart compile exe`, produces the photo model's training strokes from synthetic photos, so
  training and inference cannot drift (no Python port to keep in sync). ~100 ms per photo on the laptop.
- **Synthetic photos** (`ml/s2a/data/photo.py`, `configs/data.yaml: photo`): every synthetic sample is
  drawn as a photo of paper: pen width and darkness (ballpoint to marker to pencil), paper brightness,
  lighting ramp and vignette, soft shadow, rotation, perspective, a darker table around the sheet, blur,
  sensor noise, JPEG, and unlabelled stray marks. Phone outlines are always drawn for 2-3 screens; a single
  screen has one 60% of the time (otherwise the page is the screen).
- **Labels for pseudo-strokes** come from the original ink: each pseudo-stroke takes the element group
  under most of its points (vote by group, not by pen stroke: a 4-stroke box traced as one loop or a
  cursive word is still one element). Strokes mostly over blank paper are `noise`, an own group with
  type NONE. The decoder drops groups whose most likely type is NONE (on the pen-ink model this changes 1
  element in 1,000 test sketches) and, with no frame at all, makes the whole drawing one screen.
- **Photo model** = the ink model fine-tuned on the synthetic photos (`train --init`,
  `configs/recognizer_photo.yaml`), exported as `recognizer_photo.onnx`; same features and decoder, so the
  app runs it with the same code. Fallback chain for photos: photo model -> ink model -> rules.
- **Labels on photos come from OCR** only, never Digital Ink: pseudo-strokes have no real pen trajectory,
  and ML Kit text recognition (bundled Latin model, offline from the first launch) reads the pixels. The
  photo is decoded once (EXIF applied); the vectorizer and OCR read the same pixels, so OCR word boxes
  and strokes share one coordinate space. Words are assigned to the element whose handwriting strokes
  they overlap (at least half the word, area grown by a third of its height), in reading order. No
  Digital Ink fallback: it read pseudo-strokes poorly and dozens of concurrent native calls on them were a
  suspect in the first on-device crash.
- **Orientation:** image_picker keeps the camera's EXIF orientation tag without rotating pixels. The JPEG
  header gives the stored size and the tag; if a quarter turn is due but the decoded image still has the
  stored size, the app rotates it before anything reads it (`lib/photo/jpeg_orientation.dart`).
- **APK size:** the APK is arm64-only, as LiteRT-LM is: other ABIs are excluded at packaging (the Flutter
  Gradle plugin overrides `ndk.abiFilters`), otherwise the ONNX Runtime and ML Kit AARs add armeabi-v7a
  and x86_64 libraries. Measured: 202 MB -> 119 MB (incl. both recognizers and the OCR models).
- **Real-photo evaluation without annotation:** the Photo study page shows a target app (test split); the
  participant draws it on paper and photographs it; the target spec is the label. Device outputs are
  scored against it (structure and labels), and the laptop re-runs the same photos for model comparisons
  (`s2a.data.real_photos`).
- **Ruled notebook paper** (found in the first real photo, 2026-10-12: 478 strokes, mostly ruling, and a crash):
  before thinning, the paper's angle is found from the sharpest projection profile (+-10 degrees), each
  profile bin's coverage (ink along its length, thickness-independent) finds lines covering half the page,
  evenly spaced lines mean ruled paper, a grid fitted through them adds lines the drawing hides, each line
  is refined in 8 stretches (paper curves, perspective), and its pixels are removed except where a pen
  stroke crosses. On that photo: 11 lines removed, 333 -> 224 strokes, and the photo model then read the
  login screen correctly (image, two inputs, text, button). Plain paper is untouched (tested: evenly spaced
  dividers are not ruling). The photo model has not been trained on ruled-paper photos yet.
- **Not supported (documented):** squared (grid) paper, coloured paper, strong perspective (> ~10 degrees
  off top-down), drawings that touch the paper's edge.

- **Crash breadcrumbs** (`lib/diagnostics/run_log.dart`): every risky step (photo decode, vectorize, OCR,
  each pipeline stage, ONNX session and run, decoding) writes "start" to a log file, flushed, before it runs
  and "end" after. A native crash (ONNX Runtime, ML Kit, out of memory) gives Dart no error, but the next
  launch finds a step that never ended and says so; Settings > Diagnostics shares the log. Added after the
  first real-photo crash, on a phone without USB debugging. Its first catch: the app died inside
  `onnx run` (55 strokes, so not input size). A first guess (ONNX Runtime's KleidiAI Arm kernels) was
  wrong: the release APK crashes the same way on the x86_64 emulator, whose logcat names the cause,
  `JNI DETECTED ERROR ... java_class == null ... OrtSession.run`. R8, the release-build code shrinker,
  had renamed ONNX Runtime's Java classes, which its native code looks up by name; it also broke ML Kit
  text recognition (a NullPointerException in merged internal classes: the "text reading unavailable"
  seen on the phone). Debug builds do not shrink, so every earlier on-device test passed. Release builds
  now skip R8 (all three native SDKs cross JNI; the app's own Java code is tiny). If the runtime still
  crashes, the next launch switches to the rule-based recognizer automatically and says so. Lesson: test
  the release APK, not only `flutter run`; `scripts/build_apk.ps1 -Abi x86_64` builds one for the
  laptop's emulator.

- Hand-sketch conventions, found photographing real sketches (2026-10-12). (1) A list mark written just
  under an item, in the gap before the next row, counts like one beside it (the legend and synthetic data
  put it beside). Allowing any overlap with the gap stole marks centred between two text lines; only a
  mark wholly in the gap counts: 3 of 1000 synthetic test layouts change, tree similarity 0.8159 -> 0.8158.
  (2) A small "text" mark photo OCR found no word in is a drawn symbol, retyped as an icon; such symbols
  in the top corners of a screen with no app bar imply one (left: back, right: more), and a back icon
  listed first is drawn as the bar's leading button (an unlinked one pops the screen). Applied to every
  top-corner icon it cost 0.037 tree similarity: RICO-derived screens keep icon + title header rows in
  the body (229 of 1440 test screens), so it is limited to OCR-confirmed symbols. (3) Labels are tidied
  for hand lettering: box sides read as `|`/`[` at the ends dropped, capital-word misreads (`|`, `l`,
  `(` for I; `y`, `u`, ... in lower case) fixed, labels in capitals put in sentence case. Measured on two
  photos only: the Photo study is the real test.

## 11b. App UI (2026-10-13)

- Material 3 from one seed, ink blue `#3B5BDB`, with the fidelity scheme variant (the default variant muted
  it to grey-blue); light and dark themes. Component themes (lib/ui/theme.dart) set shapes once.
- Phone layout: Sketch / Preview / Code in a bottom navigation bar (thumb reach; the old top tabs could not
  be swiped anyway, since a swipe on the canvas is a stroke). Convert is a floating button on the Sketch
  view, shown only once there is ink. A badge marks a new preview after converting a drawing; photo
  import and samples open the preview directly (one step from input to app).
- First run: a welcome card on the empty canvas leads with the headline feature (take a photo / gallery),
  then drawing, a sample and the cheat sheet. The handwriting-pack prompt shows only while drawing (photos
  use OCR) and can be dismissed.
- Samples: their words are placeholder squiggles, so they carry their text (SketchBuilder.labels,
  KnownLabelsReader) and convert with the rule-based recognizer: the learned ink model, trained on
  handwriting, misreads these machine-drawn shapes (the Shop sample's cards came out as images).
- Preview in a phone mockup with a status bar in the generated app's colours; chips give screens, time
  and which stage fell back, if any. Code: file chips and an always-dark editor panel with line numbers.
- Dark theme on the canvas: the paper stays white; ink off the paper (arrows between screens) is drawn
  light. The cheat sheet's drawings sit on white tiles for the same reason.
- Launcher icon drawn by scripts/make_launcher_icon.py (adaptive, with a monochrome layer for themed
  icons); app label "Sketch2App".

## 12. Rejected alternatives (running list)

| Alternative | Why not |
|---|---|
| Generate Dart directly with the LLM | More tokens, unbounded failure modes, no on-device compiler to check it. Kept as an ablation. |
| rfw for the preview | See section 3. |
| Image-based recognizer (CNN on a rendered sketch) | Strokes carry order, timing and grouping for free and are tiny (section 7). Photos are turned into strokes too (section 11). |
| `GridView` for grids | Forces a fixed cell aspect ratio, so card content overflows; `GridOf` sizes rows to content. |
| Copying PNG launcher icons into exports | Binary files in an otherwise text-only template; a vector drawable works from API 21. |
| LiteRT (TFLite) for the recognizer | litert-torch export is Linux-only; ONNX exports on Windows, keeps a dynamic stroke axis, and avoids a second LiteRT runtime next to LiteRT-LM. |
| Box-regression head | Element boxes are exactly the union of the grouped strokes. |
| Connected components for grouping | One confident wrong edge merges two elements; average linkage does not chain. |
| Greedy row grouping for RICO | Flattened nested layouts; XY-cut recovers the hierarchy. |
| Using RICO pixel bounds for sketches | Sketch and simplified spec would disagree; our own layout keeps them consistent. |
| Training the LLM on clean element lists | The model would never see recognizer errors; measured noise is replayed instead. |
| Icon identity in the spec (search, cart...) | The legend has no way to draw which icon; gold uses generic `circle` (menu and fab excepted). |
| An image detector (YOLO-style) for photos | A second model family, data format and decoder; strokes reuse the recognizer, layout and canvas editing, and the vectorizer is deterministic and testable. Its cost (merged/split lines) is learned by training on the vectorizer's own output. |
| ML Kit Document Scanner for photos | Needs Google Play services (missing on many classroom boards) and its own UI flow; our paper detection plus adaptive threshold covers the top-down photo case. |
| Digital Ink for photo labels | Pseudo-strokes have no real trajectory; OCR on the pixels reads them instead (Digital Ink stays the fallback). |
| Contracting short skeleton bridges between two junctions (to keep lines straight through thick crossings) | Measured on 300 val photos with perfect grouping: arrows with both ends found 34.5% -> 27.9%, detection ceiling 0.904 -> 0.897; it also fuses junctions inside handwriting and between touching elements. |
| Tracing the outline of fused thick blobs (small words written with a thick pen) | Ceiling +0.0004: fused words usually touch other ink, so they are rarely a component of their own. |
| A Python port of the vectorizer for training data | Two implementations would drift; the app's Dart code is compiled once and called from the data pipeline. |
