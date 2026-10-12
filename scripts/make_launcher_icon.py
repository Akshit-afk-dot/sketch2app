"""Draw the Android launcher icon (adaptive + legacy PNGs) for Sketch2App.

The icon is a wireframe of a phone screen (image box, two text lines, a button) with a sparkle, in white
on the app's brand gradient: "a sketch becomes an app". Drawn in code so it can be regenerated and
reviewed like any other source; 4x supersampling stands in for anti-aliasing.

    python scripts/make_launcher_icon.py   # writes app/android/app/src/main/res/mipmap-*/
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

RES = Path(__file__).resolve().parents[1] / "app/android/app/src/main/res"
TOP_LEFT = (59, 91, 219)  # brand seed #3B5BDB
BOTTOM_RIGHT = (103, 65, 217)  # violet #6741D9
DENSITIES = {"mdpi": 1.0, "hdpi": 1.5, "xhdpi": 2.0, "xxhdpi": 3.0, "xxxhdpi": 4.0}
SS = 4  # supersampling factor


def gradient(size: int) -> Image.Image:
    """Diagonal gradient from TOP_LEFT to BOTTOM_RIGHT."""
    img = Image.new("RGB", (size, size))
    px = img.load()
    assert px is not None
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * (size - 1))
            px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(TOP_LEFT, BOTTOM_RIGHT, strict=True))
    return img


def glyph(size: int) -> Image.Image:
    """White glyph on transparent, in adaptive-icon foreground units (108 = full layer)."""
    s = size * SS / 108
    img = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    white = (255, 255, 255, 255)

    def box(x0: float, y0: float, x1: float, y1: float) -> list[float]:
        return [x0 * s, y0 * s, x1 * s, y1 * s]

    # Phone outline (inside the 66-unit safe circle around the centre).
    d.rounded_rectangle(box(33, 27, 63, 81), radius=7 * s, outline=white, width=round(4 * s))
    # Image placeholder with a cross.
    d.rectangle(box(39, 34, 57, 49), outline=white, width=round(2.4 * s))
    d.line(box(39, 34, 57, 49), fill=white, width=round(2 * s))
    d.line(box(39, 49, 57, 34), fill=white, width=round(2 * s))
    # Two text lines.
    for y, x1 in ((55, 57), (61, 51)):
        d.line(box(39, y, x1, y), fill=white, width=round(2.8 * s))
        for x in (39, x1):
            r = 1.4 * s
            d.ellipse([x * s - r, y * s - r, x * s + r, y * s + r], fill=white)
    # Button.
    d.rounded_rectangle(box(39, 67, 57, 74), radius=3.5 * s, fill=white)
    # Sparkle: a four-point star beside the phone's top-right corner.
    cx, cy, r, w = 72, 31, 6.5, 1.9
    star = [
        (cx, cy - r),
        (cx + w, cy - w),
        (cx + r, cy),
        (cx + w, cy + w),
        (cx, cy + r),
        (cx - w, cy + w),
        (cx - r, cy),
        (cx - w, cy - w),
    ]
    d.polygon([(x * s, y * s) for x, y in star], fill=white)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def legacy(size: int) -> Image.Image:
    """Pre-adaptive icon: the adaptive layers' visible middle (72 of 108 units) in a rounded square."""
    big = size * 108 // 72
    layer = gradient(big).convert("RGBA")
    layer.alpha_composite(glyph(big))
    off = (big - size) // 2
    icon = layer.crop((off, off, off + size, off + size))
    mask = Image.new("L", (size * SS, size * SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size * SS - 1, size * SS - 1], radius=size * SS * 0.22, fill=255
    )
    icon.putalpha(mask.resize((size, size), Image.Resampling.LANCZOS))
    return icon


def main() -> None:
    for name, k in DENSITIES.items():
        out = RES / f"mipmap-{name}"
        out.mkdir(parents=True, exist_ok=True)
        layer = round(108 * k)
        gradient(layer).save(out / "ic_launcher_background.png")
        glyph(layer).save(out / "ic_launcher_foreground.png")
        legacy(round(48 * k)).save(out / "ic_launcher.png")
    adaptive = RES / "mipmap-anydpi-v26"
    adaptive.mkdir(exist_ok=True)
    (adaptive / "ic_launcher.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@mipmap/ic_launcher_background" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n'
        "    <!-- Android 13 themed icons: the system tints the white glyph. -->\n"
        '    <monochrome android:drawable="@mipmap/ic_launcher_foreground" />\n'
        "</adaptive-icon>\n",
        encoding="utf-8",
    )
    print(f"wrote launcher icons under {RES}")


if __name__ == "__main__":
    main()
