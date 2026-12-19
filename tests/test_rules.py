"""One test per rule id, plus the boundaries the build plan calls out."""

from src.common.models import Extraction, Symptom
from src.common.rules import backstop_hits, evaluate, needs_alert


def ext(**overrides) -> Extraction:
    data = {
        "transcript_quality": "clear",
        "symptoms": [],
        "meds_taken": "yes",
        "mood": "good",
    }
    data.update(overrides)
    return Extraction(**data)


def dizzy_ext(**overrides) -> Extraction:
    data = {"symptoms": [Symptom(kind="dizziness", severity_hint="mild")]}
    data.update(overrides)
    return ext(**data)


def run(today=None, history=None, transcript="", weather=None):
    return evaluate(today or ext(), history or [], transcript=transcript, weather=weather)


# ---------------------------------------------------------------------------
# green
# ---------------------------------------------------------------------------


def test_green_baseline_has_no_flags():
    result = run()
    assert result.level == "green"
    assert result.flags == []
    assert needs_alert(result) is False


# ---------------------------------------------------------------------------
# red rules
# ---------------------------------------------------------------------------


def test_red_chest_pain():
    result = run(ext(symptoms=[Symptom(kind="chest_pain")]))
    assert result.level == "red"
    assert result.has("red_chest_breath")
    assert needs_alert(result) is True


def test_red_breathless():
    result = run(ext(symptoms=[Symptom(kind="breathless", severity_hint="moderate")]))
    assert result.level == "red"
    assert result.has("red_chest_breath")


def test_red_fall():
    result = run(ext(symptoms=[Symptom(kind="fall", severity_hint="mild")]))
    assert result.level == "red"
    assert result.has("red_fall_hurt")


def test_red_slip_only_when_landing_was_bad():
    mild = run(ext(symptoms=[Symptom(kind="slip", severity_hint="mild")]))
    assert not mild.has("red_fall_hurt")
    assert mild.level != "red"

    severe = run(ext(symptoms=[Symptom(kind="slip", severity_hint="severe")]))
    assert severe.level == "red"
    assert severe.has("red_fall_hurt")


def test_red_speech_face_and_confusion():
    for kind in ("speech_or_face", "confusion"):
        result = run(ext(symptoms=[Symptom(kind=kind)]))
        assert result.level == "red"
        assert result.has("red_speech_face")


def test_red_faint_needs_faint_word_and_dizziness():
    result = run(dizzy_ext(red_flag_words=["behosh"]))
    assert result.level == "red"
    assert result.has("red_faint")

    # the word alone, without dizziness, is not this rule
    alone = run(ext(red_flag_words=["behosh"]))
    assert not alone.has("red_faint")


def test_red_co_risk_closed_room_heating_with_symptom():
    result = run(
        ext(
            environment_risks=["closed_room_heating"],
            symptoms=[Symptom(kind="headache")],
        )
    )
    assert result.level == "red"
    assert result.has("red_co_risk")


def test_amber_co_env_closed_room_heating_alone():
    result = run(ext(environment_risks=["closed_room_heating"]))
    assert result.level == "amber"
    assert result.has("amber_co_env")
    assert not result.has("red_co_risk")


# ---------------------------------------------------------------------------
# amber rules
# ---------------------------------------------------------------------------


def test_amber_dizzy_boundary_one_day_green_two_days_amber():
    one_day = run(dizzy_ext())
    assert one_day.level == "green"
    assert not one_day.has("amber_dizzy_2_of_7")

    two_days = run(dizzy_ext(), history=[dizzy_ext()])
    assert two_days.level == "amber"
    assert two_days.has("amber_dizzy_2_of_7")


def test_amber_meds_boundary_one_miss_green_two_misses_amber():
    one_miss = run(ext(meds_taken="no"))
    assert not one_miss.has("amber_meds_2_of_7")

    two_misses = run(ext(meds_taken="no"), history=[ext(meds_taken="partial")])
    assert two_misses.has("amber_meds_2_of_7")
    assert two_misses.level == "amber"


def test_amber_dizzy_and_meds_is_the_priority():
    result = run(dizzy_ext(), history=[ext(meds_taken="no")])
    assert result.has("amber_dizzy_and_meds")
    assert result.primary_flag == "amber_dizzy_and_meds"


def test_amber_dizzy_and_meds_ignores_old_days():
    result = run(
        dizzy_ext(),
        history=[
            ext(meds_taken="yes"),
            ext(meds_taken="yes"),
            ext(meds_taken="no"),
        ],
    )
    assert not result.has("amber_dizzy_and_meds")


def test_amber_downplay_3_of_7():
    two = run(ext(downplaying=True), history=[ext(downplaying=True)])
    assert not two.has("amber_downplay_3")

    three = run(
        ext(downplaying=True),
        history=[ext(downplaying=True), ext(downplaying=True)],
    )
    assert three.has("amber_downplay_3")
    assert three.level == "amber"


def test_amber_mood_three_in_a_row_but_not_three_scattered():
    consecutive = run(
        ext(mood="low"),
        history=[ext(mood="anxious"), ext(mood="low")],
    )
    assert consecutive.has("amber_mood_3")

    scattered = run(
        ext(mood="low"),
        history=[ext(mood="good"), ext(mood="low")],
    )
    assert not scattered.has("amber_mood_3")


def test_amber_activity_stopped_walking_after_fog():
    result = run(
        ext(activity_changes=["skipped morning walk"]),
        weather={"temp_c": 9, "summary": "cold, fog", "fog": True},
    )
    assert result.level == "amber"
    assert result.has("amber_activity")


def test_highest_level_wins_and_keeps_amber_flags():
    result = run(
        dizzy_ext(
            symptoms=[
                Symptom(kind="dizziness"),
                Symptom(kind="chest_pain"),
            ],
            downplaying=True,
        ),
        history=[ext(downplaying=True), ext(meds_taken="no")],
    )
    assert result.level == "red"
    assert result.has("red_chest_breath")
    assert result.has("amber_dizzy_and_meds")


# ---------------------------------------------------------------------------
# keyword backstop
# ---------------------------------------------------------------------------


def test_backstop_forces_red_on_a_clean_extraction():
    result = run(ext(), transcript="subah se seene mein dard hai")
    assert result.level == "red"
    assert result.has("backstop_red_words")
    assert result.backstop_hits


def test_backstop_catches_breathlessness_phrasing():
    result = run(ext(), transcript="saans nahi aa rahi, thoda ghabrahat hai")
    assert result.level == "red"
    assert "saans" in result.backstop_hits
    assert "ghabrahat" in result.backstop_hits


def test_backstop_does_not_fire_on_an_ordinary_sentence():
    assert backstop_hits("aaj khana theek tha, thoda ghooma") == []
    assert run(ext(), transcript="aaj khana theek tha").level == "green"


# ---------------------------------------------------------------------------
# input handling
# ---------------------------------------------------------------------------


def test_accepts_plain_dicts_from_dynamodb():
    result = evaluate(
        {"symptoms": [{"kind": "fall"}], "mood": "good"},
        history=[{"mood": "low"}, {"mood": "low"}],
    )
    assert result.level == "red"
    assert result.has("red_fall_hurt")


def test_history_is_capped_at_six_prior_days():
    history = [ext(meds_taken="no") for _ in range(20)]
    result = run(ext(), history=history)
    assert "of the last 7 days" in next(
        flag.message for flag in result.flags if flag.rule_id == "amber_meds_2_of_7"
    )
