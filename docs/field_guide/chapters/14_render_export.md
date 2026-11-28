---
num: 14
part: Part H · Output
title: The renderer and the exporter
lead: One spec, two outputs that must never disagree: a live interactive preview (interpreted) and a real Flutter project (code-generated). How each works, the shared widget table that binds them, and the lint-clean code printer.
---

## One contract, two consumers

![The spec feeds two consumers. They share one widget table and one copy of the helper widgets, so the preview and the exported app behave identically.](figures/fig_spec_flow.svg){w=96%}

Both implementations are written against the **same mapping from spec node to Flutter widget** (`DESIGN.md` §5). That table is the contract between them.

| Spec | Widget |
|---|---|
| `screen` | `Scaffold(appBar?, body: SafeArea(SingleChildScrollView(padding 16, child: body)), bottomNavigationBar?, floatingActionButton?)` |
| `appbar` | `AppBar(leading: IconButton, title: Text, actions: [IconButton…])`; `leading` only when the first icon is `back` or `menu` (Material convention) |
| `bottomnav` | `NavigationBar` (selected = the item whose `go` is this screen); tapping navigates with `replace` |
| `fab` | `FloatingActionButton(child: Icon)` |
| `col` | `Column(stretch, spacing 12)` |
| `row` | `SketchRow` (a `Row` with spacing 8 whose children are `Expanded`, except icons and avatars; it becomes a `Wrap` when icons/avatars (≤ 48 px each) do not fit, or when it has more than 6 items, so nested rows in narrow cards never overflow) |
| `card` | `Card(Padding 12, Column(stretch, spacing 8))`; with `go`, an `InkWell` inside, anti-aliased clip |
| `list` | `Column(stretch, spacing 8, [for i < n: item])` |
| `grid` | `GridOf(columns, count, itemBuilder)` (rows of `Expanded`, **content-sized**) |
| `text` | `h1` `headlineSmall`, `h2` `titleLarge`, body default, `caption` `bodySmall`, `link` a `TextButton`; a non-link with `go` gets an `InkWell` |
| `para` | `Paragraph(lines)`: lorem ipsum with `maxLines` |
| `btn` | primary `FilledButton`, secondary `OutlinedButton`, text `TextButton` |
| `input` | `TextField(OutlineInputBorder, labelText, obscureText if secure, 3–5 lines if multiline)` |
| `check` / `radio` / `switch` | `CheckField` / `RadioField` (the `RadioGroup` API) / `SwitchField` |
| `img` | `PlaceholderImage(heightFactor = h / 100)` |
| `icon` | `IconButton(Icon(Icons.<material id>))` |
| `avatar` | `CircleAvatar(Icon(Icons.person))`; with `go`, an `InkWell(customBorder: CircleBorder())` |
| `divider` / `spacer` | `Divider()` / `SizedBox(height: 24)` |

## The renderer: a direct interpreter

`app/lib/render/spec_renderer.dart` (230 lines) interprets the typed spec with **one `switch` over a sealed class hierarchy**. The preview owns a `Navigator` (screens are routes, so the system back gesture and the app bar's back arrow work) and a `MediaQuery` sized to the preview pane, so `img` heights match a phone.

:::why Why a direct interpreter, not `rfw`
`rfw` (Remote Flutter Widgets, version 1.1.4) was **evaluated and rejected**:
- It needs its own library format *and* a "local widget library" that we would have to write anyway for stateful controls (checkbox, radio, switch) and navigation, so it adds a translation layer (spec → rfw text → widgets) with no gain for a closed 17-type vocabulary.
- **Type safety.** Dart 3 *sealed classes* make the interpreter's `switch` **exhaustive**: add a node type and the code does not compile until both renderer and exporter handle it. rfw's dynamic data model loses that guarantee.
- rfw's strength, pushing UI updates from a server without an app release, does not apply to an offline app.
:::

### Keeping preview and export identical

`lib/render/sketch_widgets.dart` holds the stateful and helper widgets (`CheckField`, `RadioField`, `SwitchField`, `GridOf`, `PlaceholderImage`, `Paragraph`, `SketchRow`, `goTo`, the theme). It is **copied verbatim into every exported project** (`lib/export/sketch_widgets_source.g.dart` is generated from it by `tool/gen.dart`), and **a test fails if the embedded copy drifts**. So a control you tap in the preview *is* the control in the exported app.

:::gotcha Why not `GridView`
`GridView` forces a fixed cell aspect ratio, so card content that is taller than the cell overflows. `GridOf` builds rows of `Expanded` children that are **sized to their content**.
:::

## The exporter: deterministic code generation

`app/lib/export/` is **pure Dart (no Flutter imports)**, so `dart run` tools can use it. `exportProject(spec)` returns a **path → content map, sorted by path**; the same spec always gives the same bytes, so exports can be tested, diffed and cached.

What a project contains:

| File | Purpose |
|---|---|
| `lib/screens/<id>_screen.dart` | one `StatelessWidget` per screen |
| `lib/main.dart` | `MaterialApp` with `routes`: the first screen is `/`, the others `/<id>` |
| `lib/sketch_widgets.dart` | the shared helper widgets (same source as the preview) |
| `test/widget_test.dart` | a generated widget test (it passes in the 11/11 check below) |
| `pubspec.yaml`, `analysis_options.yaml`, `.gitignore`, `README.md` | project plumbing |
| `ui_spec.json` | the canonical spec itself, so the sketch's source of truth travels with the code |
| `android/…` | the Flutter 3.44 Android template as **text files only** |

Real generated code for the login example (`spec/examples/01_login.json`):

```dart
class LoginScreen extends StatelessWidget {
  const LoginScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            spacing: 12,
            children: [
              const PlaceholderImage(heightFactor: 0.2),
              Text('Welcome back', style: Theme.of(context).textTheme.headlineSmall),
              const TextField(decoration: InputDecoration(labelText: 'Email', border: OutlineInputBorder())),
              const TextField(obscureText: true, decoration: InputDecoration(labelText: 'Password', border: OutlineInputBorder())),
              FilledButton(onPressed: () {}, child: const Text('Sign in')),
              TextButton(onPressed: () {}, child: const Text('Forgot password?')),
            ],
          ),
        ),
      ),
    );
  }
}
```

*(The generator's own output is formatted one argument per line; condensed here for space.)*

### The code printer: `const` in the right places

Flutter's lints want `const` wherever a widget can be constant, but **not twice** (`unnecessary_const`). Writing code that satisfies both automatically is a small compiler problem:

- Widgets are first built as a small **expression tree** (`code.dart`) that knows which nodes are **const-capable** (a node is, if all its children are).
- The printer places `const` **only on the outermost const-capable node**: `const TextField(decoration: InputDecoration(...))`, with no `const` repeated inside.
- Lines break in the same **tall style as `dart format`**: one argument per line, trailing commas, 80 columns.

:::why A stricter exported lint level
The exported `analysis_options.yaml` turns on `prefer_const_constructors`, `prefer_const_literals_to_create_immutables` and `prefer_single_quotes` **on top of** `flutter_lints` 6. So "the export passes `flutter analyze` with zero issues" is a *meaningful* claim: it is stricter than a default new Flutter project.
:::

### The Android folder

The Android template is the Flutter 3.44 template reduced to **text files**: the Gradle wrapper jar and scripts are regenerated by the Flutter tool (the template itself gitignores them), and the PNG launcher icons are replaced by a **vector drawable**, which works from Android API 21. The zip stays small and fully text-diffable.

## Verified, and what the verification found

| Check | Result |
|---|---|
| 11 hand-written example apps exported, `flutter pub get` + **`flutter analyze`** (stricter lints) + their **generated `flutter test`** | **11/11 pass both** (Flutter 3.44.0) |
| End-to-end from synthetic sketches (200), render at phone size | **200/200** rendered (rule-based layout), first **20/20** exports pass analyze |
| Python and Dart canonical serializers | byte-identical on all 14 valid fixtures |

Verification caught real bugs, each now covered by a regression test:

- **First export run: 6 of 11 failed.** `const AppBar(...)` is illegal: `AppBar` has no `const` constructor. Fixed in the const-capability table.
- **End-to-end found three render failures** (197/200 at first): a *secure multi-line* input tripped a Flutter assertion; a 15-item row overflowed. Fixed in renderer **and** exporter; the row fix is the `SketchRow` wrap rule above, which was found end to end on a synthetic photo.

:::viva Viva
**Why interpret the spec for the preview instead of compiling it?** There is no Dart compiler on the phone; an interpreter over a typed spec runs instantly and offline. The exported code is the *compiled* route, for when the user wants the project.

**How do you know the preview matches the exported app?** Both implement one widget table, and the helper widgets are literally the same source file, enforced by a test that fails if the embedded copy drifts.

**How is exported code guaranteed to compile?** It is generated from a closed vocabulary by deterministic templates, then verified: all 11 example exports pass `flutter analyze` with stricter lints and their generated tests; and the end-to-end script re-analyzes a sample of exports from synthetic sketches (20/20).
:::

:::remember Remember
- **One widget table** binds preview (interpreter) and export (generator); **`sketch_widgets.dart` is copied verbatim** and a test guards the copy.
- **Sealed classes** make the interpreter's `switch` exhaustive; `rfw` was rejected (extra layer, loses type safety, offline).
- Export = **pure Dart, deterministic** path→content map; the printer puts `const` only on the **outermost** const-capable node.
- Exports pass **`flutter analyze` with stricter lints**: **11/11**, plus their tests 11/11.
- `GridOf` and `SketchRow` exist because `GridView` overflows and nested rows overflow.
:::
