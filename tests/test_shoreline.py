"""Phase 3: reviewed Lake Hashenge shoreline mask. Deterministic, boundary and invalid-placement tests."""

import hashlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from pipeline import shoreline as sl
from pipeline.composite_prototype import composite_at_horizon
from pipeline.land_mask import PlacementRejected

ROOT = Path(__file__).resolve().parent.parent
LAKE_ORIGINAL = ROOT / "outputs" / "prototype" / "sources" / "lake_hashenge_cc_by_sa_3.0.jpg"
LAKE_SHA256 = "bd75a3d110d19fe813525110221636b55cb051cd14af44a472274b439f9a5966"


def solid_rgba(w, h):
    img = Image.new("RGBA", (w, h), (200, 120, 60, 0))
    block = Image.new("RGBA", (w // 2, h - 10), (200, 120, 60, 255))
    img.paste(block, (w // 4, 10), block)
    return img


def test_mask_has_expected_shape_and_only_three_classes():
    mask = sl.build_mask()
    assert mask.shape == (720, 1280)
    assert set(np.unique(mask).tolist()) == {0, 128, 255}


def test_mask_is_deterministic():
    assert (sl.build_mask() == sl.build_mask()).all()


def test_only_the_defined_frame_size_is_accepted():
    with pytest.raises(ValueError):
        sl.build_mask((1920, 1080))


def test_water_point_is_rejected_for_distant_placement():
    mask = sl.build_mask()
    ok, reason = sl.placement_allowed(mask, 640, 300)  # above the shoreline: not land (water, hills or sky)
    assert ok is False and "not land" in reason


def test_uncertain_shoreline_band_is_rejected():
    mask = sl.build_mask()
    shore_y = int(round(sl._shoreline_y_at(640)))
    ok, reason = sl.placement_allowed(mask, 640, shore_y)
    assert ok is False and "uncertain" in reason


def test_clear_land_point_is_accepted():
    mask = sl.build_mask()
    ok, _ = sl.placement_allowed(mask, 640, 600)
    assert ok is True


def test_outside_the_frame_is_rejected():
    mask = sl.build_mask()
    ok, reason = sl.placement_allowed(mask, 640, 5000)
    assert ok is False and "outside" in reason


def test_twelve_percent_lake_placement_is_now_rejected_fail05_regression():
    # The 12% composite was accepted on land but failed visual review: the figure floated over the
    # water with its legs missing. It must now be rejected for the visible lower-body gap.
    img = Image.new("RGB", (712, 469), (90, 120, 80))
    with pytest.raises(PlacementRejected, match="missing lower body"):
        composite_at_horizon(solid_rgba(400, 700), img, 0.12, 0.47, landscape_name="lake_hashenge")
    with pytest.raises(PlacementRejected):
        composite_at_horizon(solid_rgba(400, 700), img, 0.08, 0.47, landscape_name="lake_hashenge")


def test_original_lake_image_is_unchanged_when_present():
    if not LAKE_ORIGINAL.exists():
        pytest.skip("local original not present in this checkout")
    assert hashlib.sha256(LAKE_ORIGINAL.read_bytes()).hexdigest() == LAKE_SHA256
