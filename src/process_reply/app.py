"""process_reply: from a transcript on.

Person A's webhook downloads the voice note, runs Transcribe and drops the
transcript on SQS. This module owns everything after that:

    transcript -> analyze() -> rules.evaluate() -> checkins row -> red alert

The red alert is sent before anything slow, because that is the 60-second shot
in the video. Raw transcripts are never stored and never logged.

The handler accepts two shapes so it is easy to test locally:

    {"parent_id": "papa", "date": "2026-12-19", "transcript": "..."}
    SQS event with the same JSON in each record body
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone

from agent.agent import analyze
from src.common import db, i18n, notify, rules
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
    # The demo parent lives in Asia/Kolkata; keep the date boundary explicit.
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")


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
) -> dict:
    """Full post-transcript path. Returns a small dict for logs and tests."""
    parent = db.get_parent(parent_id) or {
        "parent_id": parent_id,
        "family_id": "fam1",
        "display_name": parent_id.title(),
        "language": "hi-IN",
    }

    existing = db.get_checkin(parent_id, date) or {}
    previous = db.recent_checkins(parent_id, 8)
    history = [
        row["extraction"]
        for row in previous
        if row.get("extraction") and row.get("date") != date
    ][:7]

    extraction = analyze(parent, date, transcript, history)
    evaluation = rules.evaluate(
        extraction,
        history,
        transcript=transcript,
        weather=existing.get("weather"),
    )

    checkin = CheckIn(
        parent_id=parent_id,
        date=date,
        status="replied",
        sent_at=existing.get("sent_at"),
        replied_at=_now(),
        weather=existing.get("weather") or {},
        extraction=extraction,
        evidence=rules.evidence_lines(extraction),
        level=evaluation.level,
        flags=evaluation.flag_ids(),
        nudges_sent=existing.get("nudges_sent") or [],
    )
    db.put_checkin(checkin.to_dict())

    if evaluation.level == "red":
        # Before anything slow: the family hears about red first.
        text = build_alert_text(parent, extraction, evaluation)
        notify.notify(
            parent.get("family_id", "fam1"),
            "red",
            text,
            parent=parent,
            buttons=True,
        )
        # The parent gets the fixed red text, never model output.
        parent_chat = parent.get("tg_chat_id")
        if parent_chat:
            try:
                from src.common import telegram

                telegram.send_message(
                    parent_chat, i18n.render_red_parent(parent)
                )
            except Exception:
                logger.exception("could not send red text to parent")

    if extraction.needs_followup_question != "none" and not existing.get(
        "followup_asked"
    ):
        question = i18n.render_followup(extraction.needs_followup_question)
        if question:
            db.update_checkin(parent_id, date, {"followup_asked": True})
            parent_chat = parent.get("tg_chat_id")
            if parent_chat:
                try:
                    from src.common import telegram

                    telegram.send_message(parent_chat, question)
                except Exception:
                    logger.exception("could not send follow-up question")

    logger.info(
        "processed parent=%s date=%s level=%s flags=%s",
        parent_id,
        date,
        evaluation.level,
        ",".join(evaluation.flag_ids()),
    )
    return {
        "parent_id": parent_id,
        "date": date,
        "level": evaluation.level,
        "flags": evaluation.flag_ids(),
        "message_id": message_id,
    }


def lambda_handler(event, context):  # pragma: no cover - AWS entry point
    results = []
    records = event.get("Records") if isinstance(event, dict) else None
    payloads = records or [{"body": json.dumps(event)}]

    for record in payloads:
        body = record.get("body", "{}")
        payload = json.loads(body) if isinstance(body, str) else body
        results.append(
            handle_transcript(
                payload["parent_id"],
                payload.get("date") or today_ist(),
                payload.get("transcript", ""),
                payload.get("message_id"),
            )
        )
    return {"processed": results}
