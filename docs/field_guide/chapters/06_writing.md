---
num: 6
part: Part C · Getting strokes in
title: Reading the writing
lead: Why handwriting is delegated to Google's ML Kit instead of a model of our own, how drawn text and photographed text take two different routes, and the small repair rules that make real, messy labels usable.
---

## Division of labour

Recognizing *what a scribble means in a wireframe* and *reading the letters in it* are different problems:

| Problem | Who solves it | Why |
|---|---|---|
| Which strokes are text, and which element does the text belong to? | **our recognizer** | it is specific to wireframes and needs the whole sketch as context |
| What do those handwritten letters say? | **ML Kit** (Google, pretrained) | reading arbitrary English handwriting needs far more real data than a four-week project could collect |

This is stated in the first lines of `handwriting.dart`: "Our own models handle what ML Kit cannot: which strokes are text and which element they label." It is also a deliberate scope decision: the project trains models where the task is *new* (sketch structure) and reuses a strong pretrained model where the task is *generic* (handwriting).

## Two routes

| | Drawn on the canvas | Photographed on paper |
|---|---|---|
| **Reader** | **ML Kit Digital Ink Recognition** | **ML Kit Text Recognition (OCR)** |
| **Input** | the text strokes' real `(x, y, t)` trajectories | the photo's pixels |
| **Model files** | `en-US` language pack, ≈ 20 MB, downloaded once, then offline | Latin text model, **bundled in the APK**, offline from first launch |
| **Called** | once per element, one at a time | once per photo |
| **Plugin** | `google_mlkit_digital_ink_recognition` 0.16.1 | `google_mlkit_text_recognition` 0.17.1 (`text-recognition:16.0.1`) |

**Digital Ink** is *online handwriting recognition*: it consumes the pen path itself (order, direction, speed) rather than a picture, which is both more accurate and why it cannot be used on a photo, whose pseudo-strokes have no real trajectory. The app passes each element's text strokes translated into the element's writing area, with its width and height as the *writing context*.

:::gotcha One element at a time
The ML Kit recognizer is **a single native instance**. Firing dozens of reads at it concurrently gains little and is a crash risk, so `readElementTexts` awaits each element in turn. The same concern is why the photo route does not fall back to Digital Ink: dozens of native calls on pseudo-strokes were a suspect in the first on-device crash.
:::

## Which elements get read

Only element types that carry text are read: `icon btn input text heading check radio switch appbar listmark`. **Icons are read too**, on purpose, because a short list mark like `x5` is easily mistaken by the recognizer for a doodle (an icon); reading it recovers the mark.

## The list-mark trick: `x5` is easily read as `xs`

List marks (`x3`, `×5`, `*4`) tell the layout "repeat the item above n times". Handwritten, `x5` is often returned as `xs` or `x 5`. The reader therefore looks at the **top three candidates** ML Kit returns; **if any matches the list-mark pattern** (`^\s*[xX×*]\s*\d{1,2}\s*$`), the writer meant a mark and that candidate wins.

## Making OCR labels usable: `tidyLabel`

Wireframes are often lettered in capitals, and OCR misreads capitals in typical ways. The photo tests produced `EMA|L`, `SIGN (N`, `SALE!|`, `BUy`. `tidyLabel` (tested in `tidy_label_test.dart`) applies rules in this order:

1. **Drop box sides.** A bar or bracket at either end (`|`, `[`, `]`, an unpaired `(` or `)`) is the side of the box the word is written in, not part of the word.
2. **Fix capital words.** Inside a word that has capitals and *no lower-case letter whose shape differs from its capital*, `|`, `l`, an interior `!` and an unpaired bracket are an **I**. (`EMA|L` → `EMAIL`.)
3. **Sentence case.** A label in capitals of **four or more letters**, with at least two written as capitals, becomes sentence case (`SIGN IN` → `Sign in`), as real UI text is. Shorter ones (`OK`, `PIN`, `OTP`, list marks like `X5`) are kept as written.

"Lower-case letters whose shape differs from the capital" are `a b d e f g h i j k m n p q r t`. The others (`c o s u v w x y z`, plus `l` read for I) are written alike in both cases, so OCR picks either for capitals: that is how `BUY` becomes `BUy`, and why a trailing `y` does not stop a word from being treated as capitals.

:::num Measured on only two photos
`DESIGN.md` is explicit that these tidying rules are tuned on **two** real photos and that the Photo study is the real test. Quote them as *observed fixes*, not as measured accuracy.
:::

## Symbols: when a "text" mark is not text

OCR reads every word in the photo. So a small stroke group that the recognizer called `text` but in which **OCR found no word** is probably a drawn **symbol** (a back arrow, three dots), not writing. The handwriting stage retypes it as an **icon** and sets a flag, `SketchElement.symbol = true` (app-side only; not part of the elements JSON). It applies only when:

- the reader sees the image (OCR), and OCR read **something** elsewhere (a failed OCR changes nothing); and
- the mark is small: under **12% of the screen's width** (a back arrow in the test photo was 7%; one written word is wider).

Chapter 10 shows why the flag exists: symbols in the top corners imply an **app bar**, a convention of hand-drawn sketches that RICO-derived training screens do not follow.

## The other readers

| Reader | Used when |
|---|---|
| `MlKitHandwritingReader` | drawn ink, after the pack is downloaded |
| `PhotoTextReader` | photos (OCR words matched to elements) |
| `KnownLabelsReader` | the bundled **samples**: their "words" are programmatic squiggles, not letters, so each sample carries its labels and the reader returns them (keyed by stroke object, because a stroke drawn later can reuse an erased stroke's id) |
| `NoHandwritingReader` | tests, desktop, or before the pack is downloaded; labels fall back to generic ones (`Button`, `Input`…) and the structure still works |

:::why Why not train our own handwriting recognizer
The honest answer to "why not?" is data. A competitive English handwriting model needs very large amounts of real, labelled handwriting; the project has none and synthetic Hershey-font text only has to *look like writing* to the stroke recognizer (it decides "this group is text"), not to be readable. ML Kit is free, offline after one download, and good. The risk is that it was trained on natural writing, not on quickly lettered wireframe labels; the measured effect on real sketches is part of the pending Collect study (the label-noise model uses an *assumed* 8% character error rate and 5% chance of a missing label until it is re-measured from real ML Kit output).
:::

:::viva Viva
**What if the language pack is not downloaded?** Labels fall back to generic names; structure, navigation and the spec still work. The settings screen shows the pack's state and a Download button; the demo script says to download it once before going offline.

**Why does photo mode use OCR but drawn mode use Digital Ink?** Digital Ink needs a real pen trajectory; OCR reads pixels. A photo has only pixels.
:::

:::remember Remember
- Our models decide **what is text and which element it labels**; ML Kit decides **what the letters say**.
- Drawn → **Digital Ink** (trajectories, ≈ 20 MB pack, offline after one download). Photo → **OCR** (pixels, bundled).
- Reads are **sequential** (one native instance). List marks win if **any top-3 candidate** is a mark.
- `tidyLabel` fixes box-side bars, capital I/l/| confusions and sentence-cases capitals of ≥ 4 letters.
- A small "text" with no OCR word is a **symbol → icon**, which later implies an app bar.
:::
