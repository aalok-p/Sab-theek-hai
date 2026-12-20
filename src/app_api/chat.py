from __future__ import annotations

import base64
import uuid

from src.app_api.common import json_response, require_child
from src.app_api.onboarding import clean_text, parent_view, sorted_parents
from src.common import chat_agent, db, timeutil, transcribe


def message_view(message: dict) -> dict:
    return {
        "id": message.get("msg_id"),
        "role": message.get("role"),
        "text": message.get("text") or "",
        "kind": message.get("kind") or "chat",
        "level": message.get("level") or "green",
        "created_at": message.get("created_at") or message.get("ts"),
    }


def append_message(
    parent_id: str,
    audience: str,
    role: str,
    text: str,
    kind: str = "chat",
    level: str = "green",
    meta: dict | None = None,
) -> dict:
    ts = timeutil.iso_utc()
    msg_id = uuid.uuid4().hex[:10]
    message = {
        "parent_id": parent_id,
        "sk": f"{ts}#{msg_id}",
        "msg_id": msg_id,
        "audience": audience,
        "role": role,
        "text": text,
        "kind": kind,
        "level": level,
        "created_at": ts,
        "meta": meta or {},
    }
    db.put_chat_message(message)
    return message


def transcribe_upload(body: dict, parent: dict) -> str:
    encoded = body.get("audio_base64")
    if not encoded:
        return ""
    try:
        audio = base64.b64decode(encoded)
    except (ValueError, TypeError):
        raise ValueError("invalid audio")
    media_type = str(body.get("media_type") or "audio/m4a")
    media_format = media_type.split("/")[-1].split(";")[0] or "m4a"
    if media_format in ("mpeg", "mp3"):
        media_format = "mp3"
    date = timeutil.today_ist()
    return transcribe.transcribe_and_cleanup(
        audio,
        parent["parent_id"],
        date,
        body.get("message_id") or "app_voice",
        language_code=parent.get("language") or "hi-IN",
        media_format=media_format,
    )


def child_parent(event: dict, body: dict):
    family, family_id, error = require_child(event, body)
    if error:
        return None, None, error
    parent_id = clean_text(body.get("parent_id"), 40)
    if not parent_id:
        return None, None, json_response(400, {"error": "parent_id is required"})
    parent = db.get_parent(parent_id)
    if not parent or parent.get("family_id") != family_id:
        return None, None, json_response(404, {"error": "parent not found"})
    return family, parent, None


def handle_get_child_chat(event: dict, body: dict):
    family, parent, error = child_parent(event, body)
    if error:
        return error
    messages = db.list_chat_messages(parent["parent_id"], audience="child", limit=50)
    return json_response(
        200,
        {
            "parent": parent_view(parent),
            "messages": [message_view(item) for item in messages],
        },
    )


def handle_post_child_chat(event: dict, body: dict):
    family, parent, error = child_parent(event, body)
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
    append_message(
        parent["parent_id"],
        "child",
        "child",
        text,
        kind="chat",
        meta={"input": input_kind},
    )
    result = chat_agent.child_chat(parent, text)
    reminder_added = bool(result.get("intent") == "add_reminder" and result.get("reminder"))
    append_message(
        parent["parent_id"],
        "child",
        "agent",
        result["reply"],
        kind="reminder" if reminder_added else "chat",
        meta={"intent": result.get("intent"), "reminder": result.get("reminder")},
    )
    return json_response(
        200,
        {
            "reply": result["reply"],
            "intent": result.get("intent"),
            "reminder_added": reminder_added,
            "reminder": result.get("reminder"),
            "reminders": result.get("reminders") or [],
        },
    )
