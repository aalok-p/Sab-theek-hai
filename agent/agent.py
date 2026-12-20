"""The listener agent.

``analyze()`` is the frozen contract from the build plan:

    analyze(parent, date, transcript, history) -> Extraction

The Strands/Bedrock call lives behind one wrapper (``_structured``) so a version
change only touches one function. Two fallbacks keep the demo alive:

* no model id / no AWS access -> a deterministic heuristic extractor
* Bedrock error or throttle     -> the same heuristic extractor

The heuristic is also what makes ``pytest`` and ``run_evals.py`` work offline.
It is intentionally simple and is never allowed to decide the alert level: it
only fills the schema, exactly like the model.
"""

from __future__ import annotations

import json
import logging
import os
import re
from functools import lru_cache
from typing import Any

from src.common.models import Extraction, Symptom

from .prompts import (
    SYSTEM_PROMPT,
    build_summary_prompt,
    build_user_prompt,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

MAX_TRANSCRIPT_CHARS = 1500


# ---------------------------------------------------------------------------
# Bedrock / Strands
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _model_id() -> str | None:
    """Resolution order: env MODEL_ID, SSM MODEL_ID_PARAM, then offline."""
    direct = os.environ.get("MODEL_ID")
    if direct:
        return direct

    param = os.environ.get("MODEL_ID_PARAM")
    if not param:
        return None
    try:
        import boto3

        client = boto3.client("ssm", region_name=os.environ.get("AWS_REGION"))
        return client.get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    except Exception:  # pragma: no cover - depends on AWS
        logger.warning("could not read model id from SSM; using offline extractor")
        return None


def _offline_default() -> bool:
    flag = os.environ.get("STH_OFFLINE", "").lower()
    if flag in ("1", "true", "yes"):
        return True
    return _model_id() is None


def _structured(transcript_prompt: str, model_id: str) -> Extraction:
    """Only this function touches the Strands structured-output API."""
    from strands import Agent
    from strands.models import BedrockModel

    model = BedrockModel(
        model_id=model_id,
        region_name=os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION"),
        temperature=0.1,
    )
    agent = Agent(model=model, system_prompt=SYSTEM_PROMPT)
    # strands-agents 1.70: agent.structured_output(Model, prompt)
    return agent.structured_output(Extraction, transcript_prompt)


def _clean_transcript(transcript: str) -> str:
    text = (transcript or "").strip()
    if len(text) > MAX_TRANSCRIPT_CHARS:
        text = text[:MAX_TRANSCRIPT_CHARS]
    return text


# ---------------------------------------------------------------------------
# Public contract
# ---------------------------------------------------------------------------


def analyze(
    parent: dict[str, Any],
    date: str,
    transcript: str,
    history: list[dict[str, Any]] | None = None,
    offline: bool | None = None,
) -> Extraction:
    """Turn one transcript into a validated Extraction.

    ``history`` is the last seven days of *extractions only* — never raw
    transcripts — as stored in DynamoDB.
    """
    text = _clean_transcript(transcript)
    if not text:
        return Extraction.empty("unclear")

    use_offline = _offline_default() if offline is None else offline
    if not use_offline:
        model_id = _model_id()
        if model_id:
            try:
                prompt = build_user_prompt(parent, date, text, history or [])
                return _normalise(_structured(prompt, model_id))
            except Exception:
                # Never log the transcript; ids and rule names only.
                logger.exception("bedrock extraction failed; using keyword fallback")
        else:
            logger.info("no model id configured; using offline extractor")

    return heuristic_extract(text)


def _normalise(extraction: Extraction) -> Extraction:
    # A model that says the audio is unclear must not also invent symptoms.
    if extraction.transcript_quality == "unclear":
        extraction.symptoms = []
        extraction.activity_changes = []
        extraction.missed_med_names = []
        extraction.downplaying = False
        extraction.mood = "not_clear"
    return extraction


def write_summary(
    parent: dict[str, Any],
    date: str,
    level: str,
    flags: list[str],
    days: list[dict[str, Any]],
    fallback: str,
    offline: bool | None = None,
) -> str:
    """Evening summary from structured input only, then safety.py."""
    from src.common.safety import sanitize

    use_offline = _offline_default() if offline is None else offline
    model_id = None if use_offline else _model_id()
    if not model_id:
        return sanitize(fallback, fallback)

    try:
        from strands import Agent
        from strands.models import BedrockModel

        model = BedrockModel(
            model_id=model_id,
            region_name=os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION"),
            temperature=0.2,
        )
        agent = Agent(model=model, system_prompt="You write short, safe family updates.")
        prompt = build_summary_prompt(parent, date, level, flags, days)
        result = agent(prompt)
        text = str(result).strip()
        return sanitize(text, fallback) if text else fallback
    except Exception:
        logger.exception("summary generation failed; using fallback text")
        return sanitize(fallback, fallback)


# ---------------------------------------------------------------------------
# Offline heuristic extractor
# ---------------------------------------------------------------------------

_HINTS = (
    "thoda sa",
    "thoda",
    "kuch nahi",
    "koi baat nahi",
    "chalta hai",
    "bas aise hi",
    "chhota sa",
    "ab theek hai",
)

_NEGATIONS = re.compile(r"\b(?:nahi|nahin|nah|no|not)\b", re.I)

# (kind, pattern, neutral label used in evidence/summary)
_SYMPTOMS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "dizziness",
        re.compile(r"\bchakkar\b|\bchakka\b|\bdizzy\b|\bdizziness\b|\bsar\s+ghoom", re.I),
        "dizziness",
    ),
    (
        "chest_pain",
        re.compile(
            r"\bse{1,2}ne\s+me(?:in)?\s+dard\b|\bchhati\s+me(?:in)?\s+dard\b|"
            r"\bchest\s+pain\b",
            re.I,
        ),
        "chest pain",
    ),
    (
        "breathless",
        re.compile(
            r"\bsaans\s+(?:nahi|nahin)\b|\bsaans\s+(?:phool|fool)\b|"
            r"\bsaans\s+lene\s+mein\s+(?:dikkat|takleef)\b|"
            r"\bbreathless\b|\bshort(?:ness)?\s+of\s+breath\b|\bdam\s+ghut",
            re.I,
        ),
        "breathlessness",
    ),
    (
        "fall",
        re.compile(r"\bgir\s+gay[aei]\b|\bgir\s+pad[aei]\b|\bfell\b", re.I),
        "a fall",
    ),
    ("slip", re.compile(r"\bfisal\b|\bslip(?:ped)?\b", re.I), "a slip"),
    (
        "headache",
        re.compile(r"\bsar\s+dard\b|\bsir\s+dard\b|\bheadache\b", re.I),
        "headache",
    ),
    (
        "joint_pain",
        re.compile(
            r"\bjod(?:on)?\s+(?:mein\s+)?dard\b|\bjoint\s+pain\b|"
            r"\bkamar\s+dard\b|\bghutn[ae]\b",
            re.I,
        ),
        "joint pain",
    ),
    (
        "weakness",
        re.compile(r"\bkamzori\b|\bweak(?:ness)?\b|\bthakaan\b", re.I),
        "weakness",
    ),
    (
        "cough_cold",
        re.compile(r"\bkhansi\b|\bcough\b|\bsardi\b|\bcold\b", re.I),
        "cough or cold",
    ),
    (
        "poor_sleep",
        re.compile(r"\bneend\s+nahi\b|\bso\s+nahi\b|\bpoor\s+sleep\b", re.I),
        "poor sleep",
    ),
    (
        "poor_appetite",
        re.compile(r"\bbhookh\s+nahi\b|\bkhana\s+nahi\b|\bpoor\s+appetite\b", re.I),
        "poor appetite",
    ),
    (
        "confusion",
        re.compile(r"\bconfus(?:ed|ion)\b|\bbahan[ae]\b", re.I),
        "confusion",
    ),
    (
        "speech_or_face",
        re.compile(
            r"\bbolne\s+mein\b|\bbaat\s+karne\s+mein\b|\bzubaan\s+bhari\b|"
            r"\bbatchit\b|\bface\s+(?:tedha|sunk|droop)\b",
            re.I,
        ),
        "a speech or face change",
    ),
]

_SEVERITY = [
    (re.compile(r"\bbahut\b|\btez\b|\bsevere\b|\bzyada\b", re.I), "severe"),
    (re.compile(r"\bthoda\b|\bmild\b|\bhalka\b", re.I), "mild"),
]

_RED_WORDS = (
    "seene mein dard",
    "seene me dard",
    "chest",
    "saans",
    "behosh",
    "gir gaye",
    "gir gaya",
    "ghabrahat",
)


def _negated(text: str, end: int) -> bool:
    # Only look inside the same clause: "chakkar tha, kuch nahi" is not a denial,
    # "chakkar nahi aaya" is. Punctuation ends the window.
    window = text[end : end + 18]
    for index, character in enumerate(window):
        if character in ".,;!?":
            window = window[:index]
            break
    return bool(_NEGATIONS.search(window))


def _severity(text: str) -> str:
    for pattern, label in _SEVERITY:
        if pattern.search(text):
            return label
    return "none_stated"


def heuristic_extract(transcript: str) -> Extraction:
    """Deterministic schema fill used when Bedrock is unavailable."""
    text = " ".join((transcript or "").split())
    lower = text.lower()
    if not text:
        return Extraction.empty("unclear")

    noisy = any(marker in lower for marker in ("[inaudible]", "inaudible", "unclear", "noise"))
    words = text.split()
    quality = "unclear" if noisy and len(words) < 8 else ("partial" if len(words) < 3 else "clear")
    if quality == "unclear":
        # build plan section 9: "Do not guess." Nothing else is filled.
        return Extraction.empty("unclear")

    hinted = any(hint in lower for hint in _HINTS)
    symptoms: list[Symptom] = []
    labels: list[str] = []

    for kind, pattern, label in _SYMPTOMS:
        match = pattern.search(text)
        if not match:
            continue
        if _negated(text, match.end()):
            continue
        symptoms.append(
            Symptom(
                kind=kind,  # type: ignore[arg-type]
                severity_hint=_severity(lower),  # type: ignore[arg-type]
                stated_directly=not hinted,
                evidence=f"Mentioned {label} in a short voice note.",
            )
        )
        labels.append(label)

    meds_taken = _meds_status(lower)
    missed_names = _missed_med_names(text)
    mood = _mood(lower, bool(symptoms), hinted)
    activity = _activity(lower)
    risks = _risks(lower)
    followup = _followup(symptoms, meds_taken, missed_names)
    red_words = [word for word in _RED_WORDS if word in lower]

    followup_question = followup.get("question", "") if isinstance(followup, dict) else followup

    return Extraction(
        transcript_quality=quality,  # type: ignore[arg-type]
        symptoms=symptoms,
        meds_taken=meds_taken,  # type: ignore[arg-type]
        missed_med_names=missed_names,
        mood=mood,  # type: ignore[arg-type]
        activity_changes=activity,
        environment_risks=risks,  # type: ignore[arg-type]
        downplaying=bool(symptoms) and hinted,
        red_flag_words=red_words,
        needs_followup_question=followup_question,  # type: ignore[arg-type]
        one_line_summary=_summary_line(labels, meds_taken, mood, hinted),
    )


def _meds_status(lower: str) -> str:
    medicine = r"(?:dawai|dawa|medicine|tablet|goli)"
    if re.search(r"\baadhi\b|\baadha\b|\bhalf\s+tablet\b|\bek\s+li\b", lower):
        return "partial"
    if re.search(
        medicine + r"\s+(?:nahi|nahin)\s+(?:li|liya|khaya)|"
        + medicine + r"\s+(?:khatam|over|finish)|"
        r"\bbhool\s+gay|\bmissed\b",
        lower,
    ) or (
        re.search(medicine, lower)
        and re.search(r"\b(?:nahi|nahin)\s+(?:li|liya|khaya)\b", lower)
    ):
        return "no"
    if re.search(
        medicine + r"\s+(?:le\s+li|li|liya)|\ble\s+li\b",
        lower,
    ):
        return "yes"
    return "not_mentioned"


def _missed_med_names(text: str) -> list[str]:
    names: list[str] = []
    for match in re.finditer(
        r"\b(BP|blood pressure|sugar|thyroid)\b[^.,]{0,15}?(tablet|dawai|medicine|goli)",
        text,
        re.I,
    ):
        prefix = match.group(1)
        prefix = "BP" if prefix.lower() in ("bp", "blood pressure") else prefix.title()
        name = f"{prefix} tablet"
        if name not in names:
            names.append(name)
    return names


def _mood(lower: str, has_symptoms: bool, hinted: bool) -> str:
    if re.search(r"\budaas|\bdukhi|\bmann\s+nahi|\bdepress|\blow\b|\bakela", lower):
        return "low"
    if re.search(r"\bghabra|\bpareshan|\btension\b|\banxious|\bdar\s+lag", lower):
        return "anxious"
    if re.search(r"\bchid|\bgussa|\birritat", lower):
        return "irritable"
    if re.search(r"\bkhush|\bcheerful|\bsab\s+theek|\btheek\s+hoon|\baccha\b", lower):
        # "theek hoon" next to a symptom is a hint, not a good mood
        return "neutral" if has_symptoms else "good"
    return "neutral" if has_symptoms else "not_clear"


def _activity(lower: str) -> list[str]:
    changes: list[str] = []
    if re.search(r"\bwalk\s+(?:pe\s+)?nahi|\bwalk\s+nahi|\btehalne\s+nahi", lower):
        changes.append("skipped morning walk")
    if re.search(r"\bbed\s+par\b|\bleta\s+raha|\bghar\s+mein\s+hi|\bkamre\s+mein\s+hi", lower):
        changes.append("stayed in bed")
    return changes


def _risks(lower: str) -> list[str]:
    risks: list[str] = []
    if re.search(r"\bangithi|\bcoal\b|\blakdi\b|\bwood\s+stove|\balav\b", lower):
        risks.append("closed_room_heating")
    if re.search(r"\bkohra|\bkohre|\bfog\b|\bdhund\b", lower):
        risks.append("fog_outdoors")
    if re.search(r"\bfisal|\bslip", lower):
        risks.append("slippery_floor")
    return risks


def _followup(symptoms: list[Symptom], meds: str, missed: list[str]) -> dict:
    kinds = {symptom.kind for symptom in symptoms}
    if kinds & {"fall", "slip"}:
        return {
            "action": "fall_hurt",
            "question": "Koi chot to nahi lagi? Kaisa feel ho raha hai?",
            "reason": "fall or slip detected - need to assess injury",
            "merge_into": "fall",
        }
    if "dizziness" in kinds:
        return {
            "action": "ask_followup",
            "question": "Chakkar subah tha ya shaam ko? Girne jaisa laga?",
            "reason": "dizziness timing and fall risk unclear",
            "merge_into": "dizziness",
        }
    if meds == "no" and not missed:
        return {
            "action": "meds_why",
            "question": "Dawai kyun nahi li? Koi side effect to nahi?",
            "reason": "medication not taken - need to understand why",
            "merge_into": "meds",
        }
    return {"action": "none", "question": "", "reason": "", "merge_into": ""}


def _summary_line(labels: list[str], meds: str, mood: str, hinted: bool) -> str:
    parts: list[str] = []
    if meds == "yes":
        parts.append("took medicine")
    elif meds == "partial":
        parts.append("took medicine partly")
    elif meds == "no":
        parts.append("did not take medicine")
    if mood == "low":
        parts.append("mood low")
    elif mood == "anxious":
        parts.append("mood anxious")
    elif mood == "irritable":
        parts.append("mood irritable")
    if labels:
        parts.append("mentioned " + ", ".join(labels))
    if hinted:
        parts.append("said it was nothing")
    if not parts:
        return "Said they are fine."
    text = ", ".join(parts) + "."
    return (text[0].upper() + text[1:])[:120]


# ---------------------------------------------------------------------------
# CLI: python -m agent.agent "thoda chakkar tha, kuch nahi"
# ---------------------------------------------------------------------------

if __name__ == "__main__":  # pragma: no cover
    import sys

    raw = " ".join(sys.argv[1:]) or "sab theek hai, dawai le li"
    result = analyze({"display_name": "Papa", "language": "hi-IN"}, "2026-12-19", raw, [], offline=True)
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
