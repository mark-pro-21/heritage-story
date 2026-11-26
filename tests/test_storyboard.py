"""Tests for storyboard validation: schema shape, duration arithmetic, and cross-field rules."""

import copy
import json
from pathlib import Path

import pytest

from pipeline.validate import ROOT, check_rules, load_json, validate

STORYBOARD_PATH = ROOT / "storyboard.json"


@pytest.fixture
def storyboard():
    return load_json(STORYBOARD_PATH)


def test_committed_storyboard_is_valid(storyboard):
    assert validate(storyboard) == []


def test_storyboard_is_utf8_amharic(storyboard):
    # The narration must survive as Ethiopic script, not be mangled by the encoding.
    narration = storyboard["scenes"][0]["narration_am"]
    assert "ቫስኮ" in narration
    assert "ክርስቶፈር" in narration
    raw = STORYBOARD_PATH.read_bytes().decode("utf-8")  # raises if not UTF-8
    assert "ክርስቶፈር" in raw


def test_shot_count_is_between_8_and_12(storyboard):
    assert 8 <= len(storyboard["shots"]) <= 12


def test_shot_durations_plus_end_card_equal_film_duration(storyboard):
    shot_total = sum(s["duration_seconds"] for s in storyboard["shots"])
    total = shot_total + storyboard["end_card"]["duration_seconds"]
    assert total == pytest.approx(storyboard["project"]["duration_seconds"])


def test_changing_one_shot_duration_breaks_the_sum(storyboard):
    broken = copy.deepcopy(storyboard)
    broken["shots"][0]["duration_seconds"] += 2
    errors = check_rules(broken)
    assert any("must equal project duration" in e for e in errors)


def test_missing_required_field_is_reported(storyboard):
    broken = copy.deepcopy(storyboard)
    del broken["shots"][0]["image_prompt_en"]
    errors = validate(broken)
    assert any("image_prompt_en" in e for e in errors)


def test_wrong_language_code_is_rejected(storyboard):
    broken = copy.deepcopy(storyboard)
    broken["project"]["language"] = "en"  # narration must stay Amharic
    errors = validate(broken)
    assert errors, "a non-Amharic narration language must fail validation"


def test_shot_with_unknown_scene_is_rejected(storyboard):
    broken = copy.deepcopy(storyboard)
    broken["shots"][0]["scene_id"] = "scene_99"
    errors = check_rules(broken)
    assert any("unknown scene" in e for e in errors)


def test_scene_without_shots_is_rejected(storyboard):
    broken = copy.deepcopy(storyboard)
    broken["shots"] = [s for s in broken["shots"] if s["scene_id"] != "scene_06"]
    # Keep the count valid so only the orphan-scene rule fires.
    errors = check_rules(broken)
    assert any("scene_06 has no shots" in e for e in errors)


def test_unknown_character_reference_is_rejected(storyboard):
    broken = copy.deepcopy(storyboard)
    broken["shots"][1]["character_refs"] = ["nobody"]
    errors = check_rules(broken)
    assert any("unknown character ref" in e for e in errors)


def test_duplicate_seeds_are_rejected(storyboard):
    broken = copy.deepcopy(storyboard)
    broken["shots"][1]["seed"] = broken["shots"][0]["seed"]
    errors = check_rules(broken)
    assert any("seeds must be unique" in e for e in errors)


def test_draft_review_status_is_allowed_but_visible(storyboard):
    # Shots stay in draft until the user approves them; the schema must accept that state.
    statuses = {s["review"]["status"] for s in storyboard["shots"]}
    assert statuses <= {"draft", "approved"}
    assert "draft" in statuses


def test_all_shots_remain_draft_until_user_approval(storyboard):
    # Per the user's instruction: nothing is approved for generation until they review it.
    assert all(s["review"]["status"] == "draft" for s in storyboard["shots"])


def test_every_scene_has_fact_checks(storyboard):
    for scene in storyboard["scenes"]:
        assert scene["fact_checks"], f"{scene['id']} has no fact checks"


def test_unverified_claims_are_not_marked_verified(storyboard):
    # The Ottoman artillery claim is disputed, and the faith claim is unverified. Neither may be 'verified'.
    checks = {c["claim_en"]: c["status"] for s in storyboard["scenes"] for c in s["fact_checks"]}
    assert checks["Ottoman artillery"] == "disputed"
    assert checks["He refused to renounce his faith"] == "unverified"


def test_estevao_is_a_character_reference_and_distinct_from_cristovao(storyboard):
    refs = {r["name"]: r for r in storyboard["style"]["character_references"]}
    assert "estevao_da_gama" in refs
    assert refs["estevao_da_gama"]["basis"] == "artistic_interpretation"
    assert "no beard" in refs["estevao_da_gama"]["prompt_en"].lower()


def test_every_character_reference_declares_its_basis(storyboard):
    for ref in storyboard["style"]["character_references"]:
        assert ref["basis"] in {"historical_source", "artistic_interpretation"}
        assert ref["note"]
        assert ref["reference_image"] is None  # no reference image until its licence is recorded


def test_sabla_wangel_prompt_has_no_crown(storyboard):
    refs = {r["name"]: r for r in storyboard["style"]["character_references"]}
    assert "no crown" in refs["empress_sabla_wangel"]["prompt_en"].lower()
