"""Prepare the owner-supplied Gira Kahsu still for the provisional film.

Keeps the real place (ግራ ካሕሱ hairpin and Raya valley). Softens the modern
asphalt and vehicles into a warmer earth track so the still fits a 1540s story.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "outputs" / "prototype" / "sources" / "gira_kahsu_owner_supplied.jpg"
DEST = ROOT / "outputs" / "prototype" / "sources" / "gira_kahsu_film_adjusted.jpg"


def main() -> None:
    im = Image.open(SRC).convert("RGB")
    w, h = im.size
    im = im.crop((int(w * 0.02), int(h * 0.08), int(w * 0.98), int(h * 0.88)))

    arr = np.asarray(im).astype(np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    road = (
        (np.abs(r - g) < 25)
        & (np.abs(g - b) < 25)
        & (np.abs(r - b) < 25)
        & (r > 35)
        & (r < 190)
    )
    mask = Image.fromarray((road * 255).astype(np.uint8))
    mask = mask.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(4))
    m = np.asarray(mask).astype(np.float32) / 255.0

    fill = np.asarray(im.filter(ImageFilter.GaussianBlur(18))).astype(np.float32)
    fill[:, :, 0] *= 0.85
    fill[:, :, 1] *= 1.05
    fill[:, :, 2] *= 0.80
    earth = fill.copy()
    earth[:, :, 0] = np.clip(earth[:, :, 0] * 0.9 + 20, 0, 255)
    earth[:, :, 1] = np.clip(earth[:, :, 1] * 0.95, 0, 255)
    earth[:, :, 2] = np.clip(earth[:, :, 2] * 0.75, 0, 255)
    m3 = m[:, :, None]
    arr = arr * (1 - m3 * 0.85) + earth * (m3 * 0.85)

    arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.06 + 6, 0, 255)
    arr[:, :, 1] = np.clip(arr[:, :, 1] * 1.00 + 2, 0, 255)
    arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.88 - 4, 0, 255)

    out = Image.fromarray(arr.astype(np.uint8))
    out = ImageEnhance.Color(out).enhance(0.9)
    out = ImageEnhance.Contrast(out).enhance(1.06)

    cw, ch = out.size
    vig = Image.new("L", out.size, 0)
    ImageDraw.Draw(vig).ellipse((-cw * 0.15, -ch * 0.2, cw * 1.15, ch * 1.25), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(radius=min(cw, ch) // 8))
    dark = Image.new("RGB", out.size, (18, 12, 6))
    out = Image.composite(out, Image.blend(out, dark, 0.5), vig)

    out.save(DEST, quality=93)
    print(f"wrote {DEST} {out.size}")


if __name__ == "__main__":
    main()
