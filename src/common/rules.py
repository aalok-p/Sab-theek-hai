"""Deterministic escalation rules. The model extracts; this file decides.

Every rule has a stable id that is stored on the check-in and shown on the
dashboard, so any alert can be explained line by line.

Level rules (build plan section 11)
-----------------------------------
red_chest_breath      chest pain or breathlessness today
red_fall_hurt         fall, or slip with a moderate/severe hint
red_speech_face       speech/face change or confusion
red_faint             "behosh"/"gir gaye" together with dizziness
red_co_risk           closed-room heating + headache/dizziness/weakness
amber_co_env          closed-room heating alone
amber_dizzy_2_of_7    dizziness on 2+ of the last 7 days
amber_meds_2_of_7     meds no/partial on 2+ of the last 7 days
amber_dizzy_and_meds  dizziness and a missed medicine within 3 days
amber_downplay_3      downplaying on 3 of 7 days
amber_mood_3          low/anxious mood on 3 days in a row
amber_activity        stopped a regular walk after a slip or fog
green                 none of the above

A keyword backstop runs over the raw transcript as well, so a model miss on a
red word cannot go quiet: that adds ``backstop_red_words`` at red level.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from src.common.models import (
    Evaluation,
    Extraction,
    Flag,
    Level,
    highest_level,
)

RED = "red"
AMBER = "amber"
GREEN = "green"

# --------------------------------------------------------------------------
# Keyword backstop: short, blunt, in Hindi and English spellings.
# Extend this list after Friday's real audio (build plan section 11).
# --------------------------------------------------------------------------
# (label, pattern, negation_sensitive). Distress phrases such as "saans nahi
# aa rahi" contain a negation word on purpose, so they skip the negation check.
_BACKSTOP: list[tuple[str, re.Pattern[str], bool]] = [
    ("chest", re.compile(r"\bchest\b", re.I), True),
    (
        "seene_mein_dard",
        re.compile(
            r"\bse{1,2}ne\s+me(?:in)?\s+dard\b|\bchhati\s+me(?:in)?\s+dard\b",
            re.I,
        ),
        True,
    ),
    (
        "saans",
        re.compile(
            r"\bsaans\s+(?:nahi|nahin)\b|\bsaans\s+(?:phool|fool)\b|"
            r"\bsaans\s+lene\s+mein\s+(?:dikkat|takleef)\b|\bsaans\s+kam\b",
            re.I,
        ),
        False,
    ),
    (
        "breathing",
        re.compile(
            r"\bbreathless\b|\bbreathing\s+(?:problem|difficulty|dikkat|takleef)\b|"
            r"\bshort(?:ness)?\s+of\s+breath\b",
            re.I,
        ),
        False,
    ),
    ("behosh", re.compile(r"\bbehosh\b|\bunconscious\b|\bbehoshi\b", re.I), True),
    (
        "gir_gaye",
        re.compile(r"\bgir\s+gay[aei]\b|\bgir\s+pad[aei]\b|\bfell\s+down\b", re.I),
        True,
    ),
    ("ghabrahat", re.compile(r"\bghabrahat\b|\bghabrata\b|\bghabra\b", re.I), True),
    (
        "speech_face",
        re.compile(
            r"\bbatchit\b|\bbaat\s+karne\s+mein\b|\bface\s+(?:sunk|droop|tedha)\b",
            re.I,
        ),
        True,
    ),
]

_NEGATION_RE = re.compile(r"\b(?:nahi|nahin|nah|no|not)\b", re.I)


def _negated_after(text: str, end: int) -> bool:
    """True when the same clause denies the word that just ended at ``end``."""
    window = text[end : end + 18]
    for index, character in enumerate(window):
        if character in ".,;!?":
            window = window[:index]
            break
    return bool(_NEGATION_RE.search(window))


_FAINT_RE = re.compile(
    r"\bbehosh\b|\bunconscious\b|\bgir\s+gay[aei]\b|\bgir\s+pad[aei]\b", re.I
)

_WALK_STOP_WORDS = ("walk", "tehal", "ghoom", "morning walk")
_WALK_STOP_NEGATIONS = ("no", "not", "nahi", "nahin", "skip", "stop", "band", "miss", "bed")


def backstop_hits(transcript: str | None) -> list[str]:
    """Labels for every red-flag word found in the raw transcript.

    Negated mentions ("seene mein dard nahi hai") do not fire; distress phrases
    that contain "nahi" themselves ("saans nahi aa rahi") do.
    """
    if not transcript:
        return []
    hits: list[str] = []
    for label, pattern, negation_sensitive in _BACKSTOP:
        for match in pattern.finditer(transcript):
            if negation_sensitive and _negated_after(transcript, match.end()):
                continue
            hits.append(label)
            break
    return hits


def _as_extraction(value: Extraction | dict[str, Any] | None) -> Extraction:
    return Extraction.from_dict(value)


def _window(
    today: Extraction, history: Iterable[Extraction | dict[str, Any]] | None
) -> list[Extraction]:
    """Today first, then the most recent history, capped at seven days."""
    days = [today]
    for item in list(history or [])[:6]:
        days.append(_as_extraction(item))
    return days


def _slip_is_serious(today: Extraction) -> bool:
    slip = today.symptom("slip")
    return bool(slip and slip.severity_hint in ("moderate", "severe"))


def _faint_with_dizziness(today: Extraction, transcript: str | None) -> bool:
    words = {word.lower() for word in today.red_flag_words}
    heard = bool(_FAINT_RE.search(transcript or "")) or bool(
        words & {"behosh", "gir gaye", "gir gaya", "unconscious", "gir pad gaya"}
    )
    return heard and today.has_symptom("dizziness")


def _stopped_walking(
    today: Extraction, days: list[Extraction], weather: dict[str, Any] | None
) -> bool:
    changes = " ".join(today.activity_changes).lower()
    if not any(word in changes for word in _WALK_STOP_WORDS):
        return False
    if not any(word in changes for word in _WALK_STOP_NEGATIONS):
        return False

    had_slip_or_fog = any(
        day.has_symptom("slip") or day.has_symptom("fall") for day in days
    )
    weather = weather or {}
    summary = str(weather.get("summary", "")).lower()
    fog = bool(weather.get("fog")) or "fog" in summary or "kohra" in summary
    return had_slip_or_fog or fog


def _add(flags: list[Flag], rule_id: str, level: Level, message: str) -> None:
    flags.append(Flag(rule_id=rule_id, level=level, message=message))


def evaluate(
    today: Extraction | dict[str, Any],
    history: Iterable[Extraction | dict[str, Any]] | None = None,
    transcript: str | None = None,
    weather: dict[str, Any] | None = None,
) -> Evaluation:
    """Return the level, the fired rule ids and plain-language messages.

    ``history`` is the last stored extractions, newest first. The 7-day window
    includes today. The highest level wins; a red rule also means the caller
    writes an alert row.
    """
    today_ext = _as_extraction(today)
    days = _window(today_ext, history)
    kinds = today_ext.symptom_kinds()
    flags: list[Flag] = []

    # ---- red: same day ---------------------------------------------------
    if "chest_pain" in kinds or "breathless" in kinds:
        _add(
            flags,
            "red_chest_breath",
            RED,
            "Chest pain or breathlessness mentioned today",
        )

    if "fall" in kinds or _slip_is_serious(today_ext):
        _add(flags, "red_fall_hurt", RED, "A fall, or a slip with a bad landing")

    if "speech_or_face" in kinds or "confusion" in kinds:
        _add(
            flags,
            "red_speech_face",
            RED,
            "Speech or face change, or confusion, mentioned today",
        )

    if _faint_with_dizziness(today_ext, transcript):
        _add(flags, "red_faint", RED, "Fainting or going down together with dizziness")

    if today_ext.has_risk("closed_room_heating"):
        co_symptoms = kinds & {"headache", "dizziness", "weakness"}
        if co_symptoms:
            _add(
                flags,
                "red_co_risk",
                RED,
                "Closed-room heating together with headache, dizziness or weakness",
            )
        else:
            _add(
                flags,
                "amber_co_env",
                AMBER,
                "Heating in a closed room, with no symptom reported",
            )

    # ---- amber: patterns across the week ---------------------------------
    dizzy_days = sum(1 for day in days if day.has_symptom("dizziness"))
    if dizzy_days >= 2:
        _add(
            flags,
            "amber_dizzy_2_of_7",
            AMBER,
            f"Dizziness on {dizzy_days} of the last {len(days)} days",
        )

    missed_days = [day for day in days if day.meds_taken in ("no", "partial")]
    if len(missed_days) >= 2:
        _add(
            flags,
            "amber_meds_2_of_7",
            AMBER,
            f"A medicine was skipped or partly taken on {len(missed_days)} of the last {len(days)} days",
        )

    last_three = days[:3]
    recent_dizzy = any(day.has_symptom("dizziness") for day in last_three)
    recent_missed = any(day.meds_taken in ("no", "partial") for day in last_three)
    if recent_dizzy and recent_missed:
        _add(
            flags,
            "amber_dizzy_and_meds",
            AMBER,
            "Dizziness and a missed medicine in the last 3 days — worth a call",
        )

    if sum(1 for day in days if day.downplaying) >= 3:
        _add(
            flags,
            "amber_downplay_3",
            AMBER,
            "Said everything was fine on 3 days while also mentioning a change",
        )

    if len(days) >= 3 and all(day.mood in ("low", "anxious") for day in days[:3]):
        _add(
            flags,
            "amber_mood_3",
            AMBER,
            "Low or anxious mood on 3 days in a row",
        )

    if _stopped_walking(today_ext, days, weather):
        _add(
            flags,
            "amber_activity",
            AMBER,
            "Stopped a regular walk after a slip or fog",
        )

    # ---- keyword backstop (model misses cannot go quiet) ------------------
    hits = backstop_hits(transcript)
    if hits:
        _add(
            flags,
            "backstop_red_words",
            RED,
            "Red-flag words heard: " + ", ".join(hits),
        )

    level = highest_level([flag.level for flag in flags])
    primary: str | None = None
    if flags:
        # Dizziness + a missed medicine is the priority amber from the plan.
        if any(flag.rule_id == "amber_dizzy_and_meds" for flag in flags):
            primary = "amber_dizzy_and_meds"
        else:
            primary = next(
                (flag.rule_id for flag in flags if flag.level == RED), flags[0].rule_id
            )

    return Evaluation(
        level=level,
        flags=flags,
        primary_flag=primary,
        backstop_hits=hits,
    )


def needs_alert(evaluation: Evaluation) -> bool:
    """Red is the only level that interrupts the family immediately."""
    return evaluation.level == RED


def evidence_lines(extraction: Extraction | dict[str, Any]) -> list[str]:
    """Short paraphrases stored on the check-in (max 3, never the transcript)."""
    ext = _as_extraction(extraction)
    lines = [symptom.evidence for symptom in ext.symptoms if symptom.evidence]
    if ext.one_line_summary:
        lines.insert(0, ext.one_line_summary)
    return lines[:3]
