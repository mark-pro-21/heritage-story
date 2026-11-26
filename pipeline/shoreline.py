"""Manually reviewed shoreline mask for Lake Hashenge (Phase 3).

The boundaries below were read by eye from the Lake Hashenge frame, cropped to 16:9 by
`upscale_landscape` (1280 x 720). They are visual approximations, not surveyed geography.

Classes (uint8 in the mask):
    LAND      = 255  clearly visible land below the shoreline
    UNCERTAIN = 128  within SHORE_BAND_PX of the shoreline; not trusted for distant placement
    OTHER     = 0    NOT LAND: water, far hills and sky, not separately classified

Distant placement is allowed only on LAND. Outside-frame positions are rejected.
The shoreline lies in the source image. Nothing is invented beyond the visible frame.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

FRAME_SIZE = (1280, 720)  # the crop-to-16:9 frame used by composite_prototype.upscale_landscape
SHORE_BAND_PX = 10  # half-width of the uncertain band on either side of the shoreline

LAND, UNCERTAIN, OTHER = 255, 128, 0

# Visual readings from the 640x360 overlay, doubled to the 1280x720 frame.
# Shoreline polyline: where the water meets the land. The mask does NOT separate water from far hills or sky.
SHORELINE = [
    (0, 380), (120, 390), (240, 410), (400, 452), (600, 456), (840, 444), (1120, 424), (1280, 414),
]


def _shoreline_y_at(x: int) -> float:
    """Linear interpolation of the shoreline height at horizontal position x."""
    xs = [p[0] for p in SHORELINE]
    ys = [p[1] for p in SHORELINE]
    return float(np.interp(x, xs, ys))


def build_mask(size: tuple[int, int] = FRAME_SIZE) -> np.ndarray:
    """Deterministic uint8 mask with LAND, UNCERTAIN and OTHER classes."""
    if size != FRAME_SIZE:
        raise ValueError(f"the Lake Hashenge shoreline is defined for {FRAME_SIZE}, not {size}")
    w, h = size
    mask = np.full((h, w), OTHER, dtype=np.uint8)
    xs = np.arange(w)
    shore = np.array([_shoreline_y_at(x) for x in xs])
    rows = np.arange(h)[:, None]
    below = rows >= shore[None, :]
    mask[below] = LAND
    band = np.abs(rows - shore[None, :]) <= SHORE_BAND_PX
    mask[band] = UNCERTAIN
    return mask


def classify(mask: np.ndarray, x: int, y: int) -> str:
    """'land', 'uncertain', 'not_land', or 'outside' for a point in the frame."""
    h, w = mask.shape
    if not (0 <= x < w and 0 <= y < h):
        return "outside"
    value = int(mask[y, x])
    return {LAND: "land", UNCERTAIN: "uncertain", OTHER: "not_land"}[value]


def placement_allowed(mask: np.ndarray, feet_x: int, feet_y: int) -> tuple[bool, str]:
    """Distant placement is allowed only if the feet are on clearly visible land."""
    status = classify(mask, feet_x, feet_y)
    if status == "land":
        return True, "feet on visible land"
    label = "not land (water, hills or sky)" if status == "not_land" else status
    return False, f"feet at ({feet_x}, {feet_y}) are {label}; distant placement rejected"


def overlay(frame: Image.Image, mask: np.ndarray) -> Image.Image:
    """Frame with the classes tinted: land green, uncertain yellow, not land (water, hills, sky) blue. Original untouched."""
    base = np.asarray(frame.convert("RGB")).astype(np.float32)
    tint = np.zeros_like(base)
    land = mask == LAND
    unc = mask == UNCERTAIN
    oth = mask == OTHER
    tint[land] = (0, 255, 0)
    tint[unc] = (255, 255, 0)
    tint[oth] = (60, 120, 255)
    out = base * 0.55 + tint * 0.45
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def mask_image(mask: np.ndarray) -> Image.Image:
    return Image.fromarray(mask, mode="L")


def draw_shoreline(frame: Image.Image) -> Image.Image:
    """Thin red line along the reviewed shoreline, for checking by eye."""
    out = frame.convert("RGB").copy()
    ImageDraw.Draw(out).line(SHORELINE, fill=(255, 0, 0), width=2)
    return out
