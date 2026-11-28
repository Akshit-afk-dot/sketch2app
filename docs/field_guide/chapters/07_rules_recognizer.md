---
num: 7
part: Part D · Recognizing elements
title: The rule-based recognizer
lead: The baseline and the safety net: 565 lines of geometry that implement the sketch legend literally. Understanding how it works, and exactly where it breaks, is what makes the learned model's improvement meaningful.
---

## Two jobs

`app/lib/recognize/heuristic_recognizer.dart` has two jobs at once:

1. **It never dead-ends.** It needs no model file, runs in a couple of milliseconds, and the app falls back to it automatically if the learned recognizer is missing, crashes or times out (after 8 s).
2. **It is the baseline.** "Typed F1 0.980" means nothing without something to compare with. The rules implement the legend **literally**: each rule cites the legend line it implements, and the learned model must beat them on the same data with the same metric code.

It is deliberately *not* a straw man. The rules use the same kind of per-stroke information the learned model gets (box, length, closedness, straightness, corners), "so the heuristic baseline and the model compete on equal information" (`geometry.dart`).

## Layer 1: what is this one stroke?

For every stroke the code computes a handful of numbers, all **relative to the screen frame width `u`** so zoom does not matter:

| Feature | Definition | What it tells you |
|---|---|---|
| **closure** | distance between the first and last point ÷ bounding-box diagonal | 0 = perfectly closed loop |
| **straightness** | the same endpoint distance ÷ path length | 1 = a straight line |
| **corners** | interior vertices left after Ramer–Douglas–Peucker with tolerance 6% of the diagonal | 4 corners ≈ a rectangle |
| **areaRatio** | enclosed area (**shoelace formula**) ÷ bounding-box area | see below |
| **yTurns** | direction changes in *y*, ignoring swings under 40% of the stroke height | wavy lines have several |

:::tip The one clever feature: area ratio
A rectangle fills its bounding box almost completely: ratio ≈ **1.0**. *Any* ellipse, however stretched, fills **π/4 ≈ 0.785** of its bounding box. So `areaRatio > 0.88` ⇒ rectangle, `> 0.6` ⇒ ellipse. It is a circle-versus-box test that does not care about the aspect ratio, which a "how circular is it?" test would. (Closed means `closure < 0.25` and a path longer than half the box's perimeter.)
:::

The stroke is then given a **primitive**:

| Primitive | Rule (in this order) |
|---|---|
| `rect` | closed and `areaRatio > 0.88` |
| `ellipse` | closed and `areaRatio > 0.6` |
| `wavy` | wider than 3× its height, height > 2% of width, `yTurns ≥ 3`, path < 2.5× width |
| `hline` / `vline` / `diag` | straightness > 0.9; angle from horizontal < 15° / > 75° / otherwise |
| `scribble` | anything else |

The order matters, and a comment in the code says why: **wavy is tested before straight**, because a paragraph squiggle is nearly straight end to end.

## Layer 2: what element do these strokes make?

`recognize()` works in this order, and the order is the algorithm:

1. **Frames.** Template frames come from the canvas. A *drawn* frame is a portrait `rect` (aspect 1.2–3.0) that encloses at least **three** other strokes and is not itself inside a template or a larger candidate.
2. **Arrows.** With two or more frames: a long stroke (≥ 0.2 `u`) whose two ends lie in *different* frames (or one end outside all frames), plus **head strokes**, short strokes drawn within 3 ids of the shaft and near its end.
3. **Per frame**, with every stroke assigned to the frame containing its centre (`_FrameRecognizer.run`):

| Step | Legend line it implements |
|---|---|
| `_menus` | *menu = three short lines*: three short, closely stacked, aligned horizontal strokes |
| `_groupText` | handwriting candidates (small non-shape strokes) clustered into words/lines by **union–find**: same line (vertical overlap > 30%) and gap < 6% of `u` |
| `_bands` | *app bar / bottom nav = a band at the top/bottom*: a full-width rectangle or line hugging the frame edge. A rectangle that *contains other boxes* is a card, not a bar |
| `_ellipses` | *switch* (elongated ellipse with a circle inside), *avatar* (circle in a circle), *FAB* (circle with strokes in it, bottom-right), *radio* (small circle + text on its right), else *icon* |
| `_lines` | *heading = underlined words*; *input = underline with a label* (line more than 1.6× the text's width); *divider = long horizontal line* |
| `_rects` | processed **smallest first, so cards see finished children**: switch pill, **image** (an X inside), **checkbox** (small square + text), **card** (contains elements), **button** (contains text), **input** (label above, or an empty low box), else image |
| `_wavy` | *paragraph = 2+ wavy lines*: stacked wavy strokes form one paragraph |
| `_leftoverText` | whatever text remains becomes `text`, *unless* it is one or two compact strokes (a **doodle**, which becomes an `icon`, also read as text so a short `x5` list mark is recovered) |

The comment on the order of `_lines` and `_rects` is a good example of the care in the code: lines run *before* rects "so an input box below a heading cannot take the heading's words."

### The X test for images

`_isCross` accepts either two diagonal strokes that each span more than half the box, or **one corner-to-corner stroke with at most 4 corners**. Button labels (small or wiggly handwriting) do not qualify.

## Where it breaks, in numbers

On the 1,000 synthetic test sketches the rules score **typed F1 0.487** (any-type F1 0.663, stroke accuracy 0.850). The per-type view says *which legend lines are ambiguous for geometry alone*:

![Per-type accuracy over IoU-matched elements (synthetic test). Rule-based on the left of each pair, learned model on the right. From docs/results/recognizer_*_test.json.](figures/chart_per_type.svg){w=96%}

The failures are structurally instructive:

- **`listmark` 0.0%.** An `x3` written next to an item is just small text. Geometry cannot tell it from a label; reading it needs handwriting recognition, which only comes *after* the recognizer.
- **`input` 35.6%, `button` 39.8%, `check` 43.4%, `heading` 48.5%.** All are "a shape with some writing near it", and the rules draw the boundary between them with fixed thresholds that real drawings cross constantly: is the text *inside* the rectangle (button), *above* it (input) or *under* a line (heading)?
- **`bottomnav` 54.9%, `appbar` 62.5%, `card` 61.4%.** A band at the edge of the screen versus a wide rectangle that happens to be near the edge, versus a card that contains boxes.
- Strong where the legend is a **unique shape**: `menu` 100%, `switch` 99.3%, `divider` 93.5%, `para` 93.9%, `radio` 93.3%, `text` 90.9%.

:::why Why the learned model wins
A learned model does not choose between "text inside" and "text above" with a fixed threshold. It sees all the strokes at once, with their positions, and **learns the soft boundary from tens of thousands of examples**. That is exactly the situation where a transformer over strokes pays off (next chapter).
:::

:::gotcha Rules also set the ceiling on honesty
Because the rule-based recognizer is tuned to the legend and the synthetic generator draws the legend, rules do relatively well *on synthetic data*. On messy real sketches rules tend to break on unusual proportions. This is why both numbers matter, and why the real-sketch rows (still **pending**) are listed separately in `docs/results.md`.
:::

:::viva Viva
**What is your baseline and how did you make sure it is fair?** The rule-based recognizer implements the legend literally using the same per-stroke features the model receives, is scored by the same metric code on the same 1,000 test sketches, and runs in the same Dart code path. It is a real product component (the fallback), not a straw man.

**How do you tell a circle from a rectangle?** Closed stroke, then enclosed area ÷ bounding-box area: about π/4 (0.785) for any ellipse, about 1 for a rectangle (`> 0.88` → rectangle, `> 0.6` → ellipse).
:::

:::remember Remember
- Stroke → **primitive** (`rect ellipse wavy hline vline diag scribble`) from closure, straightness, corners, area ratio and y-turns; the **area-ratio** trick separates ellipses from rectangles for any aspect.
- Element recognition is an **ordered cascade** (menus → text grouping → bands → ellipses → lines → rects → paragraphs → leftovers); the order is part of the algorithm.
- Rules score **typed F1 0.487**; they fail where legend items share a shape and differ only in context (input/button/heading/check, list marks).
- It is both the **fallback** (automatic after a failure or an 8 s timeout) and the **baseline**.
:::
