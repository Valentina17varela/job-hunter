# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow"]
# ///
"""Compress the jungle illustration of the Search screen (specs/28 §12).

    uv run scripts/build_jungle.py     # design/jungle.jpeg -> src/jobhunter/web/static/img/jungle.webp

The picture is only resized and re-encoded; the app has no external images.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "design" / "jungle.jpeg"
OUT = ROOT / "src" / "jobhunter" / "web" / "static" / "img" / "jungle.webp"


def main() -> None:
    image = Image.open(SRC).convert("RGB")
    image.thumbnail((1600, 1600), Image.LANCZOS)
    image.save(OUT, "WEBP", quality=80, method=6)
    print(f"{OUT.name}: {image.width}x{image.height}, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
