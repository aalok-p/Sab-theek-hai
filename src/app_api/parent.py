from __future__ import annotations

import json
import logging
import uuid

from src.app_api.chat import append_message, message_view, transcribe_upload
from src.app_api.common import json_response, require_parent
from src.app_api.onboarding import clean_text, day_view, parent_view
from src.common import db, i18n, llm, timeutil, weather

logger = logging.getLogger(__name__)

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


def recent_parent_messages(parent_id: str, limit: int = 8) -> list[dict]:
    rows = db.list_chat_messages(parent_id, audience="parent", limit=30)
    picked = []
    for row in rows[-limit:]:
        role = row.get("role")
        if role not in ("parent", "agent"):
            continue
        picked.append(
            {
                "role": "user" if role == "parent" else "assistant",
                "content": str(row.get("text") or "")[:500],
            }
        )
    return picked


def build_parent_reply(parent: dict, text: str, extraction: dict, evaluation, input_kind: str) -> str:
    language = i18n.language_code(parent.get("language"))
    lang_name = i18n.language_name(language)
    call = parent.get("display_name") or parent.get("name") or "there"
    relation = parent.get("relation") or "family member"
    summary = (extraction.get("one_line_summary") or "").strip()
    level = evaluation.level
    flags = evaluation.flag_ids()
    if not llm.ready():
        if level == "red":
            return i18n.render_red_parent(parent, language=language)
        if extraction.get("transcript_quality") == "unclear":
            return i18n.render_unclear(language)
        followup = extraction.get("needs_followup_question")
        followup_text = i18n.render_followup(followup, language) if followup and followup != "none" else ""
        return " ".join(part for part in (i18n.render_ack(language, call), followup_text) if part)

    history = recent_parent_messages(parent["parent_id"])
    system = (
        f"You are Hushiee, a warm family check-in companion talking to {call}. "
        f"Reply in {lang_name}. Keep it short (1-3 lines), natural, and caring, like WhatsApp chat. "
        f"Address {call} warmly. Acknowledge what they said clearly. "
        "After a normal update, reassure them and tell them you will update their family (for example: 'Main aapke parivaar ko update kar dunga'). "
        "Ask one gentle follow-up question when helpful (how are you feeling now, did you take medicine, did you eat, did you rest). "
        "If they said they took medicine or are feeling fine, appreciate them and still ask one small caring follow-up. "
        "Never diagnose, never give medical advice, never suggest medicines or doses. "
        "If there are red flags, tell them calmly to contact their family now and call 112/108 if it feels serious, keep the message supportive. "
        "Do not mention internal systems, scores, or rules. Do not be dry or robotic."
    )
    context = {
        "input_kind": input_kind,
        "extraction_summary": summary,
        "level": level,
        "flags": flags,
        "mood": extraction.get("mood"),
        "meds_taken": extraction.get("meds_taken"),
        "needs_followup_question": extraction.get("needs_followup_question"),
    }
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": "Context: " + json.dumps(context, ensure_ascii=False)},
    ]
    if history and history[-1].get("role") == "user" and history[-1].get("content") == str(text)[:500]:
        messages.extend(history[:-1])
        messages.append({"role": "user", "content": text})
    else:
        messages.extend(history)
        messages.append({"role": "user", "content": text})
    try:
        reply = llm.chat(messages, max_tokens=220, temperature=0.5).strip()
        reply = " ".join(reply.split())
        if reply:
            return reply[:500]
    except Exception:
        logger.exception("parent chat reply generation failed")
    if level == "red":
        return i18n.render_red_parent(parent, language=language)
    if extraction.get("transcript_quality") == "unclear":
        return i18n.render_unclear(language)
    return i18n.render_ack(language, call)


def share_parent_summary(parent: dict, extraction: dict, level: str, input_kind: str) -> None:
    if extraction.get("transcript_quality") == "unclear":
        return
    clean = " ".join((extraction.get("one_line_summary") or "").split()).strip()
    if not clean:
        return
    lowered = clean.lower()
    if lowered in {"unclear reply", "no clear reply"}:
        return
    has_signal = bool(extraction.get("symptoms")) or extraction.get("meds_taken") in ("yes", "no", "partial") or level in ("red", "amber")
    mood = extraction.get("mood") or "not_clear"
    if mood not in ("ok", "not_clear"):
        has_signal = True
    if not has_signal and input_kind != "voice":
        return
    call = parent.get("display_name") or parent.get("name") or "Parent"
    prefix = "Voice update" if input_kind == "voice" else "Update"
    text = f"{prefix} from {call}: {clean}"
    append_message(
        parent["parent_id"],
        "child",
        "agent",
        text,
        kind="parent_update",
        level=level,
        meta={"source": "parent_chat", "input": input_kind},
    )


def process_parent_message(parent: dict, text: str, input_kind: str = "text") -> dict:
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
        meta={"input": input_kind},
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

    reply = build_parent_reply(parent, text, extraction.to_dict(), evaluation, input_kind)
    share_parent_summary(parent, extraction.to_dict(), evaluation.level, input_kind)

    append_message(
        parent["parent_id"],
        "parent",
        "agent",
        reply,
        kind="chat",
        level=evaluation.level,
        meta={"flags": evaluation.flag_ids(), "input": input_kind},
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
    input_kind = "text"
    if not text and body.get("audio_base64"):
        input_kind = "voice"
        try:
            text = clean_text(transcribe_upload(body, parent), 1500)
        except Exception:
            return json_response(422, {"error": "could not understand audio"})
    if not text:
        return json_response(400, {"error": "text or audio is required"})
    result = process_parent_message(parent, text, input_kind=input_kind)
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
