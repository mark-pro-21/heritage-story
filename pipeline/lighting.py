"""Lighting matching for the composite prototype (Experiment C).

Estimates the environment's light from the terrain around the figure, then adjusts the figure's own
pixels to match. These are pixel-level, multiplicative adjustments, so costume texture and facial
detail are kept. They are NOT a flat colour fill.

Estimates from one image are approximate:
- direction: left-to-right luminance balance of the terrain. A bright sky or cloud can bias it, so
  the result is marked with its score and treated as an estimate.
- colour temperature: mean red-to-blue ratio of the terrain.
- contrast: standard deviation of luminance relative to its mean on the terrain.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DIRECTION_THRESHOLD = 0.05  # relative left/right luminance difference below which light is 'front'


@dataclass(frozen=True)
class EnvironmentLight:
    direction: str  # 'left', 'right' or 'front'
    direction_score: float  # (right - left) / mean luminance of the terrain
    temperature_ratio: float  # mean R / mean B on the terrain
    contrast: float  # luminance std / mean on the terrain


def _luminance(rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def estimate_environment_light(frame_rgb: np.ndarray, terrain_top_fraction: float = 0.5) -> EnvironmentLight:
    """Estimate light from the lower part of the frame, where the terrain is."""
    h, w, _ = frame_rgb.shape
    terrain = frame_rgb[int(h * terrain_top_fraction):, :, :].astype(np.float32)
    lum = _luminance(terrain)
    mean_lum = float(lum.mean()) + 1e-6

    third = w // 3
    left = float(lum[:, :third].mean())
    right = float(lum[:, -third:].mean())
    score = (right - left) / mean_lum
    if score > DIRECTION_THRESHOLD:
        direction = "right"
    elif score < -DIRECTION_THRESHOLD:
        direction = "left"
    else:
        direction = "front"

    r_mean = float(terrain[..., 0].mean())
    b_mean = float(terrain[..., 2].mean()) + 1e-6
    temperature = r_mean / b_mean
    contrast = float(lum.std()) / mean_lum
    return EnvironmentLight(direction, score, temperature, contrast)


def directional_adjust(rgb: np.ndarray, alpha: np.ndarray, direction: str, strength: float = 0.12) -> np.ndarray:
    """Brighten the side facing the light and darken the opposite side, plus a soft top-to-bottom falloff."""
    h, w, _ = rgb.shape
    xs = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(1.0, -1.0, h, dtype=np.float32)[:, None]  # top = +1
    if direction == "right":
        gain = 1.0 + strength * xs
    elif direction == "left":
        gain = 1.0 - strength * xs
    else:
        gain = np.ones((1, w), dtype=np.float32)
    gain = gain * (1.0 + 0.5 * strength * ys)  # sky-lit top, slightly darker lower body
    out = rgb.astype(np.float32) * gain[..., None]
    out = np.where((alpha > 0.5)[..., None], out, rgb.astype(np.float32))
    return np.clip(out, 0, 255).astype(np.uint8)


def temperature_adjust(
    rgb: np.ndarray, alpha: np.ndarray, target_ratio: float, strength: float = 0.5
) -> np.ndarray:
    """Shift the figure's red-to-blue balance towards the environment, keeping luminance roughly constant."""
    mask = alpha > 0.5
    if not mask.any():
        return rgb
    r = float(rgb[..., 0][mask].mean()) + 1e-6
    b = float(rgb[..., 2][mask].mean()) + 1e-6
    current = r / b
    factor = (target_ratio / current) ** (0.5 * strength)  # sqrt splits the change between R and B
    out = rgb.astype(np.float32)
    out[..., 0] *= factor
    out[..., 2] /= factor
    out = np.where(mask[..., None], out, rgb.astype(np.float32))
    return np.clip(out, 0, 255).astype(np.uint8)


def contrast_adjust(rgb: np.ndarray, alpha: np.ndarray, target_contrast: float, figure_contrast: float,
                    strength: float = 0.5) -> np.ndarray:
    """Scale the figure's luminance deviation towards the environment's contrast, clipped to a safe range."""
    mask = alpha > 0.5
    if not mask.any() or figure_contrast <= 0:
        return rgb
    lum = _luminance(rgb.astype(np.float32))
    mean = float(lum[mask].mean())
    factor = float(np.clip(1.0 + strength * (target_contrast / figure_contrast - 1.0), 0.8, 1.25))
    adjusted = mean + (lum - mean) * factor
    ratio = np.where(lum > 1e-3, adjusted / np.maximum(lum, 1e-3), 1.0)[..., None]
    out = rgb.astype(np.float32) * ratio
    out = np.where(mask[..., None], out, rgb.astype(np.float32))
    return np.clip(out, 0, 255).astype(np.uint8)


def figure_contrast(rgb: np.ndarray, alpha: np.ndarray) -> float:
    mask = alpha > 0.5
    if not mask.any():
        return 0.0
    lum = _luminance(rgb.astype(np.float32))[mask]
    return float(lum.std()) / (float(lum.mean()) + 1e-6)
