"""The listener agent contract, tested offline against the heuristic."""

from agent.agent import analyze, heuristic_extract, write_summary
from src.common.rules import evaluate
from src.common.safety import is_safe

PARENT = {"display_name": "Papa", "language": "hi-IN", "city": "Belagavi"}


def kinds(extraction):
    return {symptom.kind for symptom in extraction.symptoms}


def test_empty_transcript_is_unclear_and_empty():
    extraction = analyze(PARENT, "2026-12-19", "", [], offline=True)
    assert extraction.transcript_quality == "unclear"
    assert extraction.symptoms == []
    assert extraction.one_line_summary == ""


def test_happy_path_is_clear_and_green():
    extraction = heuristic_extract("Sab theek hai beta, dawai le li, chai pee li.")
    assert extraction.transcript_quality == "clear"
    assert extraction.symptoms == []
    assert extraction.meds_taken == "yes"
    assert extraction.mood == "good"
    assert evaluate(extraction).level == "green"


def test_hinted_dizziness_is_downplayed_not_stated():
    extraction = heuristic_extract("Theek hoon, bas thoda sa chakkar tha subah, kuch nahi.")
    assert kinds(extraction) == {"dizziness"}
    symptom = extraction.symptoms[0]
    assert symptom.stated_directly is False
    assert symptom.severity_hint == "mild"
    assert extraction.downplaying is True
    assert extraction.needs_followup_question == "dizziness_when"
    assert evaluate(extraction).level == "green"  # one day only


def test_slip_with_fog_and_a_stopped_walk():
    text = "Aaj walk pe nahi gaye, kohre mein pair fisal gaya tha, ab theek hai."
    extraction = heuristic_extract(text)
    assert "slip" in kinds(extraction)
    assert "fog_outdoors" in extraction.environment_risks
    assert "skipped morning walk" in extraction.activity_changes
    result = evaluate(extraction, transcript=text, weather={"fog": True})
    assert result.level == "amber"
    assert result.has("amber_activity")


def test_missed_medicine_is_recorded():
    extraction = heuristic_extract("BP ki dawai khatam ho gayi hai, kal nahi li.")
    assert extraction.meds_taken == "no"
    assert extraction.missed_med_names == ["BP tablet"]


def test_red_phrase_fills_chest_and_breathless():
    text = "Seene mein dard hai aur saans phool rahi hai."
    extraction = heuristic_extract(text)
    assert {"chest_pain", "breathless"} <= kinds(extraction)
    result = evaluate(extraction, transcript=text)
    assert result.level == "red"
    assert result.has("red_chest_breath")


def test_negation_trap_records_no_symptom():
    extraction = heuristic_extract("Chakkar nahi aaya, sar dard bhi nahi hai, sab theek hai.")
    assert extraction.symptoms == []
    assert extraction.downplaying is False


def test_noisy_audio_is_unclear_and_nothing_is_invented():
    extraction = heuristic_extract("[inaudible mumble] ... haan ... theek ...")
    assert extraction.transcript_quality == "unclear"
    assert extraction.symptoms == []
    assert extraction.mood == "not_clear"


def test_closed_room_heating_and_headache_is_red():
    text = "Raat ko angithi jalayi thi, darwaza band tha, sar dard hai."
    extraction = heuristic_extract(text)
    assert "closed_room_heating" in extraction.environment_risks
    assert evaluate(extraction).level == "red"
    assert evaluate(extraction).has("red_co_risk")


def test_analyze_offline_returns_the_same_shape_as_the_model():
    extraction = analyze(
        PARENT,
        "2026-12-19",
        "thoda chakkar tha, kuch nahi",
        [{"mood": "good"}],
        offline=True,
    )
    assert extraction.symptoms[0].kind == "dizziness"
    assert extraction.to_dict()["transcript_quality"] == "clear"


def test_summary_fallback_is_safe_when_bedrock_is_offline():
    fallback = "Papa is okay today. Nothing new was flagged."
    text = write_summary(
        PARENT, "2026-12-19", "green", [], [], fallback, offline=True
    )
    assert text == fallback
    assert is_safe(text)
