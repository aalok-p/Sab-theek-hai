"""Every i18n template renders, with and without fog, cold and warm."""

from datetime import date

import pytest

from src.common.i18n import (
    describe_flags,
    render_checkin,
    render_child_no_reply,
    render_followup,
    render_neighbour,
    render_nudge,
    render_red_parent,
    render_summary_fallback,
    render_unclear,
    render_welcome,
)
from src.common.safety import is_safe

PARENT = {
    "display_name": "Papa",
    "city": "Belagavi",
    "meds": [{"name": "BP tablet", "time": "morning"}],
}


@pytest.mark.parametrize("day", list(range(23, 30)))
def test_checkin_renders_every_weekday(day):
    text = render_checkin(PARENT, {"temp_c": 9, "fog": True}, date(2026, 12, day))
    assert "Papa" in text
    assert "Belagavi" in text
    assert "9 degree" in text
    assert "Garam kapde" in text
    assert "kohra" in text
    assert "{" not in text and "}" not in text


def test_checkin_cold_thresholds():
    cold = render_checkin(PARENT, {"temp_c": 11}, "2026-12-19")
    assert "Garam kapde" in cold
    assert "angithi" in cold

    cool = render_checkin(PARENT, {"temp_c": 15}, "2026-12-19")
    assert "Halka sweater" in cool
    assert "Garam kapde" not in cool
    assert "angithi" not in cool


def test_checkin_warm_day_has_no_cold_or_angithi_text():
    warm = render_checkin(PARENT, {"temp_c": 28, "summary": "clear"}, "2026-12-19")
    assert "Garam kapde" not in warm
    assert "sweater" not in warm
    assert "angithi" not in warm
    assert "kohra" not in warm


def test_checkin_without_medicines_uses_generic_question():
    text = render_checkin({"display_name": "Mummy", "city": "Pune"}, {"temp_c": 20})
    assert "Dawai waqt par li?" in text


def test_checkin_has_no_unfilled_placeholders_for_missing_weather():
    text = render_checkin(PARENT, None, "2026-12-19")
    assert "thanda" in text
    assert "{" not in text


def test_other_templates_render():
    assert "Papa" in render_welcome(PARENT)
    assert "voice note" in render_nudge(PARENT)
    assert "dobara" in render_unclear()
    assert "112" in render_red_parent(PARENT)
    assert "Papa" in render_child_no_reply("Papa")
    assert "Papa" in render_neighbour("Papa")
    assert "chakkar" in render_followup("dizziness_when").lower()
    assert render_followup("none") == ""


def test_fallback_summary_is_safe_and_names_the_parent():
    for level in ("green", "amber", "red"):
        text = render_summary_fallback(
            PARENT, level, ["red_chest_breath", "amber_meds_2_of_7"]
        )
        assert "Papa" in text
        assert is_safe(text), text


def test_describe_flags_skips_unknown_ids():
    assert describe_flags(["amber_mood_3", "not_a_rule"]) == [
        "Mood has been low for a few days."
    ]
