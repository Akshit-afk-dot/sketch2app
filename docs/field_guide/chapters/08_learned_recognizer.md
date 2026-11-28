---
num: 8
part: Part D · Recognizing elements
title: The learned recognizer
lead: The project's own model: a 1.98-million-parameter transformer over strokes. Its inputs, every layer, the three heads, the loss, the clustering that turns pairwise scores into elements, the training recipe, the export, and why each choice was made.
---

## What it must do

Given a sketch as a **set of strokes**, produce, for every stroke, *what kind of mark it is* (frame, text, shape or arrow), *which other strokes it belongs with*, and, per group, *which of the 18 element types it forms*. The number of elements is **not known in advance**, and the same rectangle means a button, an input or an image depending on what is drawn in and around it.

![The recognizer. Each stroke is encoded on its own, a transformer lets every stroke look at every other, and three heads read the result. Grouping is done afterwards by clustering the pairwise affinities.](figures/fig_recognizer.svg){w=100%}

## Step 1: turn each stroke into numbers (`features.py`)

Every stroke becomes two arrays. The file's docstring calls it "the recognizer's exact input contract, mirrored in `app/lib/recognize/features.dart`".

**`shape`: shape of the stroke itself, 32 × 4.**
1. **Resample** the polyline to exactly **32 points equally spaced along its arc length** (plain linear interpolation). Drawing speed disappears: a fast and a slow rectangle give the same 32 points.
2. Express the points **relative to the stroke's own box**: centre at 0, scaled so the longer side runs −1 to 1, *keeping aspect ratio*. Shape is now independent of where and how big the stroke was drawn.
3. Add the **unit direction** (dx, dy) between consecutive points. Four channels per point: x, y, dx, dy.

**`geom`: where and how, 16 numbers** (all positions in *sample units*, chapter 4):

| # | Feature | # | Feature |
|---|---|---|---|
| 1–2 | centre x, centre y | 9 | log(1 + duration / 100 ms) |
| 3–4 | width, height | 10 | log(1 + pause since the previous stroke / 100 ms) |
| 5 | log(1 + 10 × path length) | 11 | minutes since the first stroke |
| 6 | **closedness** (end gap ÷ diagonal; 0 = closed) | 12–13 | start point (x, y) |
| 7 | **straightness** (end gap ÷ length; 1 = line) | 14–15 | end point (x, y) |
| 8 | log(1 + number of points) / 6 | 16 | log aspect ratio (w ÷ h) / 4 |

Timing features (9, 10, 11) and the stroke's position in drawing order are why *pen ink* carries more information than a photo: letters are quick and close in time; an outline is one fast closed stroke; people finish one element before starting the next.

## Step 2: the per-stroke encoder

```text
shape (S, 32, 4) ──► Conv1d(4→64, k5)  ─ GELU
                     Conv1d(64→96, k5, stride 2) ─ GELU
                     Conv1d(96→128, k3, stride 2) ─ GELU
                     mean-pool ⊕ max-pool over the 8 remaining positions ──► 256
geom  (S, 16) ─────► Linear(16→64) ─ GELU ─ Linear(64→64) ──────────────► 64
concat(256 + 64) ──► Linear ──► d_model = 192          (one 192-d vector per stroke)
```

A **1-D convolution** slides small learned filters along the stroke's 32 points, so it recognizes local patterns (a corner, a straight run, a curve) wherever they occur along the stroke. Pooling by both **mean and max** gives it a summary of "how much of this pattern" and "is it present at all". The geometry MLP adds the numbers a convolution on normalised shape cannot see (size, position, timing).

## Step 3: let strokes look at each other

The 192-d stroke vectors are given **position information**, then fed to a **4-layer transformer encoder**.

- **Position (what and when).** The stroke's centre x, centre y, width, height (each a 32-d *sinusoidal embedding*, max period 8) and its **drawing-order index** (32-d sinusoid, max period 512) are concatenated (160 numbers), projected to 192 and **added** to the stroke vector. Sinusoids are used because positions are continuous numbers in sample units, not integer slots, and they work for any canvas size.
- **Transformer encoder.** 4 layers, **6 attention heads** (32 dimensions each), feed-forward width **768**, **GELU**, dropout 0.1, **pre-norm** (LayerNorm *before* each sub-layer, which trains more stably in small models), followed by a final LayerNorm. Padding strokes are masked out in training batches.

:::tip Intuition: why attention
A rectangle on its own is ambiguous. In self-attention each stroke produces a *query* ("what am I looking for?") and every stroke offers a *key* ("this is what I am"); strokes whose keys match the query are blended into its new representation. A rectangle can therefore "notice" that text strokes sit inside it (button), that an **X** crosses it (image), or that a label sits just above it (input), and the stroke's output vector now encodes that context. This is exactly the context the rule-based recognizer approximated with fixed thresholds.
:::

## Step 4: three heads

| Head | Output | Trained to predict |
|---|---|---|
| **Stroke class** | 4 logits per stroke | `frame`, `text`, `shape` or `arrow`: what the mark is *for* |
| **Element type** | 19 logits per stroke | the 18 element types **plus NONE** (frame and arrow strokes, and photo noise, have no type) |
| **Affinity** | an S × S matrix | "do strokes *i* and *j* belong to the **same** element/frame/arrow?" |

The affinity head projects each stroke to a **query** and a **key** (64-d each), then `affinity = (Q·Kᵀ) / √64`, **symmetrised** as `(A + Aᵀ)/2` because "same group" has no direction.

:::why Why pairwise affinity, and no box head
- **Unknown number of elements.** A classifier needs a fixed set of classes; "element number 7" is not a class. Asking "are these two strokes together?" works for any number of elements, and a clustering step turns the answers into groups.
- **No box regression.** An element's box is *exactly the union of its strokes*, which we have once they are grouped. A regression head would only add error.
:::

## Step 5: the loss

```text
loss = 1.0 · CE(stroke class) + 1.0 · CE(element type) + 2.0 · BCE(affinity, pos_weight = 5)
```

- **CE** = cross-entropy for the two classification heads (ignoring padding).
- **BCE** = binary cross-entropy on all *pairs* of real strokes (excluding a stroke with itself), with target 1 when the two strokes share a group.
- **`pos_weight 5`**: same-group pairs are only a few percent of all pairs, so without a boost the model could be right 97% of the time by always saying "different". Weighting positives ×5 balances that.
- **Weight 2 on affinity**: a grouping mistake (merging two buttons, splitting one) ruins an element, so it is the term the project cares most about.

## Step 6: from pairwise scores to elements (`decode.py`)

The decoder turns the three outputs into an `elements.v1` document.

**Grouping = average-linkage agglomerative clustering.** Start with each stroke as its own cluster; repeatedly merge the two clusters whose **average pairwise affinity is highest**, as long as that average exceeds the **0.5** threshold; stop otherwise.

```text
clusters = [[i] for i in range(n)]
while True:
    i, j = pair of live clusters with the highest AVERAGE sigmoid(affinity) between them
    if average(i, j) <= 0.5: break
    merge j into i
```

![Why average linkage and not "connected components". One confidently wrong pair (red) links two true elements. Connected components follows that single edge and glues them together; average linkage asks whether the clusters agree on average, and refuses.](figures/fig_clustering.svg){w=92%}

The cost is O(S³) for S strokes in this implementation (S is typically around a hundred), which is negligible next to everything else.

For each resulting group the decoder then:

1. **Group kind:** sum the class probabilities of its strokes, take the argmax → `frame` (becomes a screen frame), `arrow`, or else an *element*.
2. **Element type:** sum the type probabilities over the group's strokes; if the best is **NONE**, drop the group (it is noise: stray marks in photos). NONE is otherwise removed from the choice, so an element always gets a real type.
3. **Box:** the union of the group's strokes' boxes.
4. **Frame membership:** the first frame containing the box's centre.
5. **`text_strokes`:** the group's strokes whose own class is `text`: these are the strokes ML Kit will read.
6. **Score:** the mean over strokes of the maximum type probability.
7. **Arrows:** tail and head are *the two ink points farthest apart*; the head is the end with **more stroke ends within a fifth of the arrow's length** (the arrowhead's barbs). This replaced "longest stroke is the shaft", which breaks when a photographed shaft is cut into pieces where it crosses other lines.
8. **No frame at all** (a photo of one screen drawn without an outline): the whole drawing becomes one screen.

:::gotcha The decoder is written twice
The decoder exists in Python (`decode.py`, the reference) and Dart (`decode.dart`, the one on the phone), with the *same loop order and tie-breaks* ("Mirrored exactly in decode.dart"). Test fixtures hold the ink, the Python features, the model logits and the decoded elements, and the Dart tests check feature and decoder parity against them. A recognizer is only as good as its weakest port.
:::

## Training recipe (`configs/recognizer.yaml`)

| Setting | Value | Why |
|---|---|---|
| Parameters | **1.98 M** (d_model 192, 4 layers, 6 heads, FFN 768) | small enough for a phone and a 4 GB laptop GPU; large enough to learn the legend's contexts |
| Optimiser | **AdamW**, lr **6e-4**, weight decay 0.05 | AdamW decouples weight decay from the adaptive step |
| Schedule | linear **warmup 500 steps**, then **cosine** to zero | warmup protects early training; cosine decay settles into a minimum |
| Batch | **32** sketches, **length-bucketed** | sketches with similar stroke counts share a batch, so little padding is wasted |
| Precision | **bf16 autocast** (fp16 + gradient scaler if bf16 is unsupported) | faster, half the memory |
| Gradient clipping | 1.0 | guards against rare exploding steps |
| Epochs | **12** (about 220 s each; **44 min total** on the RTX 3050 Ti) | |
| Longest sketch in training | 512 strokes | longer ones are skipped in training; inference handles any length |
| Seed | 1234 | every run writes its config next to its checkpoint |

**Model selection uses the metric we report, not the loss.** After each epoch, 1,000 validation sketches are *decoded* and scored for typed element F1; the best epoch is kept. (Loss can improve while the metric that matters does not.)

![Validation typed F1 after each epoch of the ink recognizer (from runs/recognizer/v1/history.json).](figures/chart_training_curve.svg){w=78%}

## Results

| Method (synthetic test, 1,000 sketches) | Any-type F1 | Typed P | Typed R | **Typed F1** | Stroke acc. |
|---|---:|---:|---:|---:|---:|
| Rule-based | 0.663 | 0.424 | 0.572 | **0.487** | 0.850 |
| **Learned (ships in the app)** | **0.983** | 0.986 | 0.973 | **0.980** | 1.000 |

The best validation typed F1 was 0.984. **Per type** the learned model is above 98% for everything except one class: **`card` 87.4%**, the genuinely ambiguous one (a rectangle containing other elements, which may or may not be one card). `input` 98.7%, `bottomnav` 98.8%, `divider` 99.3%. The effect of context is visible in the contrast with the rules: `button` 39.8% → 99.7%, `listmark` 0.0% → 99.4%.

:::num What the numbers do and do not say
They are on **synthetic** sketches from apps never seen in training (split by app). They show the model learned the legend and generalises across apps; they do **not** yet show it generalises to real people's drawings. The real-sketch rows in `docs/results.md` are **pending** (needs the Collect study). A natural extra ablation, "same model without the transformer context", was not run; the per-type contrast with the rules is the indirect evidence.
:::

## Export and runtime

| Decision | Detail |
|---|---|
| **Format** | **ONNX**, `opset 18`; inputs `shape (1,S,32,4)`, `geom (1,S,16)`; outputs `cls`, `type`, `affinity`; **batch of one, dynamic stroke axis, no mask input** (every stroke is real) |
| **Runtime** | **ONNX Runtime 1.28.0** via `flutter_onnxruntime` 1.9.0 (the Android plugin ships ORT 1.28.0, and the Python wheel `onnxruntime==1.28.0` is the *same version*, so the parity test compares like with like) |
| **Size** | **8.05 MB** (the app bundles two: ink and photo) |
| **Latency** | ONNX session ≈ **14.2 ms** per sketch (laptop CPU, median); the whole recognizer step in the evaluation harness (features + model + decode) **52.3 ms**; on-device latency is **pending** |

:::why Why ONNX Runtime and not LiteRT (TFLite)
LiteRT's PyTorch converter (`litert-torch`) is **Linux-only**, while the project is developed on Windows. ONNX exports and is tested natively on the laptop, keeps a **dynamic stroke axis** without padding tricks, and avoids shipping a *second* copy of the LiteRT native libraries next to LiteRT-LM (which runs the language model).
:::

**Three independent parity checks** prove the phone runs the same model as the Python training code:

1. PyTorch vs ONNX Runtime outputs: max |difference| **9.9 × 10⁻⁵** (ink model), **5.7 × 10⁻⁵** (photo model).
2. Python vs Dart features and decoder on saved fixtures (`app/test/recognizer_parity_test.dart`).
3. An **in-app self-test** (Settings → Recognizer self-test) runs a bundled fixture through ONNX Runtime *on the device* and reports its difference from PyTorch.

## The photo model, in one paragraph

Same architecture, same features, same decoder, same ONNX shape; the weights are the ink model **fine-tuned on pseudo-strokes from 23,893 synthetic photos** (chapter 5). The app tries *photo model → ink model → rules*. Typed F1 on synthetic photos: **0.773** (ink model zero-shot 0.311, rules 0.179).

:::viva Viva
**Why a transformer over strokes?** A stroke's meaning depends on its neighbours (a rectangle is a button if text is inside, an image if an X is inside). Self-attention lets every stroke attend to every other, so context is learned instead of hard-coded.

**How can you group strokes when you don't know how many elements there are?** Predict, for every pair of strokes, whether they belong together; cluster the pairs with average linkage at threshold 0.5. Average linkage resists chaining: one wrong confident pair cannot glue two elements together, which connected components would.

**Why no bounding-box head?** An element's box is the union of its strokes, which we have once grouped.

**Why is typed F1 the model-selection metric rather than the loss?** It is the quantity we report; loss and F1 can disagree.

**How do you know the phone gives the same answer as Python?** Three checks: PyTorch vs ORT outputs (max diff 9.9e-5), Python vs Dart features and decoder on fixtures, and the in-app self-test.
:::

:::remember Remember
- **Input:** per stroke, 32 resampled points (shape, direction) + 16 geometry/timing numbers.
- **Model:** 1-D CNN per stroke → +position/order → **4-layer pre-norm transformer** (d 192, 6 heads) → three heads: **class (4), type (18 + NONE), pairwise affinity**.
- **Loss:** CE + CE + 2 × BCE(pos_weight 5). **Grouping:** average-linkage at 0.5. **Box = union of strokes.**
- **Trained in 44 min** (12 epochs, AdamW 6e-4, bf16); picked by **validation typed F1**.
- **1.98 M params, 8.05 MB ONNX**, ORT 1.28.0; typed F1 **0.980** vs **0.487** (rules); weakest class **card 0.874**.
- Photo model = the same network **fine-tuned on pseudo-strokes**: 0.311 → **0.773**.
:::
