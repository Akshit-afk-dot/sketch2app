---
num: 10
part: Part F · Layout
title: The rule-based layout builder
lead: 555 lines of Dart that turn an element list into a valid UI spec with no model at all. It is the app's default layout engine, the baseline the language models are scored against, and the best place to learn what "layout" actually involves.
---

## The task

The recognizer's output is a flat bag of boxes: "a button here, an image there, text over there, an arrow from this to that". A UI spec is a **tree** with rows, columns, cards, repeated lists and navigation links. *Layout* is the step from bag to tree. It has to decide:

- which elements are **in the same row**;
- which elements are **inside a card**;
- whether three similar cards are **a list** (and a `×3` mark means exactly that);
- which element an **arrow** starts on, and which **screen** it points to;
- what the **app bar**, **bottom navigation** and **FAB** are, and what is left for the body;
- what each **screen is called**.

`heuristic_layout.dart` does all of it with geometry. Its output is **valid by construction** (tests check every output against the validator), which is why it scores JSON-valid 1.000 and schema-valid 1.000, and why it is the safe default.

## The algorithm in order

`HeuristicLayoutBuilder.build` handles the whole sketch; `_FrameLayout` builds one screen.

### 1. Frames, screens and names

- **Frames are read like text**: rows top to bottom, left to right within a row (two frames are in the same row if their vertical centres differ by less than half the shorter one's height).
- Each element goes to the frame it already belongs to, else to the frame containing its centre.
- **Naming rule** (shared with Python, chapter 3): title = the app bar's text, else the first heading, else `Screen k`; id = its slug.

### 2. Arrows become links

For each arrow: the frame containing the **tail** is the *source*, the frame containing the **head** (or, failing that, the nearest frame) is the *target*. Arrows within one frame, or with no source, are ignored. The **source element** is the smallest element whose box (inflated by 4% of the frame width) contains the tail; if none does, the nearest element centre within 15% of the frame width. That element gets `go: <target screen id>`.

### 3. The slots

| Slot | Rule |
|---|---|
| **App bar** | the topmost `appbar` element; icons, menus and avatars whose centre lies in the band across the top become `appbar.icons` (at most 4; `menu` stays `menu`, everything else is the generic `circle`); title = the bar's text, else the screen title |
| **Implied app bar** | *no* app bar drawn, but **symbols** (a back arrow, three dots; see chapter 6) sit in the top 10% of the screen, in its outer quarters, and not inside a card → an app bar with a `back` icon for the left one and `more` for the right one, a text between them as the title |
| **Bottom nav** | band from the bar to the frame bottom; the icons in it, sorted left to right (at most 5), each labelled by the text within 12% of the frame width of its centre, else a default (`Home`, `Search`, `Profile`, `Settings`, `More`); fewer than 2 items → no bottom nav (the schema needs 2) |
| **FAB** | any `fab` element → an `add` FAB, with the link of its arrow if any |

Everything consumed by a slot is removed from the body.

### 4. The body: rows, cards, repeats

`_arrange` lays out a set of sibling elements top to bottom:

1. **List marks apart.** Elements that are `×N` marks (text matching `^\s*[xX×*]\s*(\d{1,2})\s*$`, N clamped to 1–50; an unreadable `listmark` counts as 3) are set aside.
2. **Group into rows.** Sort by *y*; an element joins the current row if it overlaps it vertically by more than **half of the smaller height**. Inside a row, sort by *x*.
3. **Radio groups.** Radios on **consecutive single-element rows** form one `radio` group (at least 2, up to 6 options).
4. **Row → node.** One element: its node. Several: a `row` (up to 40 children), except that **2 to 4 identical cards in a row become a grid**.
5. **Apply the list mark.** The mark belonging to a row is the `×N` written *beside* it (its centre within the row's vertical extent ± 3% of the frame width), else one written *just under the right half of the row*, in the gap before the next row (within 12% of the frame width of the row's bottom). The row's node is wrapped in a `list` of `N` (unless it already contains a repeat: lists cannot nest).
6. **Collapse repeats.** Two or more **consecutive identical** composite items (same *signature*, structure without text or links) become a `list`; identical grids merge. Only cards, rows and grids are repeatable: stacked identical inputs or buttons are *not* a list.

**Cards** are built recursively: the card's children are the elements whose *tightest containing card* is that card; they are arranged with the same function. Navigation drawn from anything *inside* a card makes the whole card tappable.

### 5. Element → node

| Element | Node |
|---|---|
| `btn` | `btn` (label or `Button`) |
| `input` | `input`; **secure** if the label matches `pass\|pin\|secret\|otp`; **multiline** if its box is taller than 0.3 of the frame width or its label names free text (`note message comment description about bio address feedback review`) |
| `text` | `text` body (style `link` if it has a `go`) |
| `heading` | `text` `h1` if taller than 0.1 of the frame width, else `h2` |
| `para` | `para` with `lines` = number of wavy strokes, clamped 1–12 |
| `img` | `img` with `h` = box height ÷ frame height × 100, clamped 5–100 |
| `icon` / `menu` / `avatar` | `icon circle` / `icon menu` / `avatar` |
| `check`, lone `radio` | `check` (a single yes/no choice is a checkbox in the schema) |
| `switch`, `divider` | `switch`, `divider` |
| `card` | `card` of its arranged children |

### 6. The root

If the arranged nodes are a single `col`, `list` or `grid`, that is the body; otherwise they are wrapped in a `col` (at most 40 children); no nodes at all → `col` with a spacer. No frames at all → a single empty screen.

## One conversion traced by hand

*Constructed to follow the rules above, not an actual run.* Frame 1 contains an app bar "Items"; a card holding an image over the text "Item", with "x5" written beside it; an arrow from the card into frame 2, which contains a heading "Detail" over a button "Buy".

```text
{"v":1,"screens":[
 {"id":"items","title":"Items","appbar":{"t":"appbar","title":"Items"},
  "body":{"t":"list","n":5,"item":{"t":"card","go":"detail","c":[{"t":"img","h":10},{"t":"text","v":"Item"}]}}},
 {"id":"detail","title":"Detail","body":{"t":"col","c":[{"t":"text","v":"Detail","s":"h2"},{"t":"btn","label":"Buy"}]}}]}
```

The app-bar element supplied the first title and id; the `×5` mark wrapped the card into a list; the arrow's tail was inside the card, so the *card* got `go:"detail"`; screen two had no app bar, so its heading became its title and its first body node.

## Conventions found by photographing real sketches

Three rules came from real photos (2026-10-12), not from the data, and each was measured:

1. **A list mark written *under* the item counts**, not only beside it. A first version allowed *any* overlap with the gap and *stole* marks centred between two text lines; now a mark must lie **wholly in the gap** before the next row. Effect on 1,000 synthetic test layouts: 3 change, tree similarity 0.8159 → 0.8158.
2. **Symbols in the top corners imply an app bar** (back on the left, more on the right). Applied to *every* top-corner icon it cost **0.037 tree similarity**, because RICO-derived training screens keep an icon + title header in the *body* (229 of 1,440 synthetic test screens), so it is limited to OCR-confirmed symbols (the `symbol` flag).
3. **Labels are tidied** for hand lettering (chapter 6).

:::gotcha Why the builder wins on synthetic data
The synthetic sketches are laid out by *our own program*, and the rule-based builder is, in effect, that program run backwards: rows by overlap, marks beside items, bars at the edges. On synthetic data it therefore has a home-ground advantage. This is the central caveat when the language model scores below it (chapter 11), and why the real-sketch studies decide the question.
:::

## Results

| Input | Samples | JSON valid | Schema valid | **Tree sim.** | Type F1 | Link F1 | Labels | ms/sample |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gold elements | 1,000 | 1.000 | 1.000 | **0.816** | 0.873 | 0.934 | 0.995 | 0.4 |
| Trained recognizer's elements | 1,000 | 1.000 | 1.000 | **0.801** | 0.865 | 0.687 | 0.973 | 0.4 |

Two observations. First, even with perfect input the tree similarity is **0.816, not 1.0**: the spec contains information a sketch cannot carry (which icon, whether a heading is `h1` or `h2`, exactly how many lines a paragraph has), so a ceiling below 1 is expected. Second, using the recognizer's output instead of gold costs only **0.015** of tree similarity but **0.247** of link F1 (0.934 → 0.687): navigation links are fragile, because an arrow either starts on the right element or it does not.

:::viva Viva
**How does the builder know a `×3` mark belongs to a particular item?** It looks for a mark beside the row (centre within the row's vertical extent ± 3% of the frame width), then for one just under the right half of the row, in the gap before the next row.

**What stops it producing invalid output?** The structure is generated through typed Dart classes (a sealed hierarchy), root selection and caps (≤ 40 children, ≤ 6 radio options, `h` clamped to 5–100, list `n` clamped to 1–50), and a test that validates the output against the schema.

**Why is tree similarity at most 0.816 even with perfect input?** The spec holds details a sketch cannot show (icon identity, text style, paragraph line count), so the best a layout stage can do from the sketch alone is below 1.
:::

:::remember Remember
- Layout = **rows** (vertical overlap > ½ of the smaller height), **cards** (tightest containing card), **repeats** (`×N` marks, ≥ 2 identical consecutive items), **links** (tail → smallest element, head → frame), **slots**, **names**.
- Output is **valid by construction**; defaults are hard caps and clamps.
- Rules learned from real photos: marks *under* items, **implied app bar** from OCR-confirmed symbols, tidy labels.
- Gold input **0.816**, recognizer input **0.801** tree similarity; link F1 drops **0.934 → 0.687**.
- It wins on synthetic data partly because it is the sketcher **run backwards**.
:::
