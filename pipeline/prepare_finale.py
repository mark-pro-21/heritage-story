"""Prepare the owner-supplied Hashenge finale still for 16:9 (PC) and 9:16 (social).

Applies a warm heritage grade. Builds two responsive plates so both exports keep
the lake, mountains, light rays and the lakeside path in frame.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "outputs" / "prototype" / "sources" / "hashenge_finale_owner_supplied.jpg"
OUT_DIR = ROOT / "outputs" / "prototype" / "sources"
DEST_16 = OUT_DIR / "hashenge_finale_film_16x9.jpg"
DEST_9 = OUT_DIR / "hashenge_finale_film_9x16.jpg"


def _grade(im: Image.Image) -> Image.Image:
    arr = np.asarray(im).astype(np.float32)
    # Soften the brightest modern whites a little; warm antique-gold grade.
    arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.04 + 4, 0, 255)
    arr[:, :, 1] = np.clip(arr[:, :, 1] * 0.98 + 2, 0, 255)
    arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.90 - 2, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8))
    out = ImageEnhance.Color(out).enhance(0.92)
    out = ImageEnhance.Contrast(out).enhance(1.06)
    out = ImageEnhance.Sharpness(out).enhance(1.05)
    return out


def _fit_cover(im: Image.Image, width: int, height: int, focus: tuple[float, float]) -> Image.Image:
    """Scale to cover, then crop with a focus point (fx, fy) in 0..1."""
    scale = max(width / im.width, height / im.height)
    nw, nh = int(im.width * scale + 0.5), int(im.height * scale + 0.5)
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    cx, cy = int(nw * focus[0]), int(nh * focus[1])
    left = max(0, min(nw - width, cx - width // 2))
    top = max(0, min(nh - height, cy - height // 2))
    return resized.crop((left, top, left + width, top + height))


def _vignette(im: Image.Image, strength: float = 0.45) -> Image.Image:
    w, h = im.size
    vig = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vig).ellipse((-w * 0.1, -h * 0.15, w * 1.1, h * 1.2), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(radius=min(w, h) // 10))
    dark = Image.new("RGB", (w, h), (10, 8, 5))
    return Image.composite(im, Image.blend(im, dark, strength), vig)


def main() -> None:
    src = _grade(Image.open(SRC).convert("RGB"))

    # PC / YouTube: full lakeside story — path, lodge, lake, mountains, god rays.
    plate_16 = _fit_cover(src, 1920, 1080, focus=(0.42, 0.48))
    plate_16 = _vignette(plate_16, 0.40)
    plate_16.save(DEST_16, quality=94)

    # Social vertical: keep the path + red cape figure, lake and sunbeams.
    # First build a taller canvas so 9:16 does not lose sky or foreground.
    tall = Image.new("RGB", (1080, 1920), (18, 22, 28))
    # Blurred background fill from the source.
    fill = ImageOps.fit(src, (1080, 1920), centering=(0.45, 0.45)).filter(
        ImageFilter.GaussianBlur(28)
    )
    fill = ImageEnhance.Brightness(fill).enhance(0.55)
    tall.paste(fill, (0, 0))
    # Sharp focal plate covering most of the height.
    focal = _fit_cover(src, 1080, 1400, focus=(0.40, 0.52))
    y = (1920 - 1400) // 2
    tall.paste(focal, (0, y))
    tall = _vignette(tall, 0.42)
    tall.save(DEST_9, quality=94)

    print(f"wrote {DEST_16.name} {plate_16.size}")
    print(f"wrote {DEST_9.name} {tall.size}")


if __name__ == "__main__":
    main()
