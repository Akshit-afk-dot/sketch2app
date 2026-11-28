---
num: 9
part: Part E · The data
title: Where the training data comes from
lead: There is no dataset of labelled app sketches, and an LLM was never allowed to invent one. This chapter follows 66,261 real Android screens through conversion, filtering, drawing and splitting into 42,266 labelled synthetic sketches, 24k synthetic photos and 33k language-model examples.
---

## The problem, and the rule

Training the recognizer needs sketches where **every stroke is labelled** with what it is and which element it belongs to. Nobody has such a dataset for hand-drawn app wireframes, and labelling thousands by hand is not feasible. The project's rule (in `CLAUDE.md`) is:

> Training data is programmatic only. Never LLM-generated.

The solution is to run the problem **backwards**. Take a real app screen (from RICO), turn it into a UI spec, then *draw* that spec as a sketch with a program that imitates a hurried human. Because the program drew every stroke, it knows each stroke's class and group exactly, with no annotation errors.

![The data pipeline. Everything above the blue boxes is programmatic; the three models trained from it are the blue boxes.](figures/fig_data_pipeline.svg){w=100%}

## RICO: the real-world source

**RICO** (Deka et al., UIST 2017) is a public dataset of Android app screens from the University of Illinois (UIUC). We use its **semantic annotations** release (Liu et al., UIST 2018): for each screen, the view hierarchy (JSON) with each component labelled by a design-semantic class, 25 in all (`Text`, `Text Button`, `Input`, `Image`, `Icon`, `Checkbox`, `On/Off Switch`, `Card`, `List Item`, `Button Bar`, `Multi-Tab`, `Radio Button`, `Toolbar`, `Bottom Navigation`, `Drawer`, `Modal`, `Advertisement`, `Web View`, `Map View`, `Video`, `Background Image`, `Pager Indicator`, `Slider`, `Number Stepper`, `Date Picker`). **66,261 screens**. Only the JSON (158 MB) is downloaded; the 6.5 GB of screenshots are not needed and are not downloaded, which also avoids copyrighted app imagery.

:::gotcha RICO's research terms
RICO has **no open licence**, only research terms: no warranty, the researcher accepts responsibility and indemnifies the RICO team and the University of Illinois. Consequences recorded in `LICENSES.md`: raw RICO files and **any RICO-derived specs are stored only under `S2A_DATA_ROOT`, never committed** (the repo holds no RICO data), classmates reproduce by running the download script themselves (accepting the terms), and the project is the "Researcher" under those terms. This is why no RICO-derived sketch images appear in the synopsis.
:::

## Step 1: RICO → UI specs (`rico_convert.py`)

The converter keeps RICO's **structure and content** (what appears together, in what order, with what text) and simplifies the **presentation** into the closed vocabulary. Geometry is used only to recover rows, repetition and text styles.

| Step | What happens |
|---|---|
| **Flatten** | only labelled components are kept; unlabelled wrapper views are flattened away |
| **Filter** (a screen is dropped if…) | it is **not portrait**; it has a **Drawer or Modal** overlay; more than **30% of its text is not Latin** (ML Kit's `en-US` pack reads Latin script); it ends with fewer than **3** or more than **30** sketchable elements; its body is empty |
| **Slots** | a `Toolbar` in the top 15% of the screen → the **app bar** (title = its first text; icons mapped to the 39 names); `Bottom Navigation` → the **bottom nav**; a small `add`/`edit` icon or image in the bottom-right (centre beyond 70% of the width and 75% of the height, narrower than 20%) → the **FAB** |
| **Leaves** | text longer than 40 characters becomes a `para` (lines = length ÷ 45, at most 6); text style by height versus the screen's median text height (≥ 1.8× `h1`, ≥ 1.35× `h2`, ≤ 0.75× `caption`, else `body`); a small near-square image is an `avatar` (inside a list item) or an `image` icon; other images become `img` with `h` as a percent of the screen; an `Input`'s label comes from its hint text, else from its **resource id** (`et_new_login_password` → "Password"); fields whose id or text mentions `pass` or `pin` are `secure`; a field taller than 12% of the screen is `multiline` |
| **Arrange (XY-cut)** | see below |
| **Group** | a settings row "Wi-Fi ……… [switch]" becomes **one switch whose label is the text**; stacked radios become one `radio` group; **two or more consecutive identical items become a `list`** (identical grids merge) |
| **Sanitize** | a final pass makes *any* converted tree satisfy the schema and semantic rules, whatever the source looked like |

### XY-cut: recovering rows and columns

How do you turn a pile of component boxes into rows and columns? A first attempt, greedy row grouping, **flattened** a thumbnail + title + description into one row. The fix is **recursive XY-cut**, a classic algorithm from document layout analysis:

1. Try to **cut horizontally**: find gaps where no box spans the gap (boxes may overlap by up to 15% of their size and still count as separate), splitting the items into bands. Reading order is top-down, so this comes first.
2. If no horizontal cut exists, try a **vertical cut**: the band becomes a **row** of its vertical pieces, and each piece is cut again recursively.
3. If neither works because boxes overlap, drop badges and overlays that sit *inside* an image (play buttons, labels) and retry; as a last resort, sort by position.

This recovers the *nesting*: a list item becomes a row of (image, column of (title, description)).

![What happened to the 66,261 RICO screens (docs/data_report.md). Over a third are dropped, mostly overlays and screens too empty to sketch.](figures/chart_rico_funnel.svg){w=82%}

**42,313** screens survive (zero schema-invalid). A kept screen has a median of **9** sketchable elements (p10 3, p90 19) and a median of **144** Gemma tokens as a canonical spec (p90 302, max 596; the target was a median below 250).

## Step 2: drawing the spec as a sketch (`sketch_layout.py`, `synth.py`, `strokes.py`)

:::why Why lay the sketch out ourselves, not at RICO's pixel positions
Our spec *simplifies* the app: it drops colours, merges things, shortens labels. If we drew the sketch at the app's real positions, the sketch and the simplified spec would disagree (gaps where a dropped element was). Instead the **sketcher lays out each spec itself** with sampled sizes, gaps and alignment, so **the sketch always matches its gold spec exactly**. Whatever had to change to make things fit (a truncated label, a dropped trailing element, a list drawn as two repeats instead of "×N") is changed in the gold spec too. First it tries to shrink the layout (down to 65%), and only then drops trailing elements.
:::

A sample is built like this:

1. **Choose screens.** 1 to 3 screens; about **30%** of samples are multi-screen (screens from the *same app*), joined by 1–2 arrows per screen that become `go` links in the gold spec.
2. **Place frames.** Each frame is 330–400 px wide with a 1.9–2.2 height-to-width ratio; frames side by side 80–160 px apart. In **25%** of samples the frame is *drawn* as a big rectangle instead of placed.
3. **Lay out each element** in the legend's visual language (margins 5–9% of the frame width, gaps 1.2–3% of its height, handwriting cap height 2–3% of its height): a list is drawn as one item plus "×N" 65% of the time, otherwise as 2–3 repeated items; an input is a label plus an underline 30% of the time, otherwise a box; headings are centred 25%; buttons are full-width 60%; bottom-nav items get handwritten labels 50%.
4. **Draw it with a hurried pen** (`strokes.py`), described next.
5. **Order and time the strokes.** Frames first, then elements in reading order, arrows last (20% of samples are shuffled; 30% write a label before drawing its outline). Drawing speed is 250–900 px/s, with 300–1,500 ms between elements.

### The pen: imitating human noise

The recognizer must be robust to exactly what the rule-based baseline is brittle to, so the sketcher injects noise. Each *sample* draws one **pen style** (so one sketch looks like it came from one person); parameters are sampled uniformly from the ranges in `configs/data.yaml`:

| Noise | Range | What it imitates |
|---|---|---|
| Point jitter | 0.3–1.2 px | hand tremor; **correlated** (smoothed low-frequency wobble), *not* white noise, because real wobble is smooth |
| Wobble | 0.003–0.015 | bowed lines |
| Corner overshoot | up to 12% | lines that cross at corners |
| Corner rounding | up to 18% | fast, rounded corners |
| Closure gap | up to 4% | a rectangle that does not quite close |
| Multi-stroke rectangles | 5–40% of rects | a box drawn in 1, 2 or 4 strokes |
| Re-traced sides | up to 12% | going over a line twice |
| Broken strokes | up to 6% | a pen lift mid-line |
| Per-frame transform | rotation ±3°, scale 0.92–1.08, shear ±0.04 | a tilted page |
| Per-element offset | 1.2% of the frame width | sloppy alignment |

**Text** is drawn with **Hershey single-stroke vector fonts** (`futural` print 50%, `scripts` 30%, `cursive` 20%, slant −0.15 to 0.3). Single-stroke fonts give *pen paths*, not outlines, which is what ink is. The text only has to *look like writing* to the recognizer (it decides "this group is text"); reading the words is ML Kit's job. The Hershey fonts' licence requires an acknowledgement (in `LICENSES.md`); the font data stays outside the repo.

### Fixing what RICO lacks: legend-coverage augmentation

RICO samples *real apps*, not sketch conventions. It has **no divider label at all**, and only **115 bottom navigation bars in 42,000 screens**. A recognizer cannot learn what it never sees. So before sketching, `augment.py` inserts legend elements at fixed rates (per screen: **divider 35%, bottom nav 12%, FAB 10%, radio group 10%, switch 10%**, and **30% of card lists become grids**), with labels drawn from the corpus's own short labels (1–2 words, at most 14 characters). The gold spec is derived from the augmented spec, so sketch and target stay consistent. Still no LLM-written text.

## Splits: by app, never by screen

Apps are assigned to train/val/test by **SHA-1 of the package name** (not Python's `hash`, which is salted per process), 80/10/10:

| Split | Apps | Specs | Sketches | 1 / 2 / 3 screens | Strokes per sketch (median, p90) |
|---|---:|---:|---:|---|---|
| train | 6,279 | 33,600 | 33,561 | 23,486 / 5,312 / 4,763 | 106, 299 |
| val | 830 | 4,448 | 4,440 | 3,156 / 691 / 593 | 106, 309 |
| test | 753 | 4,265 | 4,265 | 3,065 / 616 / 584 | 107, 307 |

(Total **42,266** sketches; 47 screens failed layout. The sketch numbers differ from the spec numbers by those failures.)

:::why Why by app
Screens from the same app share layouts, colours, even text. If one app's screens were in both train and test, a model that had *memorised that app* would score well on its other screens: a leak that looks like good generalisation. Splitting by app means a test sketch's app has never been seen. Every sample also has its own seed `(seed, split, index)`, so the output does not depend on how worker processes were scheduled, and any sample can be regenerated.
:::

![How often each element type appears in the training sketches (docs/data_report.md). `text` strokes dominate because every letter is its own stroke or two.](figures/chart_elements.svg){w=82%}

**Stroke classes** in the first training shard (73,390 strokes): `text` **81.0%**, `shape` 16.9%, `arrow` 1.7%, `frame` 0.3%. This imbalance is the reason the stroke-class head can reach 99.96% accuracy while still having interesting errors in the rare classes.

## Step 3: the other two datasets

- **Photos** (chapter 5): the *same* specs and splits, drawn as phone photos of paper and vectorized by the app's own code: 23,893 / 999 / 995 photos.
- **Language-model examples** (chapter 11): from the same gold element lists and specs, with *the recognizer's measured errors replayed on them*. 33,269 training examples (292 dropped for being too long), 498 validation examples, and 1,000 test prompts per input condition (gold elements, and the trained recognizer's output).

## Real data: Collect mode (planned, pending people)

Synthetic data is a *modelling assumption* about how people sketch (`configs/data.yaml` says so in its first lines: "the real sketches from Collect mode are the check on them"). **Collect mode** in the app asks a participant to draw one *part* of one element per step (outline, then label) and tap Next, so every stroke's element and role are labelled exactly with **no manual annotation**. Targets come from test-split apps. Real data is split **by participant** (frozen at first import, ~40% held out), so the real test set never shares a drawing style with the fine-tuning data. Collect results are **pending (needs people)**; every evaluation script already accepts `--data real`.

:::viva Viva
**Your data is synthetic. Why should results transfer to real drawings?** The noise model covers the main human variations (correlated jitter, overshoot, re-traced and broken strokes, rotation and shear, sloppy alignment, shuffled order, realistic timing). But the honest answer is that it is an assumption; the real-sketch rows from Collect mode and the Photo study are the check, and are reported separately.

**Why not let an LLM generate sketch descriptions?** Because labels would then contain the LLM's mistakes and the data would not be reproducible. Here labels are exact by construction and everything is regenerated from a seed.

**How do you avoid train/test leakage?** Splits by app (SHA-1 of the package name); real data by participant.
:::

:::remember Remember
- **Run the problem backwards:** real screen → spec → *drawn* sketch, so every stroke's label is exact.
- RICO: **66,261 → 42,313** specs (overlay, too few/many elements, non-Latin, empty, landscape dropped). **XY-cut** recovers nesting. **Never committed.**
- **Our own layout**, not RICO's pixels, so sketch and gold spec agree.
- **Noise:** correlated jitter, overshoot, multi-stroke boxes, shuffled order, Hershey fonts. **Legend-coverage augmentation** adds dividers, bottom navs, FABs, radios, switches.
- **Splits by app** (SHA-1, 80/10/10): train 33,561 / val 4,440 / test 4,265 sketches. Real data splits **by participant**.
:::
