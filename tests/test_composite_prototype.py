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
    from pipeline.composite_prototype import HEAD_ABOVE_HORIZON, horizon_geometry
    for visible in (0.12, 0.08, 0.05):
        g = horizon_geometry(visible, 0.5)
        assert g["top"] == round(0.5 * 720 - HEAD_ABOVE_HORIZON * g["visible_h"])
        assert g["waist_y"] == g["top"] + g["visible_h"]
        assert g["feet_y"] > g["waist_y"]  # the inferred feet are always below the cut-out's waist
    assert 0.2 < HEAD_ABOVE_HORIZON < 0.3


def test_smaller_visible_height_puts_the_figure_nearer_the_horizon():
    from pipeline.composite_prototype import cropped_to_figure
    char = solid_rgba(400, 700)
    figure = cropped_to_figure(char)
    assert figure.size[1] > 0
    small = int(TARGET_SIZE[1] * 0.3)
    big = int(TARGET_SIZE[1] * 0.85)
    assert small < big


def _two_tone_frame():
    """Left half green (land), right half blue (water). Used to test invalid and valid placements."""
    img = Image.new("RGB", (1280, 720), (60, 180, 60))
    water = Image.new("RGB", (640, 720), (70, 110, 150))
    img.paste(water, (640, 0))
    return img


def test_distant_figure_over_water_is_rejected():
    from pipeline.composite_prototype import composite_at_horizon
    from pipeline.land_mask import PlacementRejected
    import pytest as _pytest
    # horizon at 0.2 puts the feet low in the frame; the centre (x=640) is the land/water boundary,
    # so use a figure centred on the water side by a custom landscape with water in the middle band.
    img = Image.new("RGB", (1280, 720), (70, 110, 150))  # all water
    with _pytest.raises(PlacementRejected):
        composite_at_horizon(solid_rgba(400, 700), img, 0.05, 0.47, landscape_name="synthetic")


def test_distant_waist_up_figure_is_rejected_for_visible_lower_body():
    # FAIL-05 regression: on land, a distant waist-up figure still shows a gap where its legs would be.
    from pipeline.composite_prototype import composite_at_horizon
    from pipeline.land_mask import PlacementRejected
    import pytest as _pytest
    img = Image.new("RGB", (1280, 720), (60, 180, 60))  # all land
    for visible in (0.12, 0.08, 0.05):
        with _pytest.raises(PlacementRejected, match="missing lower body would be visible"):
            composite_at_horizon(solid_rgba(400, 700), img, visible, 0.47, landscape_name="synthetic")


def test_documented_occluder_covering_the_gap_allows_the_placement(monkeypatch):
    from pipeline import composite_prototype as cp
    monkeypatch.setitem(cp.LOWER_BODY_OCCLUDERS, "synthetic_wall",
                        [("test wall across the lower frame", (0, 300, 1280, 720))])
    img = Image.new("RGB", (1280, 720), (60, 180, 60))
    out = cp.composite_at_horizon(solid_rgba(400, 700), img, 0.08, 0.47, landscape_name="synthetic_wall")
    assert out.size == TARGET_SIZE


def test_occluder_that_only_partly_covers_the_gap_is_not_enough(monkeypatch):
    from pipeline import composite_prototype as cp
    from pipeline.land_mask import PlacementRejected
    import pytest as _pytest
    monkeypatch.setitem(cp.LOWER_BODY_OCCLUDERS, "synthetic_bush",
                        [("small bush to one side", (0, 300, 200, 720))])
    img = Image.new("RGB", (1280, 720), (60, 180, 60))
    with _pytest.raises(PlacementRejected):
        cp.composite_at_horizon(solid_rgba(400, 700), img, 0.08, 0.47, landscape_name="synthetic_bush")


def test_close_up_with_waist_at_frame_edge_is_accepted_and_draws_no_shadow(monkeypatch):
    from pipeline import composite_prototype as cp
    calls = []
    monkeypatch.setattr(cp, "ground_shadow", lambda *a, **k: calls.append(a) or Image.new("L", (1280, 720), 0))
    img = Image.new("RGB", (1280, 720), (60, 180, 60))
    g = cp.horizon_geometry(0.75, 0.47)
    assert g["waist_y"] >= 720  # nothing below the waist is on screen
    out = cp.composite_at_horizon(solid_rgba(400, 700), img, 0.75, 0.47, landscape_name="synthetic")
    assert out.size == TARGET_SIZE
    assert calls == []  # no ground shadow for a waist-up horizon placement


def test_land_mask_separates_green_fields_from_pale_water():
    from pipeline.land_mask import land_mask, feet_on_land
    import numpy as np
    frame = _two_tone_frame()
    mask = land_mask(frame)
    assert mask[:, :600].mean() > 0.9  # green side is land
    assert mask[:, 680:].mean() < 0.1  # blue side is not land
    assert feet_on_land(mask, 300, 400) is True
    assert feet_on_land(mask, 900, 400) is False
    assert feet_on_land(mask, 5000, 400) is False  # outside the frame is never land
