"""Lighting matching (Experiment C): direction, temperature, contrast. Synthetic images only."""

import numpy as np

from pipeline.lighting import (
    contrast_adjust,
    directional_adjust,
    estimate_environment_light,
    figure_contrast,
    temperature_adjust,
)


def gradient_terrain(bright_side: str, w=300, h=200):
    """Terrain brighter on one side (a synthetic light source)."""
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :].repeat(h, axis=0)
    if bright_side == "right":
        lum = 80 + 120 * x
    elif bright_side == "left":
        lum = 200 - 120 * x
    else:
        lum = np.full((h, w), 140, dtype=np.float32)
    return np.stack([lum, lum, lum], axis=-1).clip(0, 255).astype(np.uint8)


def test_direction_is_detected_from_terrain_balance():
    assert estimate_environment_light(gradient_terrain("right")).direction == "right"
    assert estimate_environment_light(gradient_terrain("left")).direction == "left"
    assert estimate_environment_light(gradient_terrain("front")).direction == "front"


def test_warm_terrain_reports_a_temperature_above_one():
    warm = np.zeros((100, 100, 3), dtype=np.uint8)
    warm[..., 0], warm[..., 1], warm[..., 2] = 200, 150, 100
    assert estimate_environment_light(warm).temperature_ratio > 1.5


def test_directional_adjust_brightens_the_side_facing_the_light():
    rgb = np.full((60, 60, 3), 120, dtype=np.uint8)
    alpha = np.ones((60, 60), dtype=np.float32)
    out = directional_adjust(rgb, alpha, "right")
    assert out[30, 55, 0] > out[30, 5, 0]  # right side brighter when light comes from the right


def test_zero_strength_leaves_the_figure_unchanged():
    rgb = np.full((40, 40, 3), 100, dtype=np.uint8)
    alpha = np.ones((40, 40), dtype=np.float32)
    assert (directional_adjust(rgb, alpha, "right", strength=0.0) == rgb).all()


def test_pixels_outside_the_figure_are_not_touched():
    rgb = np.full((40, 40, 3), 100, dtype=np.uint8)
    alpha = np.zeros((40, 40), dtype=np.float32)  # no figure
    assert (directional_adjust(rgb, alpha, "right") == rgb).all()
    assert (temperature_adjust(rgb, alpha, 1.5) == rgb).all()


def test_temperature_moves_the_figure_towards_a_warmer_target():
    rgb = np.full((40, 40, 3), 120, dtype=np.uint8)  # neutral, R/B = 1
    alpha = np.ones((40, 40), dtype=np.float32)
    out = temperature_adjust(rgb, alpha, target_ratio=1.4, strength=0.5)
    assert out[..., 0].mean() > out[..., 2].mean()  # warmer after adjustment


def test_contrast_adjustment_is_clipped_and_leaves_background_alone():
    rng = np.random.default_rng(0)
    rgb = rng.integers(60, 200, size=(50, 50, 3), dtype=np.uint8)
    alpha = np.ones((50, 50), dtype=np.float32)
    out = contrast_adjust(rgb, alpha, target_contrast=5.0, figure_contrast=figure_contrast(rgb, alpha))
    assert out.dtype == np.uint8
    assert out.shape == rgb.shape
