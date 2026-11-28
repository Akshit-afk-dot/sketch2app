"""Figures for the field guide: diagrams drawn as SVG and charts plotted from the repo's own result files.

Every plotted number is read from docs/results/*.json, docs/data_report.md, or the training histories under
S2A_DATA_ROOT, never typed in, so a chart cannot disagree with docs/results.md. Run through build.py, or alone:

    D:/sketch2app-data/docs-venv/Scripts/python.exe docs/field_guide/figs.py
"""

from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RESULTS = REPO / "docs" / "results"
DATA_REPORT = REPO / "docs" / "data_report.md"
DATA_ROOT = Path(os.environ.get("S2A_DATA_ROOT", "D:/sketch2app-data"))

# Palette = the guide's stylesheet (the app's ink-blue seed).
INK, MUTED, FAINT, LINE = "#1c2033", "#5a6078", "#8a90a6", "#d9dce8"
ACCENT, ACCENT_DARK, ACCENT_SOFT = "#3B5BDB", "#2b44a8", "#e8edff"
GREEN, GREEN_BG = "#2f9e6b", "#e9f7f0"
AMBER, AMBER_BG = "#d97a00", "#fff4de"
PURPLE, PURPLE_BG = "#7a4bd1", "#f1eafc"
TEAL, TEAL_BG = "#17899e", "#e4f5f8"
GREY_BG, GREY_LINE = "#f0f1f6", "#6b7186"
RED, RED_BG = "#c2410c", "#fde9e0"
BAR_GREY = "#aab0c6"

FONT = "Segoe UI, Arial, sans-serif"
MONO = "Cascadia Mono, Consolas, monospace"


def esc(s: object) -> str:
    return html.escape(str(s), quote=False)


class Svg:
    """A tiny SVG writer: boxes, text, arrows. Units are pixels of the viewBox."""

    def __init__(self, w: float, h: float) -> None:
        self.w, self.h = w, h
        self.parts: list[str] = []

    def raw(self, s: str) -> None:
        self.parts.append(s)

    def rect(self, x: float, y: float, w: float, h: float, fill: str = "#fff", stroke: str = INK, sw: float = 1.4,
             rx: float = 8, dash: str = "") -> None:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.raw(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def circle(self, cx: float, cy: float, r: float, fill: str = "#fff", stroke: str = INK, sw: float = 1.4,
               dash: str = "") -> None:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.raw(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}"{d}/>')

    def text(self, x: float, y: float, s: str, size: float = 12, weight: int = 400, fill: str = INK,
             anchor: str = "start", family: str = FONT, italic: bool = False) -> None:
        st = ' font-style="italic"' if italic else ""
        self.raw(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
                 f'fill="{fill}" text-anchor="{anchor}"{st}>{esc(s)}</text>')

    def mono_block(self, x: float, y: float, rows: list[str], size: float = 10, lh: float = 1.38,
                   fill: str = INK) -> None:
        for i, r in enumerate(rows):
            self.text(x, y + i * size * lh, r, size=size, fill=fill, family=MONO)

    def line(self, x1: float, y1: float, x2: float, y2: float, stroke: str = INK, sw: float = 1.4,
             dash: str = "", arrow: bool = False) -> None:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        m = ' marker-end="url(#ah)"' if arrow else ""
        self.raw(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
                 f'stroke-width="{sw}"{d}{m}/>')

    def arrow(self, x1: float, y1: float, x2: float, y2: float, stroke: str = INK, sw: float = 1.5,
              dash: str = "") -> None:
        self.line(x1, y1, x2, y2, stroke=stroke, sw=sw, dash=dash, arrow=True)

    def path(self, d: str, stroke: str = INK, sw: float = 1.5, fill: str = "none", dash: str = "",
             arrow: bool = False) -> None:
        da = f' stroke-dasharray="{dash}"' if dash else ""
        m = ' marker-end="url(#ah)"' if arrow else ""
        self.raw(f'<path d="{d}" stroke="{stroke}" stroke-width="{sw}" fill="{fill}"{da}{m} stroke-linejoin="round" '
                 f'stroke-linecap="round"/>')

    def node(self, x: float, y: float, w: float, h: float, title: str, sub: list[str] | None = None,
             kind: str = "det", size: float = 12.5) -> None:
        """A pipeline box. kind: ml (learned), det (deterministic code), io (data), twin (fallback), ok, warn, purple."""
        fill, stroke, dash, tcol = {
            "ml": (ACCENT_SOFT, ACCENT, "", ACCENT_DARK),
            "det": (GREY_BG, GREY_LINE, "", INK),
            "io": ("#ffffff", INK, "", INK),
            "twin": ("#ffffff", GREY_LINE, "5 4", MUTED),
            "warn": (AMBER_BG, AMBER, "", INK),
            "ok": (GREEN_BG, GREEN, "", INK),
            "purple": (PURPLE_BG, PURPLE, "", INK),
            "bad": (RED_BG, RED, "", INK),
        }[kind]
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=1.8 if kind == "ml" else 1.4, dash=dash)
        subs = sub or []
        sub_size = size - 1.5
        total = size * 1.2 + len(subs) * sub_size * 1.32
        ty = y + (h - total) / 2 + size * 0.92
        self.text(x + w / 2, ty, title, size=size, weight=600, fill=tcol, anchor="middle")
        for i, s in enumerate(subs):
            self.text(x + w / 2, ty + size * 0.32 + (i + 1) * sub_size * 1.32, s, size=sub_size, fill=MUTED,
                      anchor="middle")

    def save(self, path: Path) -> None:
        def marker(i: str, color: str) -> str:
            return (f'<marker id="ah{i}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" '
                    f'orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{color}"/></marker>')
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w:.0f} {self.h:.0f}" '
                f'width="{self.w:.0f}" height="{self.h:.0f}"><defs>{marker("", INK)}</defs>')
        path.write_text(head + "".join(self.parts) + "</svg>", encoding="utf-8")


def legend(s: Svg, x: float, y: float, items: list[tuple[str, str]]) -> None:
    look = {
        "ml": (ACCENT_SOFT, ACCENT, ""), "det": (GREY_BG, GREY_LINE, ""), "io": ("#fff", INK, ""),
        "twin": ("#fff", GREY_LINE, "5 4"), "warn": (AMBER_BG, AMBER, ""), "ok": (GREEN_BG, GREEN, ""),
        "purple": (PURPLE_BG, PURPLE, ""),
    }
    cx = x
    for kind, label in items:
        f, st, dash = look[kind]
        s.rect(cx, y, 18, 12, fill=f, stroke=st, rx=3, dash=dash, sw=1.3)
        s.text(cx + 25, y + 10.5, label, size=10.5, fill=MUTED)
        cx += 25 + 5.6 * len(label) + 22


# ====================================================================================== diagrams
def fig_contracts(out: Path) -> None:
    s = Svg(760, 372)
    cols = [
        ("ink.v1", "strokes", ACCENT, ACCENT_SOFT, [
            '{"v":1,', ' "strokes":[', '  {"id":0,"tool":"pen",', '   "pts":[[40,52,0],[41,53,16],…]},',
            '  {"id":1, … }],', ' "frames":[{"id":0,', '   "box":[0,0,360,760]}]}'],
         "canvas · photo vectorizer · synthetic sketcher", "recognizers"),
        ("elements.v1", "what is on the sketch", TEAL, TEAL_BG, [
            '{"v":1,"frames":[…],', ' "elements":[{"id":1,', '   "type":"input",', '   "box":[24,190,312,52],',
            '   "strokes":[4,5],', '   "text":"Email","score":0.97}],', ' "arrows":[{"tail":…,"head":…}]}'],
         "recognizer + ML Kit", "layout stage"),
        ("ui_spec.v1", "the app tree", GREEN, GREEN_BG, [
            '{"v":1,"screens":[', ' {"id":"login","title":"Login",', '  "body":{"t":"col","c":[',
            '   {"t":"input","label":"Email"},', '   {"t":"btn","label":"Sign in",', '    "go":"home"}]}}]}', ""],
         "layout (rules or LLM)", "preview · exporter"),
    ]
    for i, (name, sub, col, bg, snippet, prod, cons) in enumerate(cols):
        x = 14 + i * 252
        s.rect(x, 18, 232, 232, fill="#fff", stroke=col, sw=1.8, rx=10)
        s.rect(x, 18, 232, 38, fill=bg, stroke=col, sw=1.8, rx=10)
        s.rect(x, 38, 232, 18, fill=bg, stroke="none", sw=0, rx=0)
        s.text(x + 14, 42, name, size=15, weight=700, fill=col, family=MONO)
        s.text(x + 218, 42, sub, size=11, fill=MUTED, anchor="end")
        s.mono_block(x + 12, 78, snippet, size=10)
        s.text(x + 116, 276, "written by", size=10, fill=FAINT, anchor="middle")
        s.text(x + 116, 291, prod, size=11.5, weight=600, fill=INK, anchor="middle")
        s.text(x + 116, 312, "read by", size=10, fill=FAINT, anchor="middle")
        s.text(x + 116, 327, cons, size=11.5, weight=600, fill=INK, anchor="middle")
        if i < 2:
            s.arrow(x + 236, 134, x + 262, 134, stroke=INK, sw=2.2)
    s.text(380, 362, "Each arrow is a document that can be saved, diffed, validated against its JSON Schema and replayed.",
           size=11, fill=MUTED, anchor="middle", italic=True)
    s.save(out / "fig_contracts.svg")


def fig_vectorizer(out: Path) -> None:
    steps = [
        ("Decode", ["EXIF applied,", "grayscale"]), ("Downscale", ["long side", "≤ 1280 px"]),
        ("Find paper", ["Otsu on an", "8 px grid"]), ("Threshold", ["Bradley–Roth", "15% / 16 levels"]),
        ("Clean", ["3×3 majority,", "specks, blobs"]), ("Ruled lines", ["profile, grid", "fit, erase"]),
        ("Thin", ["Zhang–Suen", "1-px skeleton"]), ("Trace", ["pixel graph,", "junction nodes"]),
        ("Prune spurs", ["shorter than", "one pen width"]), ("Join", ["straight through", "junctions < 45°"]),
        ("Simplify", ["Ramer–", "Douglas–Peucker"]), ("Order + time", ["reading order,", "synthetic t"]),
    ]
    s = Svg(760, 292)
    bw, bh, gap = 114, 70, 12
    x0 = 12
    for i, (t, sub) in enumerate(steps):
        row, col = divmod(i, 6)
        x, y = x0 + col * (bw + gap), 18 + row * 112
        s.node(x, y, bw, bh, t, sub, kind="det", size=12)
        s.circle(x + 12, y + 12, 9, fill=ACCENT, stroke=ACCENT, sw=0)
        s.text(x + 12, y + 16, str(i + 1), size=10, weight=700, fill="#fff", anchor="middle")
        if col < 5:
            s.arrow(x + bw + 1, y + bh / 2, x + bw + gap - 1, y + bh / 2)
    # elbow from the end of row 1 to the start of row 2
    s.path(f"M{x0 + 5 * (bw + gap) + bw / 2:.1f} 88 V101 H{x0 + bw / 2:.1f} V{130 - 1}", arrow=True)
    s.text(748, 232, "→ pseudo-strokes (ink.v1): the recognizer's input", size=12, weight=600, fill=ACCENT_DARK,
           anchor="end")
    s.text(12, 232, "photo pixels in", size=11, fill=MUTED)
    s.text(380, 270, "Pure Dart and deterministic: the same code runs in the app and in the training-data tool.", size=11,
           fill=MUTED, anchor="middle", italic=True)
    s.save(out / "fig_vectorizer.svg")


def fig_recognizer(out: Path) -> None:
    s = Svg(760, 520)
    s.node(280, 8, 200, 46, "S strokes of one sketch", ["each a list of (x, y, t)"], "io")
    s.node(70, 84, 290, 62, "Shape: 32 points × (x, y, dx, dy)", ["relative to the stroke's own box", "→ 1-D CNN ×3 + mean/max pool → 256"], "ml", 12)
    s.node(400, 84, 290, 62, "Geometry: 16 numbers", ["centre, size, closure, straightness,", "duration, pause, start/end → MLP → 64"], "ml", 12)
    s.arrow(380, 54, 215, 84)
    s.arrow(380, 54, 545, 84)
    s.node(160, 176, 440, 56, "Concatenate → Linear → one 192-d vector per stroke",
           ["+ sinusoidal position (centre, size) and drawing-order encodings"], "ml", 12.5)
    s.arrow(215, 146, 300, 176)
    s.arrow(545, 146, 460, 176)
    s.node(110, 262, 540, 64, "Transformer encoder × 4", ["pre-norm · 6 heads · FFN 768 · GELU", "every stroke attends to every other stroke"], "ml", 13.5)
    s.arrow(380, 232, 380, 262)
    heads = [
        (40, "Stroke class", ["frame · text · shape · arrow"], "4 logits"),
        (280, "Element type", ["18 types + NONE"], "19 logits"),
        (520, "Affinity", ["q·kᵀ / √64, symmetrised"], "S × S matrix"),
    ]
    for x, t, sub, shape in heads:
        s.node(x, 360, 200, 62, t, sub + [shape], "purple", 12.5)
        s.arrow(380, 326, x + 100, 360)
    s.node(110, 456, 540, 52, "Decoder: average-linkage clustering (threshold 0.5)",
           ["type vote per group · box = union of strokes · arrows from farthest points → elements.v1"], "det", 12)
    for x, *_ in heads:
        s.arrow(x + 100, 422, 380, 456)
    s.save(out / "fig_recognizer.svg")


def fig_clustering(out: Path) -> None:
    s = Svg(760, 292)
    # two panels
    for px, title, verdict, vcol, vbg in (
        (10, "Connected components (threshold 0.5)", "✗ one confident wrong pair glues two elements", RED, RED_BG),
        (390, "Average linkage (what we use)", "✓ average affinity A↔B = 0.14 < 0.5: stay separate", GREEN, GREEN_BG),
    ):
        s.rect(px, 8, 360, 276, fill="#fff", stroke=LINE, rx=10)
        s.text(px + 180, 32, title, size=13, weight=700, fill=INK, anchor="middle")
        a = [(px + 70, 100), (px + 118, 150), (px + 72, 188)]
        b = [(px + 250, 100), (px + 302, 148), (px + 252, 188)]
        for grp, col in ((a, ACCENT), (b, PURPLE)):
            for i in range(3):
                for j in range(i + 1, 3):
                    s.line(grp[i][0], grp[i][1], grp[j][0], grp[j][1], stroke=GREEN, sw=2.2)
        s.line(a[1][0], a[1][1], b[0][0], b[0][1], stroke=RED, sw=2.6, dash="")
        s.text(px + 150, 111, "0.9 (wrong)", size=10.5, weight=700, fill=RED, anchor="middle")
        for grp, col in ((a, ACCENT), (b, PURPLE)):
            for (cx, cy) in grp:
                s.circle(cx, cy, 9, fill=col, stroke="#fff", sw=2)
        s.text(px + 70, 222, "element A (3 strokes)", size=10.5, fill=ACCENT_DARK, anchor="middle")
        s.text(px + 270, 222, "element B (3 strokes)", size=10.5, fill=PURPLE, anchor="middle")
        if px == 10:
            s.rect(px + 38, 62, 276, 138, fill="none", stroke=RED, sw=2.2, rx=22, dash="6 4")
            s.text(px + 180, 80, "merged into ONE element", size=11, weight=700, fill=RED, anchor="middle")
        else:
            s.rect(px + 36, 70, 124, 126, fill="none", stroke=GREEN, sw=2.2, rx=20, dash="6 4")
            s.rect(px + 214, 70, 124, 126, fill="none", stroke=GREEN, sw=2.2, rx=20, dash="6 4")
            s.text(px + 180, 252, "(0.9 + 8 × 0.05) / 9 = 0.14", size=10.5, fill=MUTED, anchor="middle", family=MONO)
        s.rect(px + 14, 236 if px == 10 else 258, 332, 24 if px == 10 else 20, fill=vbg, stroke=vcol, sw=1.2, rx=6)
        s.text(px + 180, 252 if px == 10 else 272, verdict, size=11.5, weight=600, fill=vcol, anchor="middle")
    s.save(out / "fig_clustering.svg")


def fig_data_pipeline(out: Path) -> None:
    s = Svg(760, 520)
    s.node(210, 8, 340, 52, "RICO semantic annotations", ["66,261 real Android screens (JSON only; never committed)"], "io")
    s.node(210, 92, 340, 58, "Convert to UI specs", ["filters · XY-cut layout recovery · sanitize", "→ 42,313 valid specs"], "det")
    s.node(210, 182, 340, 70, "Synthetic sketch generator", ["own layout · legend shapes · pen noise · Hershey fonts",
                                                             "legend-coverage augmentation · splits by app", "→ 42,266 labelled sketches"], "det")
    s.arrow(380, 60, 380, 92)
    s.arrow(380, 150, 380, 182)
    cols = [
        (14, "Train the ink recognizer", ["PyTorch · AdamW · 12 epochs", "model chosen by val typed F1"], "Ink model", ["1.98 M params · 8.05 MiB ONNX"]),
        (266, "Render as photos + vectorize", ["paper · light · perspective · blur · noise", "the app's own Dart vectorizer"], "Photo model", ["ink model fine-tuned on 24k photos"]),
        (518, "Build LLM examples", ["element lists + the recognizer's", "measured errors (20% clean)"], "Layout LLMs", ["Gemma 4 E4B + LoRA", "Qwen3.5-0.8B + LoRA"]),
    ]
    for x, t, sub, mt, msub in cols:
        s.node(x, 286, 228, 72, t, sub, "det", 12)
        s.arrow(380, 252, x + 114, 286)
        s.node(x, 398, 228, 66, mt, msub, "ml", 13)
        s.arrow(x + 114, 358, x + 114, 398)
    legend(s, 150, 490, [("io", "data source"), ("det", "programmatic step"), ("ml", "trained model shipped or evaluated")])
    s.save(out / "fig_data_pipeline.svg")


def fig_layout_flow(out: Path) -> None:
    s = Svg(760, 330)
    y1, y2, h = 18, 150, 54
    s.node(8, y1, 98, h, "Element list", [], "io", 12)
    s.node(126, y1, 98, h, "Build prompt", ["trained format"], "det", 12)
    s.node(244, y1, 112, h, "LLM, T = 0.3", ["attempt 1"], "ml", 12.5)
    s.node(376, y1, 128, h, "Repair → validate", ["strip, close, drop"], "det", 12)
    s.node(524, y1, 74, h, "valid?", [], "warn", 13)
    s.arrow(106, y1 + h / 2, 126, y1 + h / 2)
    s.arrow(224, y1 + h / 2, 244, y1 + h / 2)
    s.arrow(356, y1 + h / 2, 376, y1 + h / 2)
    s.arrow(504, y1 + h / 2, 524, y1 + h / 2)
    s.node(244, y2, 112, h, "LLM, T = 0", ["attempt 2 (greedy)"], "ml", 12.5)
    s.node(376, y2, 128, h, "Repair → validate", [], "det", 12)
    s.node(524, y2, 74, h, "valid?", [], "warn", 13)
    s.path(f"M561 {y1 + h} V{y1 + h + 28} H300 V{y2}", arrow=True)
    s.text(430, y1 + h + 22, "no", size=11, weight=700, fill=AMBER)
    s.arrow(356, y2 + h / 2, 376, y2 + h / 2)
    s.arrow(504, y2 + h / 2, 524, y2 + h / 2)
    s.node(640, 84, 112, 56, "UI spec", ["valid by construction"], "ok", 13)
    s.path(f"M598 {y1 + h / 2} H619 V112 H640", arrow=True)
    s.text(601, y1 + h / 2 - 5, "yes", size=10.5, weight=700, fill=GREEN)
    s.path(f"M598 {y2 + h / 2} H619 V112", arrow=False)
    s.text(601, y2 + h / 2 - 5, "yes", size=10.5, weight=700, fill=GREEN)
    s.node(640, 252, 112, 62, "Rule-based layout", ["the twin · always valid"], "twin", 12)
    s.path(f"M561 {y2 + h} V279 H640", arrow=True)
    s.text(553, 252, "no, or 30 s timeout", size=10.5, weight=700, fill=RED, anchor="end")
    s.arrow(696, 252, 696, 140)
    s.text(8, 316, "Each repair is logged; the debug overlay shows which fixes fired and how many attempts it took.", size=11,
           fill=MUTED, italic=True)
    s.save(out / "fig_layout_flow.svg")


def fig_spec_flow(out: Path) -> None:
    s = Svg(760, 320)
    s.node(14, 120, 150, 80, "UI spec", ["validated JSON tree", "17 node types"], "ok", 14)
    s.node(250, 24, 210, 70, "Renderer", ["interpreter: one switch over", "a sealed class hierarchy"], "det", 13)
    s.node(520, 24, 226, 70, "Live preview", ["Navigator · MediaQuery · phone mockup"], "ok", 13)
    s.node(250, 226, 210, 70, "Exporter", ["pure Dart, deterministic;", "const-aware code printer"], "det", 13)
    s.node(520, 226, 226, 70, "Flutter project (.zip)", ["passes flutter analyze (stricter lints)"], "ok", 13)
    s.node(290, 124, 330, 72, "Shared widget table + sketch_widgets.dart", ["copied verbatim into every export;", "a test fails if the copy drifts"], "purple", 12.5)
    s.arrow(164, 150, 250, 70)
    s.arrow(164, 170, 250, 250)
    s.arrow(460, 59, 520, 59)
    s.arrow(460, 261, 520, 261)
    s.line(355, 124, 355, 94, stroke=PURPLE, sw=1.6, dash="4 3")
    s.line(355, 196, 355, 226, stroke=PURPLE, sw=1.6, dash="4 3")
    s.save(out / "fig_spec_flow.svg")


def _tree(s: Svg, ox: float, nodes: dict[str, tuple[float, float, str]], edges: list[tuple[str, str]],
          style: dict[str, str]) -> None:
    for a, b in edges:
        xa, ya, _ = nodes[a]
        xb, yb, _ = nodes[b]
        s.line(ox + xa, ya + 11, ox + xb, yb - 11, stroke=LINE if style.get(b) == "ghost" else GREY_LINE, sw=1.4)
    for key, (x, y, label) in nodes.items():
        st = style.get(key, "n")
        fill, stroke, dash, col = {
            "n": (ACCENT_SOFT, ACCENT, "", ACCENT_DARK), "relabel": (AMBER_BG, AMBER, "", INK),
            "gone": (RED_BG, RED, "4 3", RED), "ghost": ("#fff", LINE, "4 3", FAINT),
        }[st]
        w = 8 + 6.1 * len(label)
        s.rect(ox + x - w / 2, y - 12, w, 24, fill=fill, stroke=stroke, sw=1.5, rx=12, dash=dash)
        s.text(ox + x, y + 4, label, size=11, weight=600, fill=col, anchor="middle")


def fig_tree_edit(out: Path) -> None:
    s = Svg(760, 330)
    base = {"app": (200, 54, "app"), "screen": (200, 94, "screen"), "appbar": (80, 144, "appbar"),
            "body": (240, 144, "body"), "col": (240, 184, "col")}
    gold = dict(base)
    gold.update({"t": (126, 244, "text:h1"), "i1": (196, 244, "input"), "i2": (266, 244, "input"), "b": (336, 244, "btn:primary")})
    pred = dict(base)
    pred.update({"t": (156, 244, "text:body"), "i1": (240, 244, "input"), "b": (324, 244, "btn:primary")})
    edges_g = [("app", "screen"), ("screen", "appbar"), ("screen", "body"), ("body", "col"), ("col", "t"), ("col", "i1"),
               ("col", "i2"), ("col", "b")]
    edges_p = [("app", "screen"), ("screen", "appbar"), ("screen", "body"), ("body", "col"), ("col", "t"), ("col", "i1"),
               ("col", "b")]
    for ox, title in ((6, "Gold spec tree: 9 nodes"), (386, "Predicted spec tree: 8 nodes")):
        s.rect(ox, 8, 366, 268, fill="#fff", stroke=LINE, rx=10)
        s.text(ox + 183, 30, title, size=13, weight=700, anchor="middle")
    _tree(s, 6, gold, edges_g, {"t": "relabel", "i2": "gone"})
    _tree(s, 386, pred, edges_p, {"t": "relabel"})
    s.text(6 + 183, 268, "dashed red = deleted in the prediction", size=10, fill=RED, anchor="middle")
    s.text(386 + 183, 268, "amber = relabelled (h1 → body)", size=10, fill=AMBER, anchor="middle")
    s.rect(6, 286, 748, 36, fill=ACCENT_SOFT, stroke=ACCENT, sw=1.2, rx=8)
    s.text(380, 309, "2 edits (1 relabel + 1 delete)  ⇒  TED = 2  ⇒  similarity = 1 − 2 / max(9, 8) = 1 − 2/9 = 0.778",
           size=12.5, weight=600, fill=ACCENT_DARK, anchor="middle")
    s.save(out / "fig_tree_edit.svg")


# ======================================================================================== charts
def _axis_frame(s: Svg, x0: float, y0: float, w: float, h: float, vmin: float, vmax: float, ticks: list[float],
                fmt: str = "{:.1f}") -> None:
    for t in ticks:
        y = y0 + h - (t - vmin) / (vmax - vmin) * h
        s.line(x0, y, x0 + w, y, stroke=LINE, sw=1)
        s.text(x0 - 8, y + 4, fmt.format(t), size=10.5, fill=FAINT, anchor="end")


def chart_tokens(out: Path) -> None:
    d = json.loads((RESULTS / "spec_tokens.json").read_text(encoding="utf-8"))["summary"]
    g, q = d["gemma-4-E2B-it"], d["qwen3.5-0.8B"]
    rows = [("Canonical spec", 1.0, 1.0), ("Pretty-printed JSON", g["pretty_over_canonical"], q["pretty_over_canonical"]),
            ("Direct Dart", g["dart_over_canonical"], q["dart_over_canonical"])]
    s = Svg(760, 250)
    x0, w = 170, 540
    vmax = 4.5
    for i, (lab, vg, vq) in enumerate(rows):
        y = 36 + i * 64
        s.text(x0 - 12, y + 24, lab, size=12.5, weight=600, anchor="end")
        for j, (v, col, name) in enumerate(((vg, ACCENT, "Gemma 4 tokenizer"), (vq, BAR_GREY, "Qwen3.5 tokenizer"))):
            by = y + j * 22
            s.rect(x0, by, w * v / vmax, 17, fill=col, stroke="none", sw=0, rx=3)
            s.text(x0 + w * v / vmax + 7, by + 13, f"{v:.1f}×", size=11.5, weight=700, fill=INK)
    s.rect(x0, 232 - 14, 12, 10, fill=ACCENT, stroke="none", sw=0, rx=2)
    s.text(x0 + 18, 227, "Gemma 4 tokenizer", size=10.5, fill=MUTED)
    s.rect(x0 + 140, 218, 12, 10, fill=BAR_GREY, stroke="none", sw=0, rx=2)
    s.text(x0 + 158, 227, "Qwen3.5 tokenizer", size=10.5, fill=MUTED)
    s.text(740, 227, "tokens relative to the canonical spec", size=10.5, fill=FAINT, anchor="end", italic=True)
    s.save(out / "chart_tokens.svg")


def chart_per_type(out: Path) -> None:
    h = json.loads((RESULTS / "recognizer_heuristic_test.json").read_text(encoding="utf-8"))["per_type"]
    o = json.loads((RESULTS / "recognizer_onnx_test.json").read_text(encoding="utf-8"))["per_type"]
    types = list(h.keys())
    half = (len(types) + 1) // 2
    s = Svg(760, 292)
    for c, group in enumerate((types[:half], types[half:])):
        x0 = 6 + c * 380
        for i, t in enumerate(group):
            y = 14 + i * 29
            s.text(x0 + 66, y + 18, t, size=11.5, weight=600, anchor="end")
            for j, (src, col) in enumerate(((h, BAR_GREY), (o, ACCENT))):
                v = src[t]["type_accuracy"] or 0.0
                by = y + j * 12
                s.rect(x0 + 74, by, 244 * v, 10, fill=col, stroke="none", sw=0, rx=2)
                s.text(x0 + 74 + 244 * v + 5, by + 9, f"{v * 100:.0f}%" if v >= 0.995 or v < 0.1 else f"{v * 100:.1f}%",
                       size=9.5, fill=MUTED)
    s.rect(560, 276, 11, 9, fill=BAR_GREY, stroke="none", sw=0, rx=2)
    s.text(576, 284, "rule-based", size=10, fill=MUTED)
    s.rect(650, 276, 11, 9, fill=ACCENT, stroke="none", sw=0, rx=2)
    s.text(666, 284, "learned model", size=10, fill=MUTED)
    s.save(out / "chart_per_type.svg")


def _line_chart(out: Path, name: str, xs: list[float], series: list[tuple[str, list[float], str]], ymin: float,
                ymax: float, ticks: list[float], xlabel: str, xfmt: str = "{:.0f}", note: str = "") -> None:
    s = Svg(760, 280)
    x0, y0, w, h = 60, 22, 670, 190
    _axis_frame(s, x0, y0, w, h, ymin, ymax, ticks, "{:.2f}")
    xmin, xmax = min(xs), max(xs)
    for x in xs:
        px = x0 + (x - xmin) / (xmax - xmin) * w if xmax > xmin else x0
        s.line(px, y0 + h, px, y0 + h + 4, stroke=FAINT, sw=1)
        s.text(px, y0 + h + 17, xfmt.format(x), size=10.5, fill=FAINT, anchor="middle")
    s.text(x0 + w / 2, y0 + h + 36, xlabel, size=11, fill=MUTED, anchor="middle")
    for k, (label, ys, col) in enumerate(series):
        pts = [(x0 + (x - xmin) / (xmax - xmin) * w, y0 + h - (y - ymin) / (ymax - ymin) * h) for x, y in zip(xs, ys)]
        s.path("M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in pts), stroke=col, sw=2.6)
        for px, py in pts:
            s.circle(px, py, 3.8, fill="#fff", stroke=col, sw=2)
        px, py = pts[-1]
        s.text(px - 6, py - 10 - 0 * k, f"{ys[-1]:.3f}", size=11, weight=700, fill=col, anchor="end")
        s.rect(x0 + 10 + k * 190, 4, 12, 4, fill=col, stroke="none", sw=0, rx=2)
        s.text(x0 + 28 + k * 190, 10, label, size=10.5, fill=MUTED)
    if note:
        s.text(x0 + w, y0 + h + 36, note, size=10, fill=FAINT, anchor="end", italic=True)
    s.save(out / name)


def chart_training_curve(out: Path) -> None:
    p = DATA_ROOT / "runs" / "recognizer" / "v1" / "history.json"
    if not p.exists():
        return
    hist = json.loads(p.read_text(encoding="utf-8"))
    xs = [h["epoch"] + 1 for h in hist]
    _line_chart(out, "chart_training_curve.svg", xs, [("typed F1 (validation)", [h["val_typed_f1"] for h in hist], ACCENT),
                                                    ("any-type F1", [h["val_any_f1"] for h in hist], BAR_GREY)],
                0.7, 1.0, [0.7, 0.8, 0.9, 1.0], "epoch")


def chart_qwen_curve(out: Path) -> None:
    p = DATA_ROOT / "runs" / "layout" / "qwen35-0.8b-lora-v1" / "val_history.json"
    if not p.exists():
        return
    hist = json.loads(p.read_text(encoding="utf-8"))
    xs = [h["step"] for h in hist]
    _line_chart(out, "chart_qwen_curve.svg", xs, [("tree similarity (32 val specs)", [h["tree_similarity"] for h in hist], ACCENT),
                                                ("JSON valid", [h["json_valid"] for h in hist], BAR_GREY)],
                0.3, 1.0, [0.4, 0.6, 0.8, 1.0], "optimiser step", note="a check every 50 steps")


def _table_rows(section_start: str) -> list[tuple[str, int]]:
    text = DATA_REPORT.read_text(encoding="utf-8")
    i = text.index(section_start)
    rows = []
    for line in text[i:].splitlines()[1:]:
        m = re.match(r"\|\s*([A-Za-z_]+)\s*\|\s*([\d,]+)\s*\|\s*$", line)
        if m:
            rows.append((m.group(1), int(m.group(2).replace(",", ""))))
        elif rows and not line.startswith("|"):
            break
    return rows


def _hbars(out: Path, name: str, rows: list[tuple[str, int]], color: str, row_h: float, label_w: float,
           top: float = 14) -> None:
    vmax = max(v for _, v in rows)
    h = top + row_h * len(rows) + 10
    s = Svg(760, h)
    bw = 760 - label_w - 110
    for i, (lab, v) in enumerate(rows):
        y = top + i * row_h
        s.text(label_w - 8, y + row_h * 0.68, lab, size=11.5, weight=600, anchor="end")
        s.rect(label_w, y + 2, max(2.0, bw * v / vmax), row_h - 5, fill=color, stroke="none", sw=0, rx=3)
        s.text(label_w + bw * v / vmax + 6, y + row_h * 0.68, f"{v:,}", size=11, weight=600, fill=MUTED)
    s.save(out / name)


def chart_rico_funnel(out: Path) -> None:
    rows = _table_rows("| Outcome | Screens |")
    if rows:
        _hbars(out, "chart_rico_funnel.svg", rows, ACCENT, 26, 96)


def chart_elements(out: Path) -> None:
    rows = _table_rows("| Element | Count |")
    if rows:
        _hbars(out, "chart_elements.svg", rows, TEAL, 19, 96, top=8)


def chart_recognizer_f1(out: Path) -> None:
    def f1(name: str) -> float:
        return float(json.loads((RESULTS / name).read_text(encoding="utf-8"))["detection_typed"]["f1"])
    groups = [
        ("Pen ink (1,000 synthetic test sketches)", [("Rule-based", f1("recognizer_heuristic_test.json"), BAR_GREY),
                                                      ("Learned model", f1("recognizer_onnx_test.json"), ACCENT)]),
        ("Photos (995 synthetic test photos)", [("Rule-based", f1("recognizer_heuristic_photo_test.json"), BAR_GREY),
                                                 ("Ink model, zero-shot", f1("recognizer_onnx_photo_test.json"), AMBER),
                                                 ("Photo model", f1("recognizer_onnx_photomodel_photo_test.json"), ACCENT)]),
    ]
    s = Svg(760, 290)
    x0, y0, w, h = 54, 20, 690, 186
    _axis_frame(s, x0, y0, w, h, 0, 1, [0, 0.25, 0.5, 0.75, 1.0], "{:.2f}")
    bar_w, gap = 62, 14
    gx = x0 + 24
    for title, bars in groups:
        gw = len(bars) * bar_w + (len(bars) - 1) * gap
        for k, (lab, v, col) in enumerate(bars):
            bx = gx + k * (bar_w + gap)
            by = y0 + h - v * h
            s.rect(bx, by, bar_w, v * h, fill=col, stroke="none", sw=0, rx=4)
            s.text(bx + bar_w / 2, by - 6, f"{v:.3f}", size=12, weight=700, anchor="middle")
            s.text(bx + bar_w / 2, y0 + h + 15, lab.split(",")[0].replace("Rule-based", "Rules"), size=10, fill=MUTED, anchor="middle")
            if "zero-shot" in lab:
                s.text(bx + bar_w / 2, y0 + h + 27, "zero-shot", size=10, fill=MUTED, anchor="middle")
        s.text(gx + gw / 2, y0 + h + 50, title, size=11.5, weight=600, anchor="middle")
        gx += gw + 70
    s.text(740, 14, "typed element F1 (IoU ≥ 0.5 and the right type)", size=10.5, fill=FAINT, anchor="end", italic=True)
    s.save(out / "chart_recognizer_f1.svg")


def chart_paired(out: Path) -> None:
    """Forest plot: each method's paired difference from the rules (same samples), with its 95% bootstrap interval."""
    rows: list[tuple[str, str, dict[str, object] | None, tuple[str, bool] | None]] = []
    for inp, title in (("gold", "Gold element lists"), ("recognizer", "Recognizer output")):
        p = RESULTS / f"layout_paired_{inp}_test.json"
        if not p.exists():
            return
        r = json.loads(p.read_text(encoding="utf-8"))
        rows.append(("header", f"{title}: {r['meta']['samples']} samples, the same for every method", None, None))
        for name, label, col in (("finetuned_gemma4_e4b", "Gemma 4 E4B + LoRA", ACCENT),
                                 ("finetuned_qwen", "Qwen3.5-0.8B + LoRA", TEAL)):
            m = r["methods"].get(name)
            if m is None:
                continue
            rows.append(("row", f"{label}, raw outputs", m["vs_rules"], (col, False)))
            rows.append(("row", f"{label} + rules fallback", m["with_rules_fallback"]["vs_rules"], (col, True)))
    lo_x, hi_x = -0.05, 0.07
    x0, x1 = 300.0, 598.0

    def px(v: float) -> float:
        return x0 + (v - lo_x) / (hi_x - lo_x) * (x1 - x0)

    top = 12.0
    ys, y = [], top
    for kind, *_ in rows:
        y += 10 if kind == "header" else 0
        ys.append(y)
        y += 24 if kind == "header" else 25
    bottom = y + 2
    s = Svg(760, bottom + 44)
    for t in (-0.04, -0.02, 0.0, 0.02, 0.04, 0.06):
        zero = abs(t) < 1e-9
        s.line(px(t), top, px(t), bottom, stroke=GREY_LINE if zero else LINE, sw=1.5 if zero else 1,
               dash="4 3" if zero else "")
        s.text(px(t), bottom + 15, "0 (= rules)" if zero else f"{t:+.2f}", size=10, fill=FAINT, anchor="middle")
    s.text((x0 + x1) / 2, bottom + 34, "difference in tree similarity from the rule-based builder", size=10.5,
           fill=MUTED, anchor="middle")
    s.text(x1 + 10, top + 12, "mean [95% interval]", size=10, fill=FAINT)
    for (kind, label, p, style), y in zip(rows, ys):
        if kind == "header":
            s.text(8, y + 13, label, size=12, weight=700, fill=INK)
            continue
        assert p is not None and style is not None
        col, filled = style
        mean = float(p["mean"])  # type: ignore[arg-type]
        lo, hi = (float(v) for v in p["ci95"])  # type: ignore[union-attr]
        s.text(x0 - 12, y + 13, label, size=11, fill=INK, anchor="end")
        s.line(px(lo), y + 9, px(hi), y + 9, stroke=col, sw=2.4)
        s.line(px(lo), y + 4, px(lo), y + 14, stroke=col, sw=1.6)
        s.line(px(hi), y + 4, px(hi), y + 14, stroke=col, sw=1.6)
        s.circle(px(mean), y + 9, 5.2, fill=col if filled else "#fff", stroke=col, sw=2)
        s.text(x1 + 10, y + 13, f"{mean:+.3f} [{lo:+.3f}, {hi:+.3f}]", size=10, fill=MUTED, family=MONO)
    s.save(out / "chart_paired.svg")


def build_all(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for fn in (fig_contracts, fig_vectorizer, fig_recognizer, fig_clustering, fig_data_pipeline, fig_layout_flow,
               fig_spec_flow, fig_tree_edit, chart_tokens, chart_per_type, chart_training_curve, chart_qwen_curve,
               chart_rico_funnel, chart_elements, chart_recognizer_f1, chart_paired):
        fn(out)


if __name__ == "__main__":
    build_all(HERE / "figures")
    print("figures written to", HERE / "figures")
