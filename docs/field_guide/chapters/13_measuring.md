---
num: 13
part: Part G · Measuring
title: Measuring honestly
lead: Every metric in the project, defined, worked through on a small example (computed by the project's own metric code), plus the protocol choices that make the numbers fair: same samples, same code, splits by app, and a hard rule against estimating.
---

## The rules of the game

1. **Numbers come only from scripts.** `docs/results.md` is *generated* by `python -m s2a.results` from JSON files that evaluation scripts wrote (`docs/results/*.json`). Nothing in it is typed by hand. Anything not run is marked **pending**.
2. **Same code for everyone.** The learned recognizer and the rule-based baseline are scored by the same `metrics.py`. The LLM and the rule-based layout are scored by the same `layout/metrics.py` on the **same 300 samples**; the rule-based builder is additionally reported on exactly those 300 ("on the LLM rows' samples") so no row compares different data.
3. **Test sets are untouched.** Splits are by app; model selection uses *validation* data; real sketches are split by participant.
4. **Two input conditions for the layout stage.** *Gold* element lists measure the layout stage in isolation (perfect recognition); *recognizer output* includes recognition errors, so it measures what a user would actually get (handwriting is assumed correct in this condition: labels are copied from matched gold elements; ML Kit's real accuracy is measured on the device).

## Metrics for the recognizer

### IoU and matching

A predicted element **matches** a gold element if their boxes overlap enough. The overlap measure is **Intersection over Union**:

```text
IoU = area(A ∩ B) / area(A ∪ B)           (0 = disjoint, 1 = identical)
```

Example: gold box 100 × 50 at the origin; predicted box the same size shifted by (10, 5). The intersection is 90 × 45 = 4,050; the union is 5,000 + 5,000 − 4,050 = 5,950; IoU = 0.68. A match needs **IoU ≥ 0.5**. Matching is **greedy, highest IoU first**, one-to-one. Boxes are padded by 2 px before IoU, so zero-height lines (dividers) can still match.

### Precision, recall, F1

For a set of predictions against gold:

- **Precision** = true positives ÷ predicted elements: *of what we found, how much was right?*
- **Recall** = true positives ÷ gold elements: *of what was there, how much did we find?*
- **F1** = 2PR / (P + R): their harmonic mean, which is low if either is low.

| Variant | A true positive needs… | Tells you |
|---|---|---|
| **Any-type F1** | IoU ≥ 0.5 only | "found the thing" (grouping and boxes) |
| **Typed F1** | IoU ≥ 0.5 **and** the right type | "found it *and* named it right": the headline number |
| **Stroke accuracy** | the right class (frame/text/shape/arrow) per stroke | the first head's accuracy |

Worked: 5 gold elements, 4 predicted, 3 matched with the right type: P = 3/4 = 0.75, R = 3/5 = 0.60, F1 = 2·0.75·0.60 / 1.35 = **0.667**.

A **per-type confusion matrix** over IoU-matched pairs shows *which* types get confused (it is where the per-type accuracies in chapters 7 and 8 come from).

## Metrics for the layout stage

All of them compare the predicted spec to the gold spec (`layout/metrics.py`); an **invalid output scores 0 on everything except `json_valid`**.

| Metric | Definition |
|---|---|
| **JSON valid** | the output parses as a JSON object (tolerating surrounding prose or a code fence) |
| **Schema valid** | it also passes the full validator (schema + semantic rules) |
| **Tree similarity** | `1 − TED / max(|T_pred|, |T_gold|)` using APTED tree edit distance on a *structural* tree (below) |
| **Type F1** | F1 between the multisets of **leaf element types** (`text:h1`, `input`, `btn:primary`, `icon:circle`, `appbar`, …) |
| **Link F1** | F1 between multisets of navigation links `(source kind, source label, target screen index)`; **only for samples whose gold spec has links** (otherwise undefined, excluded from the mean, with the count reported) |
| **Label accuracy** | the share of gold text labels that appear verbatim among the predicted labels |
| **Screens correct** | the number of screens matches |
| **ms / sample** | wall time of the layout stage |

### Tree edit distance, and why it is the right tool

A spec is a tree. The **tree edit distance (TED)** is the *minimum number of node insertions, deletions and relabellings* needed to turn one tree into the other (unit cost each). It rewards getting most of the structure right instead of being all-or-nothing like exact match. The project uses **APTED** (All Path Tree Edit Distance), an efficient exact algorithm, via the `apted` package.

The metric tree is built so that it measures **layout**: node labels are types (`text` with its style, `btn` with its variant, `icon` with its name), screens contain `appbar` (with its icons), `body`, `bottomnav` (with one node per item) and `fab`. Strings (labels) are **not** in the tree; they are scored separately by label accuracy.

![A worked tree-similarity example, computed by the project's own code. The predicted spec forgot the second input and wrote the title as body text instead of h1.](figures/fig_tree_edit.svg){w=96%}

Here the gold tree has 9 nodes and the prediction 8. Two edits (relabel `text:h1` → `text:body`, delete one `input`) give TED = 2 and tree similarity `1 − 2/9 =` **0.778**. For the same pair, type F1 is 0.667 (3 shared leaf types of 4 predicted / 5 gold), label accuracy 0.833 (5 of the 6 gold labels appear), and screens-correct is 1.

:::gotcha Links live outside the tree
Navigation links (`go`) are **not** nodes, so they do not affect tree similarity. A prediction that is structurally perfect but forgot every link scores **tree similarity 1.0, link F1 0.0**. That is why link F1 is reported separately, and why, in the results, the recognizer-input condition costs only 0.015 of tree similarity but 0.247 of link F1.
:::

## Same samples, paired, with intervals

Two methods can differ by 0.016 in mean tree similarity and the difference can still be luck. The project answers
"is it real?" with a **paired bootstrap** (`python -m s2a.layout.compare`):

1. **Same samples.** Every method is scored on exactly the samples the first run covered (Gemma's evaluation stopped
   at 255 of 300).
2. **Paired differences.** For each sample, subtract the rules' tree similarity from the model's. Pairing removes the
   variation *between samples* (some sketches are simply harder for everyone), which is most of the variation.
3. **Bootstrap.** Draw 255 differences *with replacement*, take their mean, and repeat 10,000 times (seed 1234). The
   middle 95% of those means is the **95% interval**. If it includes zero, the data cannot tell the methods apart.
4. **Wins, losses, ties** count the samples on which each side does better, which shows *how* a mean difference arises.
5. **With rules fallback** scores the app's policy: the model's spec where its output validates, the rules' spec where
   it does not. The switch uses only validation, which the app has at run time without the answer, so it is a fair
   measure of the deployed system; it skips the app's repair and retry, so it is conservative.

From the results: Gemma minus rules on gold input is **+0.017 [−0.007, +0.038]** (includes zero: level), but
**+0.041 [+0.027, +0.056]** with the rules as fallback (excludes zero: a real gain).

## Metrics for the system

| Measure | What it is |
|---|---|
| **Spec valid rate** | share of end-to-end runs whose spec passes the validator |
| **Render success** | the spec renders at **phone size** without error; a **layout overflow counts as a failure** |
| **Exports passing `flutter analyze`** | generated projects with zero analyzer issues under the stricter lint set (also: their generated tests pass) |
| **Latency per stage** | recognize, handwriting, layout (vectorize and OCR for photos), with fallbacks flagged |
| **Model size, peak memory** | `.onnx` size; `.litertlm` / GGUF size; on-device memory (**pending**: needs a device) |

The **end-to-end** script (`python -m s2a.e2e --n 200 --analyze 20`) runs synthetic test sketches through the *real* pipeline on the laptop: ink → learned recognizer (ONNX) → layout → spec → render check → export → `flutter analyze` on the first 20 exports. Handwriting is an **oracle** there (gold labels on matched elements), because ML Kit exists only on Android.

## What the numbers can and cannot support

:::why Reading results responsibly
- **Synthetic versus real.** Every number so far, except two real photos, is on synthetic data. They show that the system learned the legend and generalises across *apps*; whether it generalises across *people* is exactly what the pending Collect and Photo studies measure.
- **Sample size.** The LLM rows use 254–300 test samples. Mean differences of 0.01–0.02 are within noise at that size, which is why the layout comparison is reported paired, with bootstrap intervals: the raw LLM-versus-rules differences are not distinguishable from zero, the with-fallback gains are.
- **A metric is a design choice.** Tree similarity ignores strings and links; type F1 ignores structure; link F1 ignores everything but navigation. Reporting all of them is what keeps any one from flattering the system.
- **Ablations are listed, not hidden.** Noise on/off for the layout model, recognizer with/without real-data fine-tuning, spec versus direct Dart: tokens **measured**, latency and the others **pending**.
:::

:::viva Viva
**Explain each metric.** Detection P/R/F1 at IoU ≥ 0.5 (any-type and typed); stroke accuracy; JSON/schema validity; normalised tree-edit similarity `1 − TED/max(|T|)` (APTED, structure only); leaf-type F1; link F1 over samples that have links; label accuracy; latency per stage; model size; `flutter analyze` pass rate of exports.

**Why tree-edit distance rather than exact match?** A UI spec is a tree; TED counts the minimum insertions, deletions and relabellings to transform one into the other, so a mostly-right answer scores high instead of zero.

**Why report the layout stage on gold input *and* on recognizer output?** Gold input isolates the layout stage (is the *layout* good?); recognizer output includes upstream errors (what does a *user* get?). The gap between them is the cost of recognition errors.
:::

:::remember Remember
- **IoU ≥ 0.5** greedy matching; **typed F1** is the headline for recognition; any-type separates grouping from naming.
- **Tree similarity = 1 − TED / max(size)**, structure only; strings → label accuracy; links → link F1 (**outside** the tree).
- Worked example: gold 9 nodes, prediction 8, TED 2 → **0.778**.
- Same code, **same samples, paired, with bootstrap intervals**, splits by app, numbers only from scripts, **pending means pending**.
:::
