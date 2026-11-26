"""Land mask for distant-figure placement.

A distant figure must stand on visible land. This module classifies landscape pixels as land or not
land, using colour alone:
- land (fields, hills, rock): saturated, warm or green hues;
- not land (water, sky, haze): pale, low-saturation, cool or grey.

This is a heuristic, not a geographic measurement. It is only trusted where the overlay check
(outputs/prototype/scale_depth/land_mask_check_*.png) shows the mask matching the visible shoreline.
Where it does not, distant placement must be disabled for that image. Do not invent terrain.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

LAND_SATURATION_MIN = 0.22
LAND_HUE_RANGE = (0.03, 0.45)  # hue on 0..1: reds and browns through yellows to greens


class PlacementRejected(ValueError):
    """Raised when a placement would put the figure over water, sky, or outside the frame."""


def land_mask(frame: Image.Image) -> np.ndarray:
    """Boolean array, True where the pixel is classified as land."""
    hsv = np.asarray(frame.convert("RGB").convert("HSV")).astype(np.float32)
    hue = hsv[..., 0] / 255.0
    sat = hsv[..., 1] / 255.0
    return (sat >= LAND_SATURATION_MIN) & (hue >= LAND_HUE_RANGE[0]) & (hue <= LAND_HUE_RANGE[1])


def feet_on_land(mask: np.ndarray, x: int, y: int, radius: int = 10, min_fraction: float = 0.8) -> bool:
    """True if a patch around (x, y) is mostly land. Points outside the frame are never on land."""
    h, w = mask.shape
    if not (0 <= x < w and 0 <= y < h):
        return False
    patch = mask[max(0, y - radius): min(h, y + radius + 1), max(0, x - radius): min(w, x + radius + 1)]
    if patch.size == 0:
        return False
    return float(patch.mean()) >= min_fraction


def check_distant_placement(frame: Image.Image, feet_x: int, feet_y: int) -> None:
    """Raise PlacementRejected unless the feet land on visible land."""
    mask = land_mask(frame)
    if not feet_on_land(mask, feet_x, feet_y):
        raise PlacementRejected(
            f"feet at ({feet_x}, {feet_y}) are not on visible land; distant placement disabled for this image"
        )


def overlay(frame: Image.Image, mask: np.ndarray) -> Image.Image:
    """The frame with land tinted green, for checking the mask against the shoreline by eye."""
    base = np.asarray(frame.convert("RGB")).astype(np.float32)
    tint = np.zeros_like(base)
    tint[..., 1] = 255.0
    out = np.where(mask[..., None], base * 0.6 + tint * 0.4, base)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
