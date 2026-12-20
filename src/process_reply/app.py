"""process_reply: Person A's orchestration around Person B's modules.

SQS payloads come in two shapes:

    {"parent_id": "papa", "date": "2026-12-19", "transcript": "..."}   # text
    {"parent_id": "papa", "date": "2026-12-19", "file_id": "..."}       # voice

For a voice payload Person A downloads the OGG from Telegram, sends it to
Sarvam speech-to-text (in memory, no S3, no audio retention) before calling
Person B's analyze/evaluate/notify.

Order after a transcript:
    analyze() -> evaluate() -> if red: notify() FIRST -> write checkins row
    -> parent's fixed red text -> follow-up question.

Raw transcripts are never stored and never logged.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from agent.agent import analyze
from src.common import (
    db,
    i18n,
    notify,
    onboarding,
    rules,
    telegram,
    timeutil,
    transcribe,
    weather,
)
from src.common.models import CheckIn, Evaluation, Extraction

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Neutral labels only. safety.py blocks condition names, so this map is the
# only vocabulary an alert can use.
_SYMPTOM_PHRASES = {
    "chest_pain": "chest pain",
    "breathless": "breathlessness",
    "fall": "a fall",
    "slip": "a slip",
    "dizziness": "dizziness",
    "headache": "a headache",
    "weakness": "weakness",
    "confusion": "confusion",
    "speech_or_face": "a change in speech or face",
    "joint_pain": "joint pain",
    "cough_cold": "a cough or cold",
    "poor_sleep": "poor sleep",
    "poor_appetite": "poor appetite",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today_ist() -> str:
    return timeutil.today_ist()


def _send_text(chat_id, text: str) -> bool:
    if chat_id is None or chat_id == "":
        return False
    try:
        telegram.send_message(chat_id, text)
        return True
    except Exception:
        logger.exception("could not send Telegram message")
        return False


def build_alert_text(
    parent: dict, extraction: Extraction, evaluation: Evaluation
) -> str:
    """Name the parent, one thing said, one action. Never a diagnosis."""
    name = parent.get("display_name") or parent.get("name") or "Papa"
    heard = [
        _SYMPTOM_PHRASES.get(symptom.kind)
        for symptom in extraction.symptoms
        if symptom.kind in _SYMPTOM_PHRASES
    ]
    heard = [phrase for phrase in heard if phrase]
    if heard:
        what = " and ".join(dict.fromkeys(heard[:2]))
    elif evaluation.backstop_hits:
        what = "something serious"
    else:
        what = "something that needs attention"

    return (
        f"Alert: {name} mentioned {what} today. Please call now. "
        "If you cannot reach him, call 112 or 108."
    )


def handle_transcript(
    parent_id: str,
    date: str,
    transcript: str,
    message_id: str | None = None,
    chat_id: str | int | None = None,
) -> dict:
    """Full post-transcript path. Returns a small dict for logs and tests."""
    stored_parent = db.get_parent(parent_id)
    if stored_parent is None:
        logger.warning("unknown parent=%s date=%s message_id=%s", parent_id, date, message_id)
        return {
            "parent_id": parent_id,
            "date": date,
            "status": "unknown_parent",
            "level": "green",
            "flags": [],
            "message_id": message_id,
        }
    parent = stored_parent
    target_chat = chat_id if chat_id not in (None, "") else parent.get("tg_chat_id")
    text = (transcript or "").strip()

    # No consent, no check-ins. A "haan" (typed or spoken) is the consent.
    if not stored_parent.get("consent_at"):
        if onboarding.is_affirmative(text):
            onboarding.mark_consent(stored_parent)
            _send_text(target_chat, i18n.render_consent_ack(stored_parent, stored_parent.get("language")))
            return {
                "parent_id": parent_id,
                "date": date,
                "status": "consent",
                "level": "green",
                "flags": [],
                "message_id": message_id,
            }
        _send_text(target_chat, i18n.render_consent_question(stored_parent, stored_parent.get("language")))
        return {
            "parent_id": parent_id,
            "date": date,
            "status": "no_consent",
            "level": "green",
            "flags": [],
            "message_id": message_id,
        }

    # Unclear / empty audio: ask once for a clearer note and write nothing.
    if not text:
        sent = _send_text(target_chat, i18n.render_unclear(stored_parent.get("language")))
        logger.info(
            "unclear reply parent=%s date=%s message_id=%s asked_again=%s",
            parent_id,
            date,
            message_id,
            sent,
        )
        return {
            "parent_id": parent_id,
            "date": date,
            "status": "unclear",
            "unclear_sent": sent,
            "level": "green",
            "flags": [],
            "message_id": message_id,
        }

    existing = db.get_checkin(parent_id, date) or {}
    weather_data = existing.get("weather") or {}
    if not weather_data and parent.get("lat") is not None and parent.get("lon") is not None:
        try:
            weather_data = weather.get_weather(float(parent["lat"]), float(parent["lon"]))
        except Exception:
            logger.exception("weather failed for %s; continuing without it", parent_id)
            weather_data = {}
    previous = db.recent_checkins(parent_id, 8)
    history = [
        row["extraction"]
        for row in previous
        if row.get("extraction") and row.get("date") != date
    ][:7]

    # A model failure must not silence the keyword backstop in evaluate().
    try:
        extraction = analyze(parent, date, text, history)
    except Exception:
        logger.exception(
            "analyze failed for parent=%s date=%s; continuing with empty extraction",
            parent_id,
            date,
        )
        extraction = Extraction.empty()

    evaluation = rules.evaluate(
        extraction,
        history,
        transcript=text,
        weather=weather_data,
    )

    extraction.one_line_summary = weather.summary_with_weather(
        extraction.one_line_summary,
        weather_data,
    )

    # Red goes out before anything slow (including the DB write).
    if evaluation.level == "red":
        alert_text = build_alert_text(parent, extraction, evaluation)
        notify.notify(
            parent.get("family_id", "fam1"),
            "red",
            alert_text,
            parent=parent,
            buttons=True,
        )
        # The parent gets the fixed red text, never model output.
        _send_text(target_chat, i18n.render_red_parent(parent, language=parent.get("language")))

    checkin = CheckIn(
        parent_id=parent_id,
        date=date,
        status="replied",
        sent_at=existing.get("sent_at"),
        replied_at=_now(),
        weather=weather_data or {},
        extraction=extraction,
        evidence=rules.evidence_lines(extraction),
        level=evaluation.level,
        flags=evaluation.flag_ids(),
        nudges_sent=existing.get("nudges_sent") or [],
    )
    db.put_checkin(checkin.to_dict())

    if extraction.needs_followup_question and extraction.needs_followup_question != "none" and not existing.get(
        "followup_asked"
    ):
        question = extraction.needs_followup_question
        if question:
            db.update_checkin(parent_id, date, {"followup_asked": True, "open_followup": question})
            _send_text(target_chat, question)

    logger.info(
        "processed parent=%s date=%s level=%s flags=%s message_id=%s",
        parent_id,
        date,
        evaluation.level,
        ",".join(evaluation.flag_ids()),
        message_id,
    )
    return {
        "parent_id": parent_id,
        "date": date,
        "status": "replied",
        "level": evaluation.level,
        "flags": evaluation.flag_ids(),
        "message_id": message_id,
    }


def transcribe_voice_payload(payload: dict) -> str:
    file_id = payload.get("file_id") or payload.get("voice_file_id")
    if not file_id:
        return ""
    audio = telegram.download_file(telegram.get_file(file_id))
    return transcribe.transcribe_and_cleanup(
        audio,
        payload["parent_id"],
        payload.get("date") or today_ist(),
        payload.get("message_id") or "voice",
    )


def process_payload(payload: dict) -> dict:
    parent_id = payload["parent_id"]
    date = payload.get("date") or today_ist()
    message_id = payload.get("message_id")
    chat_id = payload.get("chat_id")

    if db.get_parent(parent_id) is None:
        logger.warning("unknown parent=%s date=%s message_id=%s", parent_id, date, message_id)
        return {
            "parent_id": parent_id,
            "date": date,
            "status": "unknown_parent",
            "level": "green",
            "flags": [],
            "message_id": message_id,
        }

    transcript = payload.get("transcript")
    if transcript is None and (payload.get("file_id") or payload.get("voice_file_id")):
        transcript = transcribe_voice_payload(payload)

    return handle_transcript(
        parent_id,
        date,
        transcript or "",
        message_id,
        chat_id=chat_id,
    )


def lambda_handler(event, context):  # pragma: no cover - AWS entry point
    records = event.get("Records") if isinstance(event, dict) else None
    if not records:
        payload = event if isinstance(event, dict) else json.loads(event)
        return {"processed": [process_payload(payload)]}

    processed = []
    failures = []
    for record in records:
        try:
            body = record.get("body", "{}")
            payload = json.loads(body) if isinstance(body, str) else body
            processed.append(process_payload(payload))
        except Exception:
            logger.exception(
                "process_reply failed for record %s", record.get("messageId")
            )
            failures.append({"itemIdentifier": record.get("messageId")})
    return {"processed": processed, "batchItemFailures": failures}
