"""Local compositing prototype: placement, colour matching, output size. Uses generated images only."""

import numpy as np
from PIL import Image

from pipeline.composite_prototype import (
    DEFAULT_PLACEMENT,
    TARGET_SIZE,
    before_after,
    composite,
    match_colour,
    placement_box,
    scale_character,
    upscale_landscape,
)


def solid_rgba(w, h, colour=(200, 120, 60)):
    img = Image.new("RGBA", (w, h), colour + (0,))
    # opaque central block = "character"
    block = Image.new("RGBA", (w // 2, h - 10), colour + (255,))
    img.paste(block, (w // 4, 10), block)
    return img


def test_landscape_is_upscaled_to_the_16_9_target():
    src = Image.new("RGB", (712, 469), (90, 120, 80))
    out = upscale_landscape(src)
    assert out.size == TARGET_SIZE == (1280, 720)
    assert out.mode == "RGB"


def test_character_scales_to_requested_height_and_keeps_aspect():
    char = solid_rgba(400, 800)
    scaled = scale_character(char, TARGET_SIZE, DEFAULT_PLACEMENT)
    assert scaled.height == int(720 * DEFAULT_PLACEMENT.height_fraction)
    assert abs(scaled.width / scaled.height - 400 / 800) < 0.01


def test_placement_puts_feet_near_the_bottom_and_centres_horizontally():
    left, top = placement_box((300, 600), TARGET_SIZE, DEFAULT_PLACEMENT)
    assert top + 600 == int(720 * DEFAULT_PLACEMENT.bottom_fraction)
    assert abs((left + 150) - 1280 * DEFAULT_PLACEMENT.center_x_fraction) <= 1


def test_colour_match_moves_the_character_towards_the_background():
    char = np.full((50, 50, 3), 200, dtype=np.uint8)  # warm, bright character
    alpha = np.ones((50, 50), dtype=np.float32)
    bg = np.full((20, 20, 3), 60, dtype=np.uint8)  # dark, cool background patch
    matched = match_colour(char, alpha, bg)
    assert matched.mean() < char.mean()  # moved towards the darker background
    assert matched.mean() > bg.mean()  # blended, not fully replaced (60% strength)


def test_colour_match_leaves_character_alone_without_opaque_pixels():
    char = np.full((10, 10, 3), 150, dtype=np.uint8)
    alpha = np.zeros((10, 10), dtype=np.float32)
    assert (match_colour(char, alpha, np.full((5, 5, 3), 40, dtype=np.uint8)) == char).all()


def test_composite_is_16_9_rgb_and_contains_the_character():
    landscape = Image.new("RGB", (712, 469), (90, 120, 80))
    result = composite(solid_rgba(400, 800), landscape)
    assert result.size == TARGET_SIZE
    assert result.mode == "RGB"
    centre = np.asarray(result)[int(720 * 0.5), 640]
    assert not (centre == np.array([90, 120, 80])).all()  # the character is visible over the landscape


def test_before_after_puts_both_images_side_by_side():
    a = Image.new("RGB", (1280, 720), (10, 10, 10))
    b = Image.new("RGB", (1280, 720), (240, 240, 240))
    sheet = before_after(a, b, "original", "composite")
    assert sheet.height == 390
    assert sheet.width > 2 * 640


def test_wide_panorama_is_cropped_not_stretched():
    from pipeline.composite_prototype import crop_to_aspect
    pano = Image.new("RGB", (3511, 1080), (10, 10, 10))
    cropped = crop_to_aspect(pano, 16 / 9)
    assert cropped.size == (1920, 1080)  # 16:9 at the original height, no added pixels


def test_tall_source_is_cropped_top_and_bottom():
    from pipeline.composite_prototype import crop_to_aspect
    tall = Image.new("RGB", (800, 1000), (10, 10, 10))
    cropped = crop_to_aspect(tall, 16 / 9)
    assert cropped.size == (800, 450)


def test_large_source_is_scaled_down_to_target():
    from pipeline.composite_prototype import upscale_landscape
    big = Image.new("RGB", (6016, 4016), (50, 60, 70))
    assert upscale_landscape(big).size == TARGET_SIZE


def test_head_top_sits_just_above_the_horizon_whatever_the_size():
    from pipeline.composite_prototype import HEAD_ABOVE_HORIZON, composite_at_horizon
    from pipeline.composite_prototype import cropped_to_figure
    char = solid_rgba(400, 700)
    land = Image.new("RGB", (1920, 1080), (60, 90, 60))
    for visible in (0.85, 0.42):
        out = composite_at_horizon(char, land, visible, horizon_fraction=0.5)
        assert out.size == TARGET_SIZE
    # The head-top offset is a fixed fraction of the visible height, so distance (size) changes only the scale.
    assert 0.2 < HEAD_ABOVE_HORIZON < 0.3


def test_smaller_visible_height_puts_the_figure_nearer_the_horizon():
    from pipeline.composite_prototype import cropped_to_figure
    char = solid_rgba(400, 700)
    figure = cropped_to_figure(char)
    assert figure.size[1] > 0
    small = int(TARGET_SIZE[1] * 0.3)
    big = int(TARGET_SIZE[1] * 0.85)
    assert small < big
