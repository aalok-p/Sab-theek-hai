from src.common.models import (
    Evaluation,
    Extraction,
    Flag,
    Symptom,
    highest_level,
)


def test_empty_extraction_is_safe_and_unclear():
    extraction = Extraction.empty()
    assert extraction.transcript_quality == "unclear"
    assert extraction.symptoms == []
    assert extraction.meds_taken == "not_mentioned"
    assert extraction.mood == "not_clear"
    assert extraction.downplaying is False


def test_evidence_is_trimmed_and_capped_at_140():
    symptom = Symptom(
        kind="dizziness", evidence="  thoda   sa chakkar \n subah  " + "x" * 200
    )
    assert symptom.evidence.startswith("thoda sa chakkar subah")
    assert "\n" not in symptom.evidence
    assert len(symptom.evidence) == 140


def test_one_line_summary_is_capped_at_120():
    extraction = Extraction(one_line_summary="y" * 500)
    assert len(extraction.one_line_summary) == 120


def test_none_lists_are_coerced_to_empty_lists():
    extraction = Extraction(symptoms=None, red_flag_words=None, environment_risks=None)
    assert extraction.symptoms == []
    assert extraction.red_flag_words == []
    assert extraction.environment_risks == []


def test_unknown_fields_are_ignored_not_fatal():
    extraction = Extraction.model_validate(
        {"mood": "good", "symptoms": [], "a_field_from_a_newer_version": 1}
    )
    assert extraction.mood == "good"


def test_round_trip_through_json_safe_dict():
    original = Extraction(
        transcript_quality="clear",
        symptoms=[
            Symptom(
                kind="dizziness",
                severity_hint="mild",
                stated_directly=False,
                evidence="said it was nothing, mentioned dizziness",
            )
        ],
        meds_taken="partial",
        missed_med_names=["BP tablet"],
        mood="neutral",
        activity_changes=["skipped morning walk"],
        environment_risks=["fog_outdoors"],
        downplaying=True,
        red_flag_words=[],
        needs_followup_question="dizziness_when",
        one_line_summary="Fine, but hinted at dizziness",
    )
    again = Extraction.from_dict(original.to_dict())
    assert again == original
    assert again.has_symptom("dizziness")
    assert again.symptom("dizziness").stated_directly is False


def test_highest_level_wins():
    assert highest_level([]) == "green"
    assert highest_level(["green", "amber"]) == "amber"
    assert highest_level(["amber", "red", "green"]) == "red"
    assert highest_level(["red", "amber"]) == "red"


def test_evaluation_helpers():
    evaluation = Evaluation(
        level="amber",
        flags=[Flag(rule_id="amber_mood_3", level="amber", message="Low mood")],
        primary_flag="amber_mood_3",
    )
    assert evaluation.has("amber_mood_3")
    assert evaluation.describe() == ["Low mood"]
