# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow"]
# ///
"""Draw the favicon and app icons: a "JH" monogram, amber on the navy of the top bar.

    uv run scripts/build_icons.py     # writes favicon.ico and img/icon-{32,48,180}.png

There is no logo in the pages (only the "Job Hunter" wordmark); this monogram exists because a
browser tab and a home-screen shortcut need a picture. The letters are drawn from strokes on a
24 x 24 grid so they stay crisp at 16 px.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

STATIC = Path(__file__).resolve().parent.parent / "src" / "jobhunter" / "web" / "static"
NAVY, AMBER = (15, 27, 45), (245, 165, 36)
BIG = 2048  # drawn large, then reduced, for smooth edges
STROKE = 2.9
# each stroke is a polyline on the grid
J = [(9.4, 5.0), (9.4, 14.6), (8.8, 17.0), (7.0, 18.2), (5.2, 17.4)]
H = [[(14.4, 5.0), (14.4, 19.0)], [(20.2, 5.0), (20.2, 19.0)], [(14.4, 12.0), (20.2, 12.0)]]


def draw_icon(size: int) -> Image.Image:
    scale = BIG / 24 * 0.86
    shift = -0.4  # the letters' box is a little right of the grid's centre

    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, BIG - 1, BIG - 1), radius=int(BIG * 0.22), fill=NAVY)

    def p(x: float, y: float) -> tuple[float, float]:
        return ((x - 12 + shift) * scale + BIG / 2, (y - 12) * scale + BIG / 2)

    def stroke(points: list[tuple[float, float]]) -> None:
        w = STROKE * scale
        pts = [p(*pt) for pt in points]
        d.line(pts, fill=AMBER, width=round(w), joint="curve")
        for x, y in pts:
            d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=AMBER)

    stroke(J)
    for line in H:
        stroke(line)
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    for size in (32, 48, 180):
        draw_icon(size).save(STATIC / "img" / f"icon-{size}.png", optimize=True)
    draw_icon(256).save(STATIC / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    print("wrote icon-32/48/180.png and favicon.ico")


if __name__ == "__main__":
    main()
