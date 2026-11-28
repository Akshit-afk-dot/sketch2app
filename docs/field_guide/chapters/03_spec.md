---
num: 3
part: Part B · The contract
title: The UI spec
lead: The compact JSON language that sits between "what was drawn" and "what runs". Its vocabulary, its canonical form, its validation rules, and every decision in its changelog, because this is the single most defensible design choice in the project.
---

## Why a spec instead of generating Dart

The obvious design is to ask a language model to write Flutter code. We did not, for four reasons that each stand on their own.

| Reason | The argument | The evidence |
|---|---|---|
| **Tokens = latency** | A model's decode time grows linearly with the number of tokens it must write. A tree of 17 node kinds is far shorter than the Dart that builds it. | The generated Dart for the same apps costs **3.9×** the tokens of the canonical spec; pretty-printed JSON costs **2.5×**. Median **122** Gemma tokens per screen on the 11 hand-written examples (max 181), **144** on real RICO-derived screens (p90 302). |
| **Validity by construction** | A closed vocabulary can be checked against a schema and repaired. Free-form Dart can fail to compile in unbounded ways, and there is no Dart compiler on the phone. | The spec has a JSON Schema plus semantic rules; the repair stage fixes the usual model mistakes (chapter 12). |
| **Two consumers** | The *same* spec drives the live preview (interpreted) and the export (code-generated). One source of truth, two outputs that cannot disagree. | Renderer and exporter implement one shared widget table (chapter 14). |
| **Measurability** | Two trees can be compared with tree edit distance; two programs cannot be compared meaningfully. | The layout metrics (chapter 13) are built on it. |

![Token cost of the same apps in three representations (Gemma 4 tokenizer, hand-written examples). The 3.9× and 2.5× ratios are in docs/results.md.](figures/chart_tokens.svg){w=70%}

:::viva Viva
**Isn't a spec just a worse way to write code?** It is a *deliberately smaller* language. The model's job is the creative-but-bounded part ("which of these 17 pieces, nested how?"), and deterministic code does the rest (colours, spacing, boilerplate). That split is why the output is short, checkable and repairable. The direct-Dart route is kept as a planned ablation, not as the design.
:::

## Anatomy of a spec

The repository ships **11 hand-written example apps** (`spec/examples/`: login, signup, list, grid, profile, settings, chat, detail, form, a two-screen login → list, and a three-screen shop). They are the fixtures behind the token measurements and the 11/11 export check.

A spec is a list of **screens** (1 to 8). Each screen has an `id`, a `title`, a `body`, and three optional **slots**:

```text
app (v:1)
└─ screens[1..8]
   ├─ id, title
   ├─ appbar?     (title, icons[1..4])          → Scaffold.appBar
   ├─ body        (one node, a tree)            → Scaffold.body
   ├─ bottomnav?  (items[2..5]: icon,label,go)  → Scaffold.bottomNavigationBar
   └─ fab?        (icon, go)                    → Scaffold.floatingActionButton
```

:::why Slots are not body nodes
`appbar`, `bottomnav` and `fab` map one-to-one onto Flutter's `Scaffold` parameters, so they are **screen slots**, not nodes you can put anywhere. A body that *contains* an app bar has no meaning in Flutter, so the schema forbids it instead of making the renderer guess. (Changelog row 1, below.)
:::

### The 17 node types

Every node has a short type tag `t`; keys are abbreviated on purpose, because every character is a token.

| `t` | Keys | Meaning | Becomes (Flutter) |
|---|---|---|---|
| `col` | `c` (children) | vertical stack | `Column` |
| `row` | `c` | horizontal group | `SketchRow` (a `Row` that wraps when it would overflow) |
| `card` | `c`, `go?` | boxed group, optionally tappable | `Card` (+ `InkWell` if `go`) |
| `list` | `n`, `item` | one item repeated `n` times (≤ 50) | `Column` of `n` copies |
| `grid` | `cols` (2–4), `n` (≤ 60), `item` | repeated item in a grid | `GridOf` |
| `text` | `v`, `s?` (`h1 h2 body caption link`), `go?` | a line of text | `Text` styles, or `TextButton` for `link` |
| `para` | `lines` (1–12) | a block of placeholder text | `Paragraph` (lorem ipsum) |
| `btn` | `label`, `variant?` (`primary secondary text`), `go?` | a button | `FilledButton` / `OutlinedButton` / `TextButton` |
| `input` | `label`, `secure?`, `multiline?` | a text field | `TextField` |
| `check` | `label` | a checkbox | `CheckField` |
| `radio` | `options` (strings) | a radio group | `RadioField` |
| `switch` | `label` | a toggle | `SwitchField` |
| `img` | `h` (5–100, percent of screen height) | a placeholder image | `PlaceholderImage` |
| `icon` | `name` (one of 39), `go?` | an icon button | `IconButton` |
| `avatar` | `go?` | a round profile picture | `CircleAvatar` |
| `divider` | none | a horizontal rule | `Divider` |
| `spacer` | none | empty space | `SizedBox` |

**Limits** (which keep generation short and rendering safe): 1–8 screens, 1–40 children per container, `list.n` ≤ 50, `grid.n` ≤ 60 with 2–4 columns, nesting depth ≤ 10, and **no list or grid inside a repeated item** (nested repetition has no clean sketch convention). Strings are 1–80 characters with no control characters (which also blocks a prompt-injected newline in a label).

### Navigation

A `go` key holds the **id of another screen**. It can appear on `btn`, `text`, `card`, `icon`, `avatar`, the app bar's icons, bottom-navigation items and the `fab`. Sketches draw arrows from *any* element (a list card that opens a detail screen is the commonest case), so the schema allows it everywhere that a person would plausibly draw an arrow from. Unlinked buttons still work: they are enabled with an empty handler, so the preview feels like a real app.

## Canonical form: one spec, one string

Two serialisations of the same spec (different key order, extra spaces, `2.0` versus `2`) would break three things: language-model targets (the model would have to guess the key order), exact-match metrics, and cross-language testing. So the project defines a **canonical form**:

1. **Fixed key order** per node type (`t` first, then the keys in the order of the table above).
2. **Defaults omitted:** `text.s = body`, `btn.variant = primary`, `input.secure = false`, `input.multiline = false`. Shorter targets, and one spelling per meaning.
3. **No whitespace**, UTF-8, no escaped non-ASCII.
4. **Integers as integers**: a float with an integer value (`2.0`) is written `2`, so Python and Dart agree byte for byte.

```text
{"v":1,"screens":[{"id":"login","title":"Login","body":{"t":"col","c":[{"t":"img","h":20},
{"t":"input","label":"Email"},{"t":"input","label":"Password","secure":true},{"t":"btn","label":"Sign in"}]}}]}
```

The Python serializer (`ml/s2a/spec/canonical.py`) and the Dart one (`app/lib/spec/canonical.dart`) are tested against the **same fixtures** and produce identical bytes on all 14 valid fixtures (including Unicode, quotes and backslashes). This is also why a bug as small as Python's `round()` (banker's rounding) versus Dart's `round()` (half away from zero) matters: the prompt builder uses a `half_up` helper so both languages round `2.5` the same way (chapter 17).

## Validation: a schema plus rules a schema cannot say

Validation has two layers, in both languages (`ml/s2a/spec/validate.py`, `app/lib/spec/parse.dart`):

1. **JSON Schema (draft 2020-12)** for structure: required keys, closed key sets (`additionalProperties: false`, so an unknown key is an error), enums, ranges, string patterns (`id` must match `^[a-z][a-z0-9_]{0,31}$`).
2. **Semantic rules** that a schema cannot express. They run only if the structure is valid, because they assume the shape is right.

| Error code | Meaning | Example |
|---|---|---|
| `json` | malformed text (Dart side only) | a truncated model output |
| `schema` | structural violation | unknown node type, `h: 500`, a body that contains an `appbar` |
| `dup_id` | two screens share an id | two screens both called `login` |
| `bad_go` | a navigation target is not a screen id | `go:"checkout"` with no such screen |
| `nesting` | a list or grid inside a repeated item | a `grid` inside a `list` item |
| `depth` | body nesting deeper than 10 | pathological output |

The **fixtures** are the contract between the two implementations: `spec/fixtures/valid` (3 edge cases), `spec/fixtures/invalid` (18 files named `<code>__<case>.json`, at least one per error code), `canonical` (14 expected strings), plus fixtures for the naming rule and the prompt format.

## The screen naming rule

A gold spec must be *predictable from the sketch*, otherwise the language model is trained to guess. So the rule is fixed and shared by Python and Dart (`naming.py`, `naming.dart`, `spec/fixtures/naming.json`):

- **title** = the app bar's title, else the first heading (h1/h2) in reading order, else `Screen k`;
- **id** = a slug of the title (lowercase, non-alphanumerics → `_`, at most 28 characters, prefixed `s_` if it starts with a digit), de-duplicated with `_2`, `_3`.

`"My Orders"` three times gives `my_orders`, `my_orders_2`, `my_orders_3`; `"2-Step Verification"` gives `s_2_step_verification`.

## The changelog: how the spec changed from the first draft

Every row is a decision you may be asked to defend.

| Change | Reason |
|---|---|
| `appbar`, `bottomnav`, `fab` became **screen slots**, not body nodes | They map 1:1 to `Scaffold` parameters; an app bar inside a body is meaningless, so the schema forbids it rather than the renderer guessing. |
| **Defaults omitted** in canonical form | Shorter targets; one spelling per meaning, so exact-match and SFT targets are unambiguous. |
| **Fixed key order**, no whitespace | A unique serialisation; Python and Dart produce byte-identical output. |
| A **closed set of 39 icon names** mapped to Material icons | The model picks from a list instead of inventing names the exporter cannot resolve. `circle` is the generic doodle. |
| `go` allowed on `card`, `text`, `icon`, `avatar`, nav items and `fab` | People draw arrows from any element; list cards opening a detail screen are the most common case. |
| `img.h` is **percent of screen height** (5–100) | Resolution-independent and already quantised for the model. |
| `appbar.icons` (0–4 icon nodes) | Search/menu/cart icons in the top band are very common, in sketches and in RICO. |
| **Limits** (1–8 screens, 1–40 children, list ≤ 50, grid ≤ 60 and 2–4 columns, depth ≤ 10, no repetition inside repetition) | Bounds keep generation short and rendering safe. |
| Strings 1–80 characters, no control characters | Identical escaping across languages; blocks prompt-injected newlines in labels. |

:::gotcha The spec is intentionally lossy
There are no colours, fonts, spacings, image files or custom widgets. The spec describes **structure and content**, not styling: the renderer and exporter apply one consistent Material 3 look. That is an honest scope limit (chapter 18), and it is what makes the language short enough for a 4-billion-parameter model to write reliably.
:::

:::deep Deep dive: why abbreviations like `t`, `c`, `v`
A tokenizer splits text into sub-word pieces. `"children"` might be two or three tokens; `"c"` is one. Because the model writes the spec token by token, and because on-device decode time is proportional to the output length, shaving the key names is a direct latency saving. The cost is readability, paid by the humans who read the Python/Dart code, not by the phone.
:::

:::remember Remember
- A spec = screens, each with **three optional slots** and a **body tree** of **17 node types**.
- **122 tokens** per hand-written screen (144 on RICO screens), **3.9×** fewer than Dart, **2.5×** fewer than pretty JSON.
- **Canonical form** (fixed key order, defaults dropped, no whitespace) makes targets, metrics and Python-versus-Dart tests exact.
- Validation = **JSON Schema + semantic rules**, with six error codes (`json schema dup_id bad_go nesting depth`).
- The spec is **structure only**: no colours, fonts or images, by design.
:::
