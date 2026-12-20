from __future__ import annotations

import json
import logging
import os
import re

from src.common import db, weather

logger = logging.getLogger(__name__)

TIME_RE = re.compile(
    r"(?:at|@|se|time)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje)?|\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje)?\b",
    re.I,
)

SYMPTOM_LABELS = {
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
    "other": "something else",
}


def _model_id() -> str | None:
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
    except Exception:
        return None


def parse_time(text: str) -> str | None:
    match = TIME_RE.search(text or "")
    if not match:
        return None
    groups = match.groups()
    hour = groups[0] if groups[0] is not None else groups[3]
    minute = groups[1] if groups[1] is not None else groups[4]
    suffix = (groups[2] if groups[2] is not None else groups[5]) or ""
    try:
        hour_value = int(hour)
        minute_value = int(minute or 0)
    except (TypeError, ValueError):
        return None
    if not (0 <= hour_value <= 23 and 0 <= minute_value <= 59):
        return None
    suffix = suffix.lower()
    if suffix == "pm" and hour_value < 12:
        hour_value += 12
    if suffix == "am" and hour_value == 12:
        hour_value = 0
    return f"{hour_value:02d}:{minute_value:02d}"


def clean_reminder_label(text: str, parent: dict) -> str:
    label = " ".join((text or "").split())
    call = parent.get("display_name") or parent.get("name") or ""
    name = parent.get("name") or ""
    patterns = [
        r"^\s*(please\s+)?remind\s+(me\s+)?(to\s+)?",
        r"^\s*(please\s+)?set\s+(a\s+)?reminder\s+(for\s+)?",
        r"^\s*yaad\s+dilana\s+(ki\s+)?",
    ]
    for pattern in patterns:
        label = re.sub(pattern, "", label, flags=re.I)
    for word in (call, name):
        if word:
            label = re.sub(rf"^\s*{re.escape(word)}\s+(ko\s+|se\s+|to\s+|,)?", "", label, flags=re.I)
    label = re.sub(r"^\s*to\s+", "", label, flags=re.I)
    label = TIME_RE.sub("", label)
    label = re.sub(r"\b(at|par|baje|time|pe)\b", " ", label, flags=re.I)
    label = re.sub(r"\s+", " ", label).strip(" .,-:;")
    return label[:120]


def status_reply(parent: dict, rows: list[dict]) -> str:
    call = parent.get("display_name") or parent.get("name") or "Parent"
    if not rows:
        return f"No update from {call} yet. Ask them to send a voice note on their dashboard."
    today = rows[0]
    extraction = today.get("extraction") or {}
    level = today.get("level", "green")
    summary = extraction.get("one_line_summary") or ""
    weather_note = weather.weather_phrase(today.get("weather"))
    if level == "red":
        symptoms = [
            SYMPTOM_LABELS.get(item.get("kind"), str(item.get("kind") or "").replace("_", " "))
            for item in extraction.get("symptoms", [])
            if item.get("kind")
        ]
        what = " and ".join(dict.fromkeys(symptoms[:2])) or "something serious"
        return f"{call} mentioned {what} in the last update. Please call now."
    parts = []
    if summary:
        parts.append(summary.rstrip("."))
    else:
        meds = extraction.get("meds_taken", "not_mentioned")
        if meds == "yes":
            parts.append("medicine taken")
        elif meds == "no":
            parts.append("medicine not taken")
        symptoms = [
            SYMPTOM_LABELS.get(item.get("kind"), str(item.get("kind") or "").replace("_", " "))
            for item in extraction.get("symptoms", [])
            if item.get("kind")
        ]
        if symptoms:
            parts.append("mentioned " + ", ".join(dict.fromkeys(symptoms)))
        if not parts:
            parts.append("no health issues mentioned")
    if weather_note:
        parts.append(f"weather was {weather_note}")
    return f"{call}: " + "; ".join(parts) + "."


def parse_offline(parent: dict, text: str, rows: list[dict]) -> dict:
    lower = (text or "").lower()
    call = parent.get("display_name") or parent.get("name") or "Parent"
    wants_reminder = bool(re.search(r"\b(remind|reminder|yaad\s+dilana|yaad\s+dila)\b", lower))
    asks_status = bool(
        re.search(
            r"\b(how\s+is|how's|how\s+are|what\s+did|last\s+message|last\s+update|doing|kaisa|kaisi|haal|status)\b",
            lower,
        )
    )
    if wants_reminder:
        time = parse_time(text)
        label = clean_reminder_label(text, parent)
        if time and label:
            days = "Once" if re.search(r"\b(once|today|aaj)\b", lower) else "Every day"
            return {
                "intent": "add_reminder",
                "reply": f"Done. I added a reminder for {call} at {time}: {label}.",
                "reminder": {"label": label, "time": time, "days": days},
            }
        return {
            "intent": "other",
            "reply": f"What should I remind {call} about, and at what time?",
            "reminder": None,
        }
    if asks_status:
        return {"intent": "status", "reply": status_reply(parent, rows), "reminder": None}
    return {
        "intent": "other",
        "reply": f"I can add a reminder for {call} or tell you how {call} is doing. What would you like?",
        "reminder": None,
    }


def _extract_json(text: str) -> dict | None:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S)
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(raw[start : end + 1])
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def model_reply(parent: dict, text: str, rows: list[dict]) -> dict | None:
    model_id = _model_id()
    if not model_id:
        return None
    try:
        from strands import Agent
        from strands.models import BedrockModel

        call = parent.get("display_name") or parent.get("name") or "Parent"
        summaries = [
            {
                "date": row.get("date"),
                "level": row.get("level"),
                "summary": (row.get("extraction") or {}).get("one_line_summary")
                or (row.get("extraction") or {}).get("mood")
                or "",
                "meds_taken": (row.get("extraction") or {}).get("meds_taken"),
            }
            for row in rows[:7]
        ]
        prompt = (
            f"You are the family assistant for {call}. Only use data about {call}.\n"
            f"Parent profile: {json.dumps({'call': call, 'city': parent.get('city'), 'conditions': parent.get('conditions') or []}, ensure_ascii=False)}\n"
            f"Recent updates (newest first): {json.dumps(summaries, ensure_ascii=False)}\n"
            f"Child message: {text}\n"
            "Return strict JSON only with keys intent, reply, reminder. "
            "intent is add_reminder, status, or other. "
            "reminder is null or {label, time in HH:MM 24 hour, days}. "
            "Never give medical advice or mention any other family member. "
            "Reply briefly in English."
        )
        model = BedrockModel(
            model_id=model_id,
            region_name=os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION"),
            temperature=0.1,
        )
        agent = Agent(
            model=model,
            system_prompt="You are a careful family care assistant. Output JSON only.",
        )
        data = _extract_json(str(agent(prompt)))
        if not data:
            return None
        reminder = data.get("reminder")
        if isinstance(reminder, dict):
            label = " ".join(str(reminder.get("label") or "").split())[:120]
            time = parse_time(str(reminder.get("time") or ""))
            days = " ".join(str(reminder.get("days") or "Every day").split())[:40]
            reminder = {"label": label, "time": time, "days": days} if label and time else None
        else:
            reminder = None
        intent = data.get("intent") if data.get("intent") in ("add_reminder", "status", "other") else "other"
        if intent == "add_reminder" and not reminder:
            intent = "other"
        reply = " ".join(str(data.get("reply") or "").split())[:300]
        if not reply:
            return None
        return {"intent": intent, "reply": reply, "reminder": reminder}
    except Exception:
        logger.exception("child chat model failed; using offline replies")
        return None


def child_chat(parent: dict, text: str) -> dict:
    rows = db.recent_checkins(parent["parent_id"], 7)
    result = model_reply(parent, text, rows)
    if not result:
        result = parse_offline(parent, text, rows)
    if result.get("intent") == "add_reminder" and result.get("reminder"):
        reminder = result["reminder"]
        reminder["id"] = f"rem_{os.urandom(3).hex()}"
        reminders = list(parent.get("reminders") or [])
        reminders.append(reminder)
        db.update_parent(
            parent["parent_id"],
            {
                "reminders": reminders,
                "checkin_time": reminders[0].get("time") or parent.get("checkin_time") or "07:30",
                "schedule_days": reminders[0].get("days") or parent.get("schedule_days") or "Every day",
            },
        )
        result["reminders"] = reminders
    else:
        result["reminders"] = list(parent.get("reminders") or [])
    return result
