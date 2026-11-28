---
num: 2
part: Part A · Orientation
title: Three contracts and a legend
lead: The stages never call each other's internals. They pass three JSON documents (ink, elements, UI spec), each with a JSON Schema and shared test fixtures. Plus the sketch legend, the drawing language the whole system was built around.
---

## Why the stages talk through documents

A pipeline of five or six stages, written in two languages, trained at different times, by different tools, is fragile unless the joints between stages are fixed and checkable. Sketch2App fixes them as **three versioned JSON documents**, each defined by a JSON Schema in `spec/schema/`:

| Contract | Produced by | Consumed by | Schema |
|---|---|---|---|
| **`ink.v1`** | the canvas, the photo vectorizer, the synthetic sketcher | the recognizers | `ink.v1.schema.json` |
| **`elements.v1`** | the recognizers (+ handwriting reader) | the layout stage | `elements.v1.schema.json` |
| **`ui_spec.v1`** | the layout stage (rules or LLM) | the renderer and the exporter | `ui_spec.v1.schema.json` |

![The three contracts between the stages. Every arrow is a document that can be saved, diffed, validated and replayed.](figures/fig_contracts.svg){w=96%}

:::why Why this matters
- **Replaceable parts.** The heuristic recognizer and the learned recognizer both produce `elements.v1`, so the layout stage cannot tell them apart. The rule-based layout and the LLM both produce `ui_spec.v1`, so the renderer cannot tell them apart. That is exactly what makes "swap the model for its twin" a one-line change.
- **Testable joints.** Every stage can be tested alone by feeding it a saved document. The Python and Dart implementations are held together by **shared fixtures**: the same input files must produce byte-identical output in both languages (chapter 3).
- **Reproducible evaluation.** Because stage outputs are documents, the evaluation scripts can run the *layout* stage on perfect element lists ("gold input") and on the *recognizer's* element lists, and so separate "the layout is bad" from "the recognizer fed it garbage".
:::

## Contract 1: ink

Ink is what the finger or stylus produces. Coordinates are canvas logical pixels (y down); `t` is milliseconds since the document started.

```json
{"v": 1,
 "strokes": [
   {"id": 0, "tool": "pen", "pts": [[40.0, 52.0, 0], [41.5, 53.2, 16], [43.0, 60.1, 33]]},
   {"id": 1, "tool": "pen", "pts": [[40.0, 52.0, 410], [118.0, 52.4, 452]]}
 ],
 "frames": [{"id": 0, "box": [0, 0, 360, 760]}]}
```

- A **stroke** is one pen-down to pen-up path: a list of `[x, y, t]` points, with the tool (`pen`, `touch`, `mouse`).
- A **frame** is a screen outline placed with the app's **New screen** button (a 360 × 760 phone-shaped rectangle). Frames are optional: a frame *drawn by hand* is just an ordinary stroke, and the recognizer has to notice it.
- **Order and time are data.** The ids follow drawing order, and `t` records how fast and when. The learned recognizer uses both (chapter 8); this is the information a photo does not have, which is why photos need a separately fine-tuned model.

## Contract 2: elements

The element list is the recognizer's answer: *what is on the sketch, where, and which strokes make it.*

```json
{"v": 1,
 "frames": [{"id": 0, "box": [0, 0, 360, 760]}],
 "elements": [
   {"id": 0, "type": "img",   "box": [24, 40, 312, 120], "frame": 0,
    "strokes": [0, 1, 2, 3], "score": 0.99},
   {"id": 1, "type": "input", "box": [24, 190, 312, 52],  "frame": 0, "strokes": [4, 5],
    "text_strokes": [5], "text": "Email", "score": 0.97},
   {"id": 2, "type": "btn",   "box": [24, 330, 312, 44],  "frame": 0, "strokes": [8, 9, 10],
    "text_strokes": [9, 10], "text": "Sign in", "score": 0.98}],
 "arrows": []}
```

*(An illustrative example, written by hand to show the shape of the document.)*

Fields worth knowing:

- **`type`** is one of 18 values: `btn input text heading para img icon menu avatar check radio switch divider card appbar bottomnav fab listmark`.
- **`strokes`** lists the strokes that were grouped into this element; the **`box`** is simply the union of their boxes (which is why the recognizer needs no box-regression head).
- **`text_strokes`** are the strokes the model judged to be handwriting; they are what ML Kit reads. **`text`** is filled in later by the handwriting stage.
- **`score`** is the model's confidence (the mean over the element's strokes of the maximum type probability).
- **`arrows`** carry `tail` and `head` points (and their strokes). They are resolved to links later, by geometry: the tail finds the element it starts on, the head finds the screen frame it points into.

## Contract 3: the UI spec

The spec is the centre of the whole design, so it gets its own chapter (3). In one line: a **compact JSON tree** of screens, each with an optional app bar, bottom navigation and floating button, and a body built from 17 kinds of node, plus optional navigation links.

```json
{"v":1,"screens":[{"id":"login","title":"Login","body":{"t":"col","c":[
  {"t":"img","h":20},
  {"t":"input","label":"Email"},
  {"t":"input","label":"Password","secure":true},
  {"t":"btn","label":"Sign in"}]}}]}
```

## The sketch legend: the drawing language

The recognizer, the synthetic data, the rule-based baseline and the in-app cheat sheet all follow **one legend**: a small vocabulary of shapes you draw to mean things. This is a *design decision*, not a limitation to apologise for: a free-form sketch is ambiguous (is that rectangle a button, a card or an image?), so the system fixes conventions and teaches them. The conventions are close to those used in paper wireframing generally.

| Element | How you draw it | Becomes in the spec |
|---|---|---|
| **Screen** | a large rectangle, or tap **New screen** | a `screen` |
| **Button** | a rectangle containing text | `btn` |
| **Input** | a rectangle with a label above (or an underline with a label) | `input` |
| **Text / heading** | handwritten words; underline them for a heading | `text` (style `h1`/`h2`/`body`) |
| **Paragraph** | two or more wavy lines | `para` (the number of lines) |
| **Image** | a rectangle with an **X** | `img` (height as a percent of the screen) |
| **Icon / menu** | a small doodle or circle; *menu* = three short lines | `icon` (generic) / `icon` named `menu` |
| **Avatar** | a circle containing a smaller circle | `avatar` |
| **Checkbox / radio** | a small square or circle plus text | `check` / `radio` |
| **Switch** | a pill with a circle inside | `switch` |
| **Divider** | a long horizontal line | `divider` |
| **Card** | a rectangle containing other elements | `card` |
| **List** | draw **one** item and write `xN` beside it or just under it | `list` of `n` items |
| **App bar** | a band across the top with a title | the screen's `appbar` slot |
| **Bottom nav** | a band at the bottom with 3–5 icons | the screen's `bottomnav` slot |
| **FAB** | a circle with a **+** near the bottom-right | the screen's `fab` slot |
| **Navigation** | an arrow from an element to another screen | a `go` link on that element |

### Extra advice for paper photos

The paper-photo tips in the in-app cheat sheet exist because each one removes a failure mode of the vectorizer (chapter 5): plain paper (ruled lines are removed, but plain is safest); a dark pen; clear print for labels (OCR reads print better than cursive); a phone outline around each screen when drawing several; arrows that start on the element, end *inside* the target screen, have an open arrowhead and cross as few lines as possible (photos lose arrows at crossings); a photo from straight above in even light with no shadow on the drawing.

:::gotcha Icons are generic by design
The legend has no way to say *which* icon you mean (search? cart?), so specs produced from a sketch use the generic `circle` icon. The only exceptions are `menu` (three short lines), the FAB's `add`, and, for photos, `back` and `more` from the implied-app-bar rule (chapter 10). The schema still defines 39 icon names because RICO screens and the hand-written examples use them. This is listed as a limitation (chapter 18) and, as "an icon vocabulary in the legend", under future work.
:::

:::viva Viva
**Why force a legend instead of recognizing arbitrary sketches?** Because an unconstrained sketch is ambiguous, and an honest, measurable system needs a defined target. The legend makes labels unambiguous for training, makes the baseline implementable ("the legend line, literally"), and users can learn it in a minute from the in-app cheat sheet. Free-form recognition is a research problem of its own.
:::

:::remember Remember
- Three documents: **ink** (strokes) → **elements** (typed, boxed, grouped) → **UI spec** (the app tree).
- Twins can replace learned stages *because* they share the same documents.
- Element boxes are the **union of their strokes**; arrows are resolved to links **by geometry**, not by a model.
- The **legend** is a deliberate contract: 17 things you can draw, all learnable and all in the cheat sheet.
:::
