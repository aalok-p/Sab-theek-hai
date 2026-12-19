"""send_checkin Lambda — Person A (parent-voice loop).

EventBridge Scheduler invokes it with ``{"parent_id": "papa"}`` (or a manual
``/checkin`` from the webhook). Order:

    load parent -> skip if paused / no consent -> weather -> i18n template
    -> Sarvam Hindi voice (OGG/Opus via ffmpeg) -> Telegram sendVoice
    -> checkins row with status "sent"
"""

from __future__ import annotations

import logging

from src.common import db, i18n, timeutil, voice, weather as weather_mod
from src.common.models import CheckIn, Weather

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _skip(parent_id: str, reason: str, **extra) -> dict:
    logger.info("check-in skipped parent=%s reason=%s", parent_id, reason)
    return {"parent_id": parent_id, "sent": False, "reason": reason, **extra}


def send_checkin_for_parent(
    parent: dict, date: str | None = None, dry_run: bool = False
) -> dict:
    parent_id = parent["parent_id"]
    if parent.get("paused"):
        return _skip(parent_id, "paused")
    if not parent.get("consent_at"):
        return _skip(parent_id, "no_consent")

    chat_id = parent.get("tg_chat_id")
    date = date or timeutil.today_ist()

    weather: dict = {}
    if parent.get("lat") is not None and parent.get("lon") is not None:
        try:
            weather = weather_mod.get_weather(float(parent["lat"]), float(parent["lon"]))
        except Exception:
            logger.exception("weather failed for %s; continuing without it", parent_id)
            weather = {}

    language = parent.get("language") or "hi-IN"
    text = i18n.render_checkin(parent, weather, date, language=language)

    if dry_run:
        return {
            "parent_id": parent_id,
            "date": date,
            "sent": False,
            "dry_run": True,
            "text": text,
            "weather": weather,
        }

    if chat_id is None or chat_id == "":
        return _skip(parent_id, "no_chat")

    # TTS / voice bubble. On a total voice failure the same script goes as text.
    try:
        channel = voice.send_spoken(
            chat_id, text, language_code=language, fallback_text=text
        )
    except Exception:
        logger.exception("could not send check-in voice to %s", parent_id)
        return _skip(parent_id, "send_failed", date=date)

    existing = db.get_checkin(parent_id, date) or {}
    wrote_row = False
    if existing.get("status") not in ("replied", "replied_unclear"):
        row = CheckIn(
            parent_id=parent_id,
            date=date,
            status="sent",
            sent_at=timeutil.iso_utc(),
            weather=Weather(**weather) if weather else Weather(),
            level="green",
            flags=[],
            nudges_sent=[],
        ).to_dict()
        db.put_checkin(row)
        wrote_row = True

    logger.info(
        "check-in sent parent=%s date=%s channel=%s wrote_row=%s",
        parent_id,
        date,
        channel,
        wrote_row,
    )
    return {
        "parent_id": parent_id,
        "date": date,
        "sent": True,
        "wrote_row": wrote_row,
        "channel": channel,
        "weather": weather,
    }


def lambda_handler(event, context):  # pragma: no cover - AWS entry point
    event = event if isinstance(event, dict) else {}
    parent_id = event.get("parent_id")
    date = event.get("date")

    if parent_id:
        parent = db.get_parent(parent_id)
        if not parent:
            return {"results": [_skip(parent_id, "parent_not_found")]}
        parents = [parent]
    else:
        parents = db.all_parents()

    results = []
    for parent in parents:
        try:
            results.append(send_checkin_for_parent(parent, date=date))
        except Exception:
            logger.exception("check-in failed for %s", parent.get("parent_id"))
            results.append(
                {"parent_id": parent.get("parent_id"), "sent": False, "reason": "error"}
            )
    return {"results": results}
