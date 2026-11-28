---
num: 4
part: Part C · Getting strokes in
title: Ink capture and the canvas
lead: How a finger or stylus becomes data, what the recognizer is allowed to know about it, and the small engineering choices (sample units, palm rejection, sub-pixel filtering) that make that data clean.
---

## What the canvas records

The canvas (`app/lib/ui/canvas/`) is a custom-painted Flutter widget that listens to raw **pointer events** (`Listener`, not a gesture detector) so it sees every move with its device kind. For each stroke it keeps a list of `InkPoint(x, y, t)`:

- **`x`, `y`** in *canvas coordinates*: the position under the finger divided by the current zoom, minus the pan offset. Zooming and panning therefore never change the stored ink.
- **`t`** in **milliseconds since the document started**, taken from a single stopwatch. Time is preserved because the recognizer uses it (a letter's strokes are close together in time; an outline is one quick stroke).
- **`tool`**: `pen` for a stylus (or inverted stylus), `touch` for a finger, `mouse` for a mouse's primary button.

Two small details make the data cleaner than raw input:

- **Sub-pixel moves are dropped.** A point is added only if it moved at least `0.75 / scale` canvas pixels (Manhattan distance) from the last one: such points add samples without adding shape, and would only add noise to the resampling step.
- **Zoom-independent thresholds.** The same `/ scale` is used for line widths and the eraser, so the stored document does not depend on how zoomed in you were.

## Frames: the screen outlines

Tapping **New screen** places a **template frame**, a 360 × 760 rectangle (a typical Android phone's logical size) labelled "Screen 1", "Screen 2"…, with a 120 px gap between frames. Frames are stored as `InkFrame(id, box)` beside the strokes. Three reasons they exist:

1. A frame tells the recognizer exactly where a screen is, so it does not have to *find* one.
2. It gives a natural scale (see "sample units" below).
3. It is how multi-screen apps are drawn: several frames side by side, with arrows between them.

You can also **draw** a screen as a big rectangle; then it is an ordinary stroke and the recognizer must detect it (the rule-based one looks for a portrait rectangle enclosing at least three other strokes, aspect ratio between 1.2 and 3). In the synthetic data, 25% of sketches use a drawn frame (`drawn_frame_prob: 0.25`) so the model sees both.

## The sample unit: why zoom does not matter

Everything downstream measures distances in **sample units**, not pixels. The unit is **half the height of the ink's bounding box**, or, when template frames exist, **half the median frame height**:

```python
def sample_unit(points, frames):
    if frames:                      # frames define the scale exactly
        return min x, min y of frames, median(frame height) / 2
    allp = concat(points)           # otherwise: the ink's own extent
    return allp.min x, allp.min y, (allp.max y - allp.min y) / 2
```

Frames are about 1 : 2 portrait and are laid side by side, so one unit is roughly **one frame width** whatever the canvas zoom, with or without template frames. The rule-based recognizer uses the same idea: "all distances are relative to the screen frame width `u`". This is the difference between a model that works on the author's tablet and one that works on a 10-inch tablet, a 27-inch classroom board and a phone.

:::gotcha Float math is part of the contract
The feature code is deliberately limited to simple operations (min, max, sums, `np.interp`-style linear interpolation, `log1p`) so the Dart port in the app can reproduce the Python features to about 1e-5. A fancier numerical library would give slightly different floats in the two languages, and a recognizer trained on one set of floats and run on another degrades silently. The parity tests (chapter 8) exist to catch exactly that.
:::

## Canvas features that are really ML features

| Feature | Why it exists |
|---|---|
| **Stylus-only mode** | palm rejection on tablets and boards: fingers pan and zoom, only the pen draws |
| **Two-finger pan and zoom** | to draw small labels on a big canvas; a one-finger swipe *must* be a stroke, which is also why the app's phone layout uses a bottom navigation bar instead of swipeable tabs |
| **Eraser** | removes whole strokes; in photo mode this is how you delete stray marks before converting |
| **Undo / redo** | up to 200 snapshots (each stores strokes, frames and the photo) |
| **Auto-convert** | optionally converts 1.5 s after the last edit (the canvas bumps a `revision` counter only when ink changes, so zooming does not trigger a conversion) |
| **Debug overlay** | draws the recognized boxes and arrows over the sketch, with per-stage timings, for diagnosing the recognizer |
| **Dark theme** | the paper stays white and the ink black, because the recognizer was trained on dark-on-light ink; ink that falls off the paper (arrows between screens) is drawn light |

:::remember Remember
- A stroke is a list of `(x, y, t)`; **time and order are data**, kept because the recognizer uses them.
- Distances are in **sample units** (≈ one frame width), so zoom and screen size do not matter.
- The Dart and Python feature code agree to **~1e-5** because the math is kept deliberately simple.
- A swipe on the canvas is a stroke: that is why the phone layout uses **bottom navigation**, not swipeable tabs.
:::
