"""Prepare the owner-supplied Gragn Ahmed portrait for Scene 5.

Builds responsive plates that fill the video frame:
- 16:9 for PC / YouTube
- 9:16 for social media
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "outputs" / "prototype" / "sources" / "gragn_ahmed_owner_supplied.jpg"
OUT = ROOT / "outputs" / "prototype" / "sources"
DEST = OUT / "gragn_ahmed_film_adjusted.jpg"
DEST_16 = OUT / "gragn_ahmed_film_16x9.jpg"
DEST_9 = OUT / "gragn_ahmed_film_9x16.jpg"


def _warm_sepia(portrait: Image.Image) -> Image.Image:
    arr = np.asarray(portrait.convert("RGB")).astype(np.float32)
    gray = 0.3 * arr[:, :, 0] + 0.5 * arr[:, :, 1] + 0.2 * arr[:, :, 2]
    arr[:, :, 0] = np.clip(gray * 1.05 + 18, 0, 255)
    arr[:, :, 1] = np.clip(gray * 0.95 + 10, 0, 255)
    arr[:, :, 2] = np.clip(gray * 0.75 + 4, 0, 255)
    return ImageEnhance.Contrast(Image.fromarray(arr.astype(np.uint8))).enhance(1.12)


def _trim_margins(im: Image.Image, threshold: int = 235) -> Image.Image:
    gray = ImageOps.grayscale(im)
    arr = np.asarray(gray)
    mask = arr < threshold
    if not mask.any():
        return im
    ys, xs = np.where(mask)
    box = (
        max(0, int(xs.min()) - 6),
        max(0, int(ys.min()) - 6),
        min(im.width, int(xs.max()) + 6),
        min(im.height, int(ys.max()) + 6),
    )
    return im.crop(box)


def _crop_aspect(im: Image.Image, aspect_w_over_h: float, focus_y: float = 0.42) -> Image.Image:
    """Center-crop to a target width/height ratio."""
    w, h = im.size
    target = aspect_w_over_h
    current = w / h
    if current > target:
        new_w = int(h * target)
        left = (w - new_w) // 2
        return im.crop((left, 0, left + new_w, h))
    new_h = int(w / target)
    top = max(0, min(h - new_h, int(h * focus_y - new_h / 2)))
    return im.crop((0, top, w, top + new_h))


def _plate(portrait: Image.Image, width: int, height: int, portrait_aspect: float) -> Image.Image:
    subject = _crop_aspect(portrait, portrait_aspect, focus_y=0.40)

    bg = ImageOps.fit(portrait, (width, height), centering=(0.5, 0.40))
    bg = bg.filter(ImageFilter.GaussianBlur(40))
    bg = ImageEnhance.Brightness(bg).enhance(0.32)

    # Fill most of the frame with the subject (safe margin for subtitles at bottom).
    max_w = int(width * 0.92)
    max_h = int(height * 0.82)
    scale = min(max_w / subject.width, max_h / subject.height)
    pw, ph = int(subject.width * scale), int(subject.height * scale)
    sharp = subject.resize((pw, ph), Image.Resampling.LANCZOS)

    canvas = bg.convert("RGBA")
    # Soft dark matte behind the sharp portrait.
    matte = Image.new("RGBA", (pw + 24, ph + 24), (12, 9, 6, 210))
    x = (width - matte.width) // 2
    y = int((height - matte.height) * 0.42)
    canvas.alpha_composite(matte, (x, y))
    canvas.alpha_composite(sharp.convert("RGBA"), (x + 12, y + 12))

    out = canvas.convert("RGB")
    vig = Image.new("L", (width, height), 0)
    ImageDraw.Draw(vig).ellipse((-width * 0.02, -height * 0.02, width * 1.02, height * 1.02), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(radius=min(width, height) // 14))
    dark = Image.new("RGB", (width, height), (6, 5, 3))
    return Image.composite(out, Image.blend(out, dark, 0.30), vig)


def main() -> None:
    portrait = _trim_margins(_warm_sepia(Image.open(SRC)))
    # 16:9 uses a wider crop of the sketch; 9:16 uses a taller 3:4 crop.
    plate_16 = _plate(portrait, 1920, 1080, portrait_aspect=1.05)
    plate_9 = _plate(portrait, 1080, 1920, portrait_aspect=0.72)
    plate_16.save(DEST_16, quality=94)
    plate_9.save(DEST_9, quality=94)
    plate_16.save(DEST, quality=94)
    print(f"wrote {DEST_16.name} {plate_16.size}")
    print(f"wrote {DEST_9.name} {plate_9.size}")


if __name__ == "__main__":
    main()
