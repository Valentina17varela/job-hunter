# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "numpy", "scipy"]
# ///
"""Cut the mascot's animation sheets into transparent, aligned sprite strips (specs/27 §7).

    uv run scripts/build_sprites.py            # writes src/jobhunter/web/static/img/seeker/

Input: the sheets in design/brand/mascot/ (character on a white background, frames in a grid).
Output: one WebP strip per animation (frames side by side, one canvas size for all of them, feet
on the same baseline) plus manifest.json. The art itself is never redrawn: only the white
background is removed, the frames are aligned and scaled by one factor per sheet, and the
result is compressed. The app does not need this script to run, only to regenerate the assets.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "design" / "brand" / "mascot"
OUT = ROOT / "src" / "jobhunter" / "web" / "static" / "img" / "seeker"

TARGET_BODY = 420  # hat top to boots, in pixels of the output strip
PAD = 12
OUTLINE = (24, 28, 44)  # colour under transparent pixels so resizing never drags white in
BG_MIN = 232  # a pixel whose darkest channel is above this counts as white background

# animation -> (sheet, frame indexes (0-based, row-major), fps, mode)
CLIPS: dict[str, tuple[str, list[int] | None, float, str]] = {
    "idle": ("stand", None, 5, "loop"),
    "greet": ("hi", [0, 1, 2, 3, 4, 5, 6], 8, "loop"),  # the 8th frame has the wing cut off
    "options": ("options", None, 7, "hold"),
    "talk": ("talking", None, 8, "loop"),
    "think": ("confused", [3, 4, 5, 4], 4, "loop"),  # the head-scratch frames
    "confused": ("confused", None, 6, "once"),
    "celebrate": ("celebration", None, 8, "hold"),
    "notes": ("notes", None, 7, "once"),
    "search": ("search", None, 6, "loop"),
    "walk": ("walk", None, 9, "loop"),
    # outside Home he sits on a stump and reads a map (specs/28 §1)
    "sit-down": ("sit", [0, 1, 2, 3], 2.5, "once"),
    "sit": ("sit", [4, 5, 6, 7, 8, 9], 1.2, "loop"),
    "sit-up": ("sit", [10, 11], 2.5, "once"),
}


def white_background(rgb: np.ndarray) -> np.ndarray:
    """True for the white that is connected to the sheet's border (inner whites stay)."""
    near_white = rgb.min(axis=2) >= BG_MIN
    labels, _ = ndi.label(near_white)
    border = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    bg = np.isin(labels, border[border > 0])
    # JPEG leaves a light-grey ring around the outline: peel it off, two pixels deep
    for _ in range(2):
        ring = ndi.binary_dilation(bg) & (rgb.min(axis=2) >= 190) & ~bg
        bg |= ring
    return bg


def find_frames(fg: np.ndarray) -> list[tuple[slice, slice, np.ndarray]]:
    """Frames of a sheet in reading order: (rows, cols, mask of that frame's pixels)."""
    merged = ndi.binary_dilation(fg, iterations=4)
    labels, count = ndi.label(merged)
    sizes = ndi.sum(fg, labels, range(1, count + 1))
    boxes = ndi.find_objects(labels)
    frames = []
    for idx, size in enumerate(sizes, start=1):
        if size < 12000:  # a speck, not a frame
            continue
        box = boxes[idx - 1]
        frames.append((box[0], box[1], fg & (labels == idx)))
    frames.sort(key=lambda f: (f[0].start + f[0].stop) / 2)
    median_h = float(np.median([f[0].stop - f[0].start for f in frames]))
    rows: list[list[tuple[slice, slice, np.ndarray]]] = []
    for frame in frames:
        centre = (frame[0].start + frame[0].stop) / 2
        if (
            rows
            and abs(centre - np.mean([(r[0].start + r[0].stop) / 2 for r in rows[-1]]))
            < 0.5 * median_h
        ):
            rows[-1].append(frame)
        else:
            rows.append([frame])
    return [f for row in rows for f in sorted(row, key=lambda f: f[1].start)]


def hat_top(rgb: np.ndarray, mask: np.ndarray) -> int:
    """First row of the brown hat (the wing and the hand can rise above it)."""
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    brown = mask & (r > 85) & (r < 175) & (g > 65) & (g < 135) & (b < 95) & (r > g) & (g > b)
    rows = np.flatnonzero(brown.sum(axis=1) >= 18)
    return int(rows[0]) if len(rows) else 0


def self_white(rgb: np.ndarray, region: np.ndarray) -> bool:
    return float(rgb[region].min(axis=1).mean()) >= 247


class Frame:
    def __init__(self, rgb: np.ndarray, mask: np.ndarray, box: tuple[slice, slice]) -> None:
        ys, xs = box
        self.rgb = rgb[ys, xs]
        self.mask = mask[ys, xs]
        self.hat = hat_top(self.rgb, self.mask)
        tight = np.flatnonzero(self.mask.any(axis=1))
        self.bottom = int(tight[-1])
        self.drop_enclosed_white()
        feet = self.mask[
            max(0, self.bottom - int(0.1 * (self.bottom - self.hat))) : self.bottom + 1
        ]
        cols = np.flatnonzero(feet.any(axis=0))
        self.anchor = float(np.average(cols)) if len(cols) else self.mask.shape[1] / 2

    def drop_enclosed_white(self) -> None:
        """Remove white pockets between an arm and the body: they are background that the
        outline closed off. The beard (head) and the small ID card are kept."""
        white = self.mask & (self.rgb.min(axis=2) >= 244)
        labels, count = ndi.label(white)
        if not count:
            return
        limit = self.hat + 0.45 * (self.bottom - self.hat)
        for idx in range(1, count + 1):
            region = labels == idx
            ys = np.flatnonzero(region.any(axis=1))
            if region.sum() >= 250 and ys.mean() > limit and self_white(self.rgb, region):
                self.mask &= ~ndi.binary_dilation(region, iterations=2)

    @property
    def body(self) -> int:
        return self.bottom - self.hat

    def rgba(self, scale: float) -> Image.Image:
        alpha = ndi.binary_erosion(self.mask, iterations=1)
        img = np.where(alpha[..., None], self.rgb, np.array(OUTLINE, dtype=np.uint8))
        out = np.dstack([img.astype(np.uint8), (alpha * 255).astype(np.uint8)])
        im = Image.fromarray(out, "RGBA")
        size = (max(1, round(im.width * scale)), max(1, round(im.height * scale)))
        return im.resize(size, Image.LANCZOS)


EXPECTED = {
    "hi": 8, "search": 8, "confused": 12, "talking": 12, "celebration": 9,
    "options": 9, "walk": 8, "stand": 8, "notes": 12, "sit": 12,
}  # fmt: skip


def load_sheet(name: str) -> list[Frame]:
    rgb = np.array(Image.open(SRC / f"{name}.jpeg").convert("RGB"))
    fg = ~white_background(rgb)
    frames = [Frame(rgb, mask, (ys, xs)) for ys, xs, mask in find_frames(fg)]
    if len(frames) != EXPECTED[name]:
        raise SystemExit(f"{name}: found {len(frames)} frames, expected {EXPECTED[name]}")
    return frames


# The talking sheet came out darker and more saturated than the standing one: its colours are
# matched to the standing sheet (mean and spread per channel, on the character's pixels only).
MATCH_TO = {"talking": "stand"}


def match_colour(frames: list[Frame], reference: list[Frame]) -> None:
    def stats(fs: list[Frame]) -> tuple[np.ndarray, np.ndarray]:
        px = np.concatenate([f.rgb[f.mask] for f in fs]).astype(float)
        return px.mean(axis=0), px.std(axis=0)

    mean, std = stats(frames)
    ref_mean, ref_std = stats(reference)
    gain = ref_std / np.maximum(std, 1e-6)
    for f in frames:
        out = (f.rgb.astype(float) - mean) * gain + ref_mean
        f.rgb = np.clip(out, 0, 255).astype(np.uint8)


def main() -> None:
    sheets = {name: load_sheet(name) for name in {c[0] for c in CLIPS.values()}}
    for name, ref in MATCH_TO.items():
        match_colour(sheets[name], load_sheet(ref))
    scaled: dict[str, list[tuple[Image.Image, float, int]]] = {}
    for name, frames in sheets.items():
        scale = TARGET_BODY / float(np.median([f.body for f in frames]))
        scaled[name] = [(f.rgba(scale), f.anchor * scale, round(f.bottom * scale)) for f in frames]
        print(f"{name}: {len(frames)} frames, scale {scale:.3f}")
    left = max(a for fs in scaled.values() for _, a, _ in fs)
    right = max(im.width - a for fs in scaled.values() for im, a, _ in fs)
    above = max(b for fs in scaled.values() for _, _, b in fs)
    half = int(max(left, right)) + PAD
    width, height = 2 * half, int(above) + 2 * PAD
    OUT.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, object] = {"width": width, "height": height, "clips": {}}
    for clip, (name, picks, fps, mode) in CLIPS.items():
        frames = scaled[name]
        order = picks if picks is not None else list(range(len(frames)))
        strip = Image.new("RGBA", (width * len(order), height), (0, 0, 0, 0))
        for slot, idx in enumerate(order):
            im, anchor, bottom = frames[idx]
            strip.alpha_composite(im, (slot * width + half - round(anchor), height - PAD - bottom))
        path = OUT / f"{clip}.webp"
        strip.save(path, "WEBP", quality=82, alpha_quality=92, method=6)
        manifest["clips"][clip] = {
            "file": path.name,
            "frames": len(order),
            "fps": fps,
            "mode": mode,
        }  # type: ignore[index]
        print(f"{clip}: {len(order)} frames, {path.stat().st_size // 1024} KB")
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"canvas {width}x{height}")


if __name__ == "__main__":
    main()
