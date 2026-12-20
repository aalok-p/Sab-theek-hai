from __future__ import annotations

import uuid

from src.app_api.chat import append_message, message_view, transcribe_upload
from src.app_api.common import json_response, require_parent
from src.app_api.onboarding import clean_text, day_view, parent_view
from src.common import db, i18n, timeutil, weather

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

MED_WORDS = ("med", "dawai", "dawa", "tablet", "goli", "bp", "sugar", "insulin", "medicine")


def parent_weather(parent: dict) -> dict:
    if parent.get("lat") is None or parent.get("lon") is None:
        return {}
    try:
        return weather.get_weather(float(parent["lat"]), float(parent["lon"]))
    except Exception:
        return {}


def ensure_today_checkin(parent: dict) -> dict:
    date = timeutil.today_ist()
    existing = db.get_checkin(parent["parent_id"], date)
    if existing:
        if not existing.get("weather"):
            fresh = parent_weather(parent)
            if fresh:
                existing["weather"] = fresh
                db.update_checkin(parent["parent_id"], date, {"weather": fresh})
        return existing
    weather_data = parent_weather(parent)
    row = {
        "parent_id": parent["parent_id"],
        "date": date,
        "status": "sent",
        "sent_at": timeutil.iso_utc(),
        "weather": weather_data,
        "level": "green",
        "flags": [],
        "nudges_sent": [],
        "done_reminders": [],
    }
    db.put_checkin(row)
    return row


def ensure_morning_message(parent: dict) -> tuple[dict, str]:
    checkin = ensure_today_checkin(parent)
    date = checkin.get("date") or timeutil.today_ist()
    messages = db.list_chat_messages(parent["parent_id"], audience="parent", limit=50)
    for message in messages:
        meta = message.get("meta") or {}
        if message.get("kind") == "morning" and meta.get("date") == date:
            return checkin, message.get("text") or ""
    weather_data = checkin.get("weather") or {}
    text = i18n.render_checkin(
        parent,
        weather_data,
        date,
        language=i18n.language_code(parent.get("language")),
    )
    append_message(
        parent["parent_id"],
        "parent",
        "agent",
        text,
        kind="morning",
        level="green",
        meta={"date": date},
    )
    return checkin, text


def reminders_with_status(parent: dict, checkin: dict) -> list[dict]:
    done = set(checkin.get("done_reminders") or [])
    reminders = []
    for item in parent.get("reminders") or []:
        reminders.append(
            {
                "id": item.get("id"),
                "label": item.get("label") or "",
                "time": item.get("time") or "07:30",
                "days": item.get("days") or "Every day",
                "done": item.get("id") in done,
            }
        )
    return reminders


def contact_list(family_id: str) -> list[dict]:
    contacts = []
    for contact in db.list_contacts(family_id):
        phone = contact.get("phone") or contact.get("contact") or ""
        if contact.get("role") == "child" or contact.get("phone"):
            contacts.append(
                {
                    "id": contact.get("contact_id"),
                    "name": contact.get("name") or "",
                    "relation": contact.get("relation") or ("Child" if contact.get("role") == "child" else "Family"),
                    "phone": phone,
                }
            )
    return contacts


def handle_parent_dashboard(event: dict, body: dict):
    parent, error = require_parent(event, body)
    if error:
        return error
    checkin, morning_text = ensure_morning_message(parent)
    messages = db.list_chat_messages(parent["parent_id"], audience="parent", limit=50)
    return json_response(
        200,
        {
            "parent": parent_view(parent),
            "today": {
                **day_view(checkin),
                "morning_message": morning_text,
                "highlight": checkin.get("level") == "red",
            },
            "reminders": reminders_with_status(parent, checkin),
            "messages": [message_view(item) for item in messages],
            "emergency_contacts": contact_list(parent.get("family_id") or ""),
        },
    )


def prev_history(parent_id: str, date: str) -> list[dict]:
    previous = db.recent_checkins(parent_id, 8)
    return [
        row["extraction"]
        for row in previous
        if row.get("extraction") and row.get("date") != date
    ][:7]


def medicine_reminder_ids(parent: dict) -> list[str]:
    ids = []
    reminders = parent.get("reminders") or []
    for item in reminders:
        label = str(item.get("label") or "").lower()
        if not label or any(word in label for word in MED_WORDS):
            ids.append(item.get("id"))
    return [item for item in ids if item]


def process_parent_message(parent: dict, text: str) -> dict:
    from agent.agent import analyze
    from src.common import rules
    from src.common.models import Extraction

    date = timeutil.today_ist()
    checkin = ensure_today_checkin(parent)
    weather_data = checkin.get("weather") or {}
    history = prev_history(parent["parent_id"], date)
    language = i18n.language_code(parent.get("language"))

    if not text.strip():
        reply = i18n.render_unclear(language)
        append_message(parent["parent_id"], "parent", "agent", reply, kind="chat")
        return {
            "reply": reply,
            "status": "unclear",
            "level": "green",
            "flags": [],
            "today": day_view(checkin),
            "reminders": reminders_with_status(parent, checkin),
        }

    try:
        extraction = analyze(parent, date, text, history)
    except Exception:
        extraction = Extraction.empty()

    evaluation = rules.evaluate(extraction, history, transcript=text, weather=weather_data)
    extraction.one_line_summary = weather.summary_with_weather(extraction.one_line_summary, weather_data)

    append_message(
        parent["parent_id"],
        "parent",
        "parent",
        text,
        kind="chat",
        meta={"input": "text"},
    )

    done = list(checkin.get("done_reminders") or [])
    if extraction.meds_taken in ("yes", "partial"):
        for reminder_id in medicine_reminder_ids(parent):
            if reminder_id not in done:
                done.append(reminder_id)

    row = {
        **checkin,
        "parent_id": parent["parent_id"],
        "date": date,
        "status": "replied",
        "replied_at": timeutil.iso_utc(),
        "weather": weather_data,
        "extraction": extraction.to_dict(),
        "evidence": rules.evidence_lines(extraction),
        "level": evaluation.level,
        "flags": evaluation.flag_ids(),
        "done_reminders": done,
    }
    db.put_checkin(row)

    call = parent.get("display_name") or parent.get("name") or "Parent"
    if evaluation.level == "red":
        heard = [
            SYMPTOM_LABELS.get(symptom.kind, str(symptom.kind).replace("_", " "))
            for symptom in extraction.symptoms
            if symptom.kind in SYMPTOM_LABELS
        ]
        what = " and ".join(dict.fromkeys(heard[:2])) or "something serious"
        db.put_alert(
            {
                "family_id": parent.get("family_id") or "",
                "alert_id": f"alert_{uuid.uuid4().hex[:10]}",
                "ts": timeutil.iso_utc(),
                "level": "red",
                "type": "checkin",
                "parent_id": parent["parent_id"],
                "text": f"{call} mentioned {what} today. Please call now.",
                "channels_sent": ["app"],
            }
        )
        reply = i18n.render_red_parent(parent, language=language)
    elif extraction.transcript_quality == "unclear":
        reply = i18n.render_unclear(language)
    else:
        followup = extraction.needs_followup_question
        followup_text = i18n.render_followup(followup, language) if followup and followup != "none" else ""
        reply = " ".join(part for part in (i18n.render_ack(language), followup_text) if part)

    append_message(
        parent["parent_id"],
        "parent",
        "agent",
        reply,
        kind="chat",
        level=evaluation.level,
        meta={"flags": evaluation.flag_ids()},
    )
    return {
        "reply": reply,
        "status": "replied",
        "level": evaluation.level,
        "flags": evaluation.flag_ids(),
        "today": day_view(row),
        "reminders": reminders_with_status(parent, row),
        "reply_message": reply,
    }


def handle_parent_chat(event: dict, body: dict):
    parent, error = require_parent(event, body)
    if error:
        return error
    text = clean_text(body.get("text"), 1500)
    if not text and body.get("audio_base64"):
        try:
            text = clean_text(transcribe_upload(body, parent), 1500)
        except Exception:
            return json_response(422, {"error": "could not understand audio"})
    if not text:
        return json_response(400, {"error": "text or audio is required"})
    result = process_parent_message(parent, text)
    return json_response(200, result)


def handle_reminder_done(event: dict, body: dict):
    parent, error = require_parent(event, body)
    if error:
        return error
    reminder_id = clean_text(body.get("reminder_id"), 60)
    if not reminder_id:
        return json_response(400, {"error": "reminder_id is required"})
    valid = {item.get("id") for item in parent.get("reminders") or []}
    if reminder_id not in valid:
        return json_response(404, {"error": "reminder not found"})
    checkin = ensure_today_checkin(parent)
    done = list(checkin.get("done_reminders") or [])
    wanted = bool(body.get("done", True))
    if wanted and reminder_id not in done:
        done.append(reminder_id)
    if not wanted and reminder_id in done:
        done = [item for item in done if item != reminder_id]
    db.update_checkin(parent["parent_id"], checkin["date"], {"done_reminders": done})
    updated = {**checkin, "done_reminders": done}
    return json_response(200, {"reminders": reminders_with_status(parent, updated)})


def handle_parent_profile(event: dict, body: dict):
    parent, error = require_parent(event, body)
    if error:
        return error
    updates = {}
    if "language" in body:
        updates["language"] = i18n.language_code(body.get("language"))
    if updates:
        db.update_parent(parent["parent_id"], updates)
        parent = {**parent, **updates}
    return json_response(200, {"parent": parent_view(parent)})


def handle_parent_emergency(event: dict, body: dict):
    parent, error = require_parent(event, body)
    if error:
        return error
    call = parent.get("display_name") or parent.get("name") or "Parent"
    alert_id = f"alert_{uuid.uuid4().hex[:10]}"
    alert = {
        "family_id": parent.get("family_id") or "",
        "alert_id": alert_id,
        "ts": timeutil.iso_utc(),
        "level": "red",
        "type": "emergency",
        "parent_id": parent["parent_id"],
        "text": f"Emergency: {call} pressed the emergency button. Please call now.",
        "channels_sent": ["app"],
    }
    db.put_alert(alert)
    contacts = contact_list(parent.get("family_id") or "")
    append_message(
        parent["parent_id"],
        "parent",
        "agent",
        f"Emergency alert sent. {call}, please call your family now."
        if not contacts
        else "Emergency alert sent to your family. Calling your family now.",
        kind="emergency",
        level="red",
    )
    return json_response(
        200,
        {
            "alert": alert,
            "contacts": contacts,
            "call_number": contacts[0]["phone"] if contacts and contacts[0].get("phone") else "",
        },
    )
