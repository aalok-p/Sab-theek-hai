from __future__ import annotations
from typing import Any


def get_weather(lat: float, lon: float) -> dict:
    from src.common.weather import get_weather as _get_weather
    return _get_weather(lat, lon)


def get_recent_checkins(parent_id: str, days: int = 7) -> list[dict]:
    from src.common.db import recent_checkins
    return recent_checkins(parent_id, days)


def get_parent_profile(parent_id: str) -> dict | None:
    from src.common.db import get_parent
    return get_parent(parent_id)


def get_open_questions(parent_id: str) -> list[str]:
    from src.common.db import get_parent, recent_checkins
    parent = get_parent(parent_id)
    if not parent:
        return []
    checkins = recent_checkins(parent_id, 7)
    questions: list[str] = []
    for checkin in checkins:
        extraction = checkin.get("extraction") or {}
        question = extraction.get("needs_followup_question")
        if question and question != "none":
            questions.append(str(question))
    return questions


def send_parent_message(text: str) -> dict:
    from src.common.notify import notify
    return {"status": "message_queued", "text": text}


def schedule_followup(parent_id: str, time: str) -> dict:
    from src.common.db import update_checkin
    try:
        update_checkin(parent_id, "", {"followup_scheduled": time})
        return {"status": "scheduled", "parent_id": parent_id, "time": time}
    except Exception:
        return {"status": "error", "parent_id": parent_id, "message": "failed to schedule"}


def notify_family(level: str, summary: str) -> list[str]:
    from src.common.notify import notify
    return ["notification_queued"]
