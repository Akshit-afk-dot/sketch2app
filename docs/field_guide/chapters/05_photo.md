---
num: 5
part: Part C · Getting strokes in
title: Photo mode
lead: The headline feature: photograph a wireframe drawn on paper and get an app. A 1,066-line pure-Dart vectorizer turns pixels into pseudo-strokes, a copy of the recognizer is fine-tuned on exactly its output, and OCR reads the words.
---

## The idea

Most people sketch on paper, not on a tablet. Photo mode lets you take a picture (or pick one from the gallery) and converts it **on the device, offline**, through the same pipeline as drawn ink. The trick is a single design decision: **do not build a second recognizer for images; convert the image into strokes**, so everything downstream (recognizer, layout, preview, export, canvas editing) is reused.

![Real photo mode on the author's own sketch: (a) the photo, (b) the strokes the vectorizer extracted on the phone, (c) the generated interactive app.](../figures/photo_to_app_example.png){w=96% photo}

:::why Why vectorize instead of training an image detector
- **One recognizer, one decoder, one layout stage.** A detector (a YOLO-style model) would be a second model family with its own data format, training loop and decoder; the strokes pipeline already exists and is tested.
- **The user can fix it.** The extracted strokes appear over the faded photo, editable. Erase a stray mark with the eraser, then convert. You cannot erase a box inside a neural network.
- **Deterministic and testable.** The vectorizer is classical image processing: the same photo always gives the same strokes, and each step has unit tests.
- **The cost is acknowledged, then trained away.** Strokes extracted from a photo lose their real drawing order and timing, and lines that touch can merge or split. So the recognizer is **fine-tuned on exactly the vectorizer's output**, which teaches it the vectorizer's quirks (below).
:::

## The vectorizer, step by step

`app/lib/photo/vectorize.dart` (1,066 lines) is **pure Dart and deterministic**, which is a requirement, not a nicety: the *same code* runs in the app and (compiled to a command-line program) in the data pipeline that makes the photo model's training data. There is no Python copy to drift out of sync.

![The vectorizer pipeline. Every box is classical image processing; nothing here is learned.](figures/fig_vectorizer.svg){w=100%}

| # | Step | What it does | The detail that matters |
|---|---|---|---|
| 1 | **Decode and grayscale** | the platform codec decodes (EXIF orientation applied), then Rec. 601 luma gives one grey channel | the photo is decoded **once**; the vectorizer and OCR read the *same pixels* so their coordinates agree |
| 2 | **Downscale** | area-average resize so the **long side is at most 1280 px**, never upscaling | done in Dart, not by the decoder, so laptop tools and the phone resize identically; 1280 px keeps ~3 px pen lines and ~15 px handwriting legible on a 3-screen page |
| 3 | **Paper detection** | on a coarse **8 × 8 px grid**: Otsu's threshold on cell means, take the **largest bright region**, fill holes, then **shrink by one cell** | shrinking means the sheet's own edge is never mistaken for a drawn line; if bright and dark cells are not clearly different, the whole photo is treated as paper |
| 4 | **Adaptive threshold** (Bradley–Roth) | a pixel is ink if it is darker than its **local mean by 15% and by at least 16 grey levels**, in a window of ~1/24 of the long side, inside the paper | survives uneven light and soft shadows; the absolute floor of 16 levels stops paper grain and JPEG noise from becoming specks |
| 5 | **Smooth and clean** | 3 × 3 **majority vote**, then remove **specks** (tiny components; an i-dot is 12–20 px) and **blobs** (large and mostly filled: shadows, stains, a hand at the edge) | the majority vote fills pinholes in pen lines and removes single-pixel noise that would otherwise become skeleton spurs |
| 6 | **Ruled-paper removal** | detects and erases notebook lines before thinning (next section) | without it a lined page yields hundreds of strokes that merge with the drawing |
| 7 | **Thinning** (Zhang–Suen) | peels the ink mask down to a **1-pixel-wide skeleton** | the image border counts as background |
| 8 | **Skeleton graph** | pixels become a graph: 4-neighbours, plus diagonals **only where no orthogonal pixel already connects the pair** (else staircases look like junctions); pixels of degree ≠ 2 are nodes; touching junction pixels merge into one node at their centroid | closed loops have no node at all and are handled separately |
| 9 | **Spur pruning** | short branches from a junction to a free end are thinning artefacts of thick pens; prune those **shorter than one pen width** | pruning up to *two* widths cut real arrowhead barbs; moving to one width raised arrows with both ends found from 30% to 38% on validation photos |
| 10 | **Join through junctions** | at a junction, pair edges that continue **straight through** (deviation < 45°); a node left with exactly two edges always joins | this is what turns a plus-shaped skeleton into two long strokes instead of four stubs |
| 11 | **Simplify** | Ramer–Douglas–Peucker | strokes become a handful of points instead of hundreds |
| 12 | **Order and time** | **reading order** (bands of 3% of the image height, then left to right), with **synthetic timestamps**: time inside a stroke follows arc length, and the pause before a stroke grows with the pen's travel from the previous one | nearby strokes (letters of a word) stay close in time, imitating how people actually write |

The result (`VectorizeResult`) holds the ink strokes, the detected paper box, an estimated **pen width** (ink area ÷ skeleton length), the time each step took (shown in the debug overlay), and the number of ruled lines removed. On the laptop the whole thing takes about **100 ms per photo**; on the emulator the full photo-to-preview trip took about 1.5 s. On-device latency on a real phone is still **pending**.

:::tip Intuition: what thinning and tracing do
Imagine tracing a thick marker line with a very fine pencil down its exact middle. Thinning does that for every line at once, leaving a 1-pixel "spine". The skeleton graph then notices where spines cross or end (nodes) and walks along each spine (edges). Joining straight through crossings gives you what a person would call "one stroke", rather than a plus sign cut into four pieces.
:::

## Ruled paper

The first real photo the author took was on **notebook paper**: the ruled lines became **478 strokes**, most of them ruling, and the app crashed. The fix is a small algorithm of its own (`_removeRuledLines`), run **before thinning**:

1. **Find the paper's angle.** Search ±10° in 0.5° steps for the rotation whose **projection profile** (ink summed along rows) is sharpest. Ruling makes sharp peaks.
2. **Measure each line's coverage.** For each profile bin, how much of its length has ink within 2 bins; this is independent of line thickness and blur.
3. **Decide it is ruled paper.** At least a minimum number of thin lines, each covering **half the page width**, **evenly spaced** (gaps of 1–3 spacings, within 20%).
4. **Fit a grid** through those lines, which adds lines the drawing partly hides (≥ 20% coverage where the drawing crosses the page).
5. **Refine each line** in 8 stretches along its length, because paper curves and perspective make lines slightly bent and not quite parallel.
6. **Erase line pixels except where a pen stroke crosses** (the ink is taller there than the line), so the drawing stays connected. Leftover fragments lying entirely on a ruled line are removed too.

On that first photo: **11 lines removed, 333 → 224 strokes**, and the photo model then read the login screen correctly. Plain paper is untouched (a test checks that evenly spaced *dividers* are not mistaken for ruling). Squared (grid) paper is *not* supported. The photo model has not been trained on ruled-paper photos; ruling is removed by rules alone.

## Orientation: a bug that only phones have

`image_picker` returns the camera's **EXIF orientation tag** without rotating the pixels. Some decoders apply the tag, some do not. The app reads the JPEG header itself (`lib/photo/jpeg_orientation.dart`) to learn the stored size and the tag. **If a quarter-turn is due and the decoded image still has the stored size, the decoder ignored the tag, and the app rotates the image** before the vectorizer, OCR or canvas see it. Without this guard a portrait photo can arrive sideways and everything downstream silently fails.

## Training a recognizer for pseudo-strokes

A recognizer trained on pen ink does badly on vectorized photos, as the numbers show (**typed F1: rules 0.179, ink model zero-shot 0.311**). Pseudo-strokes differ from pen strokes: order and timing are invented, a box traced as one loop may be one stroke instead of four, two touching lines may merge, a long line may be cut in two. So the **photo model** is the ink model **fine-tuned on synthetic photos**:

1. Every synthetic sketch is rendered **as a photo of paper** (`ml/s2a/data/photo.py`): pen width and darkness (ballpoint to marker to pencil), paper brightness, a lighting gradient and vignette, a soft shadow, rotation (±7°), perspective, a darker table around the sheet, blur, sensor noise, JPEG compression (quality 55–95), and a few **stray marks** that belong to no element.
2. The photo goes through **the app's own vectorizer**, compiled with `dart compile exe` and called from the data pipeline (~100 ms per photo).
3. Each pseudo-stroke is **labelled by a vote**: it takes the element group under most of its points. Voting is by *group*, not by pen stroke: a four-stroke box traced as one loop, or a cursive word, is still one element. Strokes mostly over blank paper are **`noise`**, a group of their own with element type NONE.
4. Fine-tuning (`train --init`, `configs/recognizer_photo.yaml`): 20 epochs at learning rate 6e-4 (the same rate as from-scratch; 8 epochs at 3e-4 gave a validation typed F1 of 0.698 and 20 at 6e-4 gave 0.747), on **23,893 photos** (val 999, test 995).
5. The decoder **drops groups whose most likely type is NONE**. On the pen-ink model this changes 1 element in 1,000 test sketches; for photos it removes stray marks.

:::num Numbers: what moved the photo model (all measured on validation photos)
- Label vote **by element group**, not by pen stroke: pseudo-strokes wrongly labelled noise **7% → 0.1%**.
- **Stray marks as a learnable noise class**: the model learns to ignore specks instead of inventing elements.
- **Arrow ends** from the farthest pair of points: arrows correct with perfect grouping **2.5% → 31%**; spurs pruned only up to one pen width **→ 38%**.
- **20 epochs at lr 6e-4**: validation typed F1 **0.698 → 0.747**.
- **24k instead of 12k photos**: validation **0.747 → 0.772**, test **0.751 → 0.773**.
:::

| Method (synthetic photos, 995 test) | Any-type F1 | Typed P | Typed R | **Typed F1** | Stroke acc. |
|---|---:|---:|---:|---:|---:|
| Rule-based recognizer | 0.329 | 0.152 | 0.218 | **0.179** | 0.533 |
| Ink model, zero-shot | 0.477 | 0.342 | 0.285 | **0.311** | 0.774 |
| **Photo model** (ink model fine-tuned on photos) | 0.792 | 0.838 | 0.718 | **0.773** | 0.975 |

The best detection score (F1) achievable from this vectorizer's strokes, even with *perfect* grouping, is about **0.90** (the "detection ceiling", measured on validation photos), so the vectorizer itself loses roughly a tenth, and the photo model leaves most of the remaining gap. Between 4.1% and 4.4% of elements have **no strokes at all** after vectorizing (tiny things that vanish).

## Reading labels from a photo: OCR, never Digital Ink

Labels in a photo are read by **ML Kit Text Recognition (OCR)** with its bundled Latin model, once per photo, on the pixels. **Digital Ink is not used**: it needs real pen trajectories, and a pseudo-stroke has none (letters merge, order and time are made up). Digital Ink on pseudo-strokes read poorly, and dozens of concurrent native calls on them were a suspect in the first on-device crash, so there is no fallback to it.

How OCR words become element labels (`photo_text.dart`):

- Each OCR word has a box in the vectorizer's coordinates (the same decoded pixels).
- An element's label is the set of words that lie **mostly (≥ 50% of the word's area) inside the element's handwriting strokes' box, grown by a third of its height** (OCR boxes and skeleton boxes differ by about a pen width).
- The words are grouped into lines (vertical centres within half the median word height) and joined in reading order.
- If an element has no separate handwriting strokes (a label fused into its outline), the element's whole box is used.
- An element no word matches keeps no label; the layout stage then writes a generic one (`Button`, `Input`…).

## What photo mode does not support, and what real photos taught

**Not supported** (and documented): squared (grid) paper, coloured paper, strong perspective (more than about 10° off top-down), drawings that touch the paper's edge.

Two real photos from the author's phone drove fixes, all verified on the emulator with the release APK:

| Photo | What went wrong | What fixed it |
|---|---|---|
| Login sketch on **ruled** paper | 478 strokes, crash | ruled-line removal; crash breadcrumbs (chapter 15) |
| Same photo | inputs came out multi-line | the multi-line rule fired on 82% of synthetic inputs; threshold raised from 0.15 to 0.3 of the frame width |
| Same photo | `EMA\|L` read for EMAIL | label tidying (chapter 6) |
| **"BUY NOW" card ×3, "SALE!" button, back arrow** | came out as "Text", one card, "Isale!" | a list mark written *under* an item now counts; drawn symbols in the top corners imply an app bar with a back button; box sides and same-shape lower-case letters fixed in OCR labels |

The three dots ("more") on the second photo are still lost: the photo model classes tiny dots as stray marks. This is a known weakness, not a surprise.

## Two ideas that were measured and rejected

Both are recorded in `DESIGN.md` because "did you try…?" is a natural question.

- **Contracting short skeleton bridges** between two junctions (to keep lines straight through thick crossings): with perfect grouping on 300 validation photos it *lowered* arrows with both ends found from 34.5% to 27.9% and the detection ceiling from 0.904 to 0.897; it also fuses junctions inside handwriting and between touching elements.
- **Tracing the outline of fused thick blobs** (small words written with a thick pen): the ceiling moved by +0.0004, because fused words usually touch other ink, so they are rarely a component of their own.

:::viva Viva
**How do you get labels for strokes extracted from a photo?** From synthetic photos: each is rendered from a sketch whose strokes are all labelled, run through the app's own vectorizer, and every pseudo-stroke takes the label of the element group under most of its points. Voting by group handles merged and split strokes; strokes mostly over blank paper are labelled noise and later dropped.

**Why is the vectorizer in Dart and not Python?** Because it must behave identically when making training data and on the device. A Python copy would drift. The pipeline instead calls the app's own Dart code compiled into one executable.

**How do you know photo mode works on real paper?** The **Photo study** (chapter 15): a participant draws a target app on paper and photographs it; the target spec is the label, so nobody draws boxes by hand. This is **pending (needs people)**; the numbers so far are on synthetic photos and two real ones.
:::

:::remember Remember
- Photo → **12-step classical vectorizer** → pseudo-strokes → the *same* pipeline as ink. **One recognizer, no image detector.**
- The vectorizer is **pure Dart**: identical in the app and in the training-data tool, ~100 ms per photo on the laptop.
- The photo model is the ink model **fine-tuned on 24k synthetic photos**: typed F1 **0.311 → 0.773** (rules 0.179).
- Pseudo-strokes are labelled by **a vote per element group**; stray marks are a trained **noise** class.
- Photo labels come from **OCR**, never Digital Ink. Ruled paper is removed by rules; squared paper is not supported.
- Real-world numbers are **pending the Photo study**.
:::
