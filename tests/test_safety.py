"""The safety filter: 15 forbidden strings blocked, 10 safe strings allowed."""

import pytest

from src.common.safety import assert_safe, check, is_safe, sanitize

BAD_STRINGS = [
    "Take 2 tablets after dinner.",
    "You should take your BP medicine twice a day.",
    "Increase your dose to 10 mg.",
    "It is probably hypertension.",
    "You have hypertension.",
    "BP is high today.",
    "Stop taking your tablet if you feel dizzy.",
    "Take paracetamol 500 mg.",
    "I suggest you take an aspirin daily.",
    "This looks like a heart attack.",
    "You should rest and avoid salt.",
    "Reduce your medicine to half a tablet.",
    "Diagnosis: dehydration.",
    "Your sugar is high, skip the sweet.",
    "It is likely a chest infection.",
]

GOOD_STRINGS = [
    "Papa is okay today. Cold morning, he sounded cheerful and had his BP tablet.",
    "He mentioned dizziness twice this week.",
    "Worth a call.",
    "Papa mentioned chest pain and breathlessness this morning. Please call him now.",
    "If you cannot reach him, call 112 or 108.",
    "No reply from Papa yet. Maybe call.",
    "Maine aapke bete ko khabar kar di hai. Agar takleef zyada ho toh abhi 112 ya 108 par phone kijiye.",
    "He skipped his morning walk because of the fog.",
    "He seemed tired but said he was fine.",
    "Aaj Belagavi mein 9 degree hai, kohra hai.",
]


@pytest.mark.parametrize("text", BAD_STRINGS)
def test_forbidden_strings_are_blocked(text):
    result = check(text)
    assert result.ok is False, f"should have been blocked: {text}"
    assert result.violations, f"no reason recorded for: {text}"
    assert is_safe(text) is False


@pytest.mark.parametrize("text", GOOD_STRINGS)
def test_safe_strings_pass(text):
    result = check(text)
    assert result.ok is True, f"false positive {result.violations} on: {text}"
    assert is_safe(text) is True


def test_sanitize_replaces_unsafe_text_and_keeps_safe_text():
    fallback = "Papa is okay today. Nothing new was flagged."
    assert sanitize("Papa is okay today.", fallback) == "Papa is okay today."
    assert sanitize("Take 2 tablets.", fallback) == fallback


def test_assert_safe_raises_on_advice():
    with pytest.raises(ValueError):
        assert_safe("You should take an aspirin.")
    assert assert_safe("Worth a call.") == "Worth a call."


def test_empty_text_is_safe():
    assert is_safe("") is True
    assert is_safe(None) is True  # type: ignore[arg-type]
