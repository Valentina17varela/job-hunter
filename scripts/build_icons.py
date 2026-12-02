# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow"]
# ///
"""Draw the app icons: a magnifying glass with three claw marks (the brand mark, specs/27 §17).

    uv run scripts/build_icons.py     # writes favicon.ico and img/icon-{32,48,180}.png

The geometry is the one of the `i-mark` symbol in base.html (a 24 x 24 grid), so the favicon and
the in-page mark are the same drawing: amber strokes on the navy of the top bar.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

STATIC = Path(__file__).resolve().parent.parent / "src" / "jobhunter" / "web" / "static"
NAVY, AMBER = (15, 27, 45), (245, 165, 36)
BIG = 2048  # drawn large, then reduced, for smooth edges

LENS = (10.0, 10.0, 6.5, 1.8)  # cx, cy, radius, stroke
HANDLE = ((15.0, 15.0), (21.0, 21.0), 2.4)
CLAWS = [((7.6, 7.4), (8.8, 11.6)), ((10.2, 6.8), (11.4, 12.0)), ((12.8, 7.6), (13.6, 11.0))]
CLAW_STROKE = 1.25


def draw_mark(size: int) -> Image.Image:
    """The mark on a navy rounded square, `size` pixels wide."""
    scale = BIG / 24 * 0.78
    shift = 12 - 12.85  # the mark's box is not centred on the grid
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, BIG - 1, BIG - 1), radius=int(BIG * 0.22), fill=NAVY)

    def p(x: float, y: float) -> tuple[float, float]:
        return ((x - 12 + shift) * scale + BIG / 2, (y - 12 + shift) * scale + BIG / 2)

    def line(a: tuple[float, float], b: tuple[float, float], width: float) -> None:
        (x1, y1), (x2, y2) = p(*a), p(*b)
        w = width * scale
        d.line((x1, y1, x2, y2), fill=AMBER, width=round(w))
        for x, y in ((x1, y1), (x2, y2)):
            d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=AMBER)

    cx, cy, r, sw = LENS
    (x0, y0), (x1, y1) = p(cx - r, cy - r), p(cx + r, cy + r)
    d.ellipse((x0, y0, x1, y1), outline=AMBER, width=round(sw * scale))
    line(HANDLE[0], HANDLE[1], HANDLE[2])
    for a, b in CLAWS:
        line(a, b, CLAW_STROKE)
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    for size in (32, 48, 180):
        draw_mark(size).save(STATIC / "img" / f"icon-{size}.png", optimize=True)
    draw_mark(256).save(STATIC / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    print("wrote icon-32/48/180.png and favicon.ico")


if __name__ == "__main__":
    main()
