"""Ethiopian-setting experiment: two calls, same seed and sizes as shot 8, only the prompt changes."""

from pipeline.experiment_ethiopia import ETHIOPIA_MAX_CALLS, ETHIOPIA_PROMPT, build_plan
from pipeline.experiment_shot8 import build_plan as shot8_plan


def test_plan_is_two_reference_guided_calls():
    plan = build_plan()
    assert len(plan) == ETHIOPIA_MAX_CALLS == 2
    assert all(step.use_character_reference for step in plan)


def test_only_the_prompt_changes_from_shot8():
    ethiopia = build_plan()
    shot8 = shot8_plan()
    assert [(s.width, s.height, s.seed) for s in ethiopia] == [(s.width, s.height, s.seed) for s in shot8]
    assert [s.name for s in ethiopia] == ["ethiopia_portrait", "ethiopia_landscape"]


def test_prompt_names_the_setting_and_forces_and_keeps_the_equipment_direction():
    text = ETHIOPIA_PROMPT.lower()
    for required in ("ethiopian highlands", "adal", "acacia", "buff leather coat", "same face",
                     "no fantasy", "no modern items"):
        assert required in text, f"missing: {required}"


def test_prompt_drops_the_terms_that_were_rejected_or_are_weapon_detail():
    # Approved removals after the content-safety rejection of the first Ethiopia prompt.
    text = ETHIOPIA_PROMPT.lower()
    for removed in ("gunsmoke", "matchlock", "musket", "bandolier", "cross-hilt", "hide shield"):
        assert removed not in text, f"should have been removed: {removed}"
