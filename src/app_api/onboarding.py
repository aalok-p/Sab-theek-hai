from __future__ import annotations

import os
import secrets
import uuid

from src.common import db, i18n, timeutil, weather
from src.app_api import google_auth
from src.app_api.common import json_response, parse_body, query_params, require_child

DEFAULT_SETTINGS = {
    "theme": "teal",
    "child_language": "English",
    "parent_language": "Hindi",
    "paused": False,
    "checkin_time": "07:30",
    "schedule_days": "Every day",
}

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


def clean_text(value, limit: int = 200) -> str:
    return " ".join(str(value or "").split())[:limit]


def invite_link(code: str) -> str:
    template = os.environ.get("APP_INVITE_LINK", "stheekhai://join?code={code}")
    return template.format(code=code)


def normalize_reminders(raw, default_time: str = "07:30") -> list[dict]:
    reminders = []
    items = raw if isinstance(raw, list) else []
    for index, item in enumerate(items):
        if isinstance(item, str):
            item = {"label": item}
        if not isinstance(item, dict):
            continue
        label = clean_text(item.get("label") or item.get("text"), 120)
        time = clean_text(item.get("time"), 5) or default_time
        days = clean_text(item.get("days"), 40) or "Every day"
        if not label and not item.get("time"):
            continue
        reminders.append(
            {
                "id": clean_text(item.get("id"), 40) or f"rem_{uuid.uuid4().hex[:6]}",
                "label": label,
                "time": time,
                "days": days,
            }
        )
    return reminders


def conditions_from(body: dict) -> list[str]:
    raw = body.get("conditions")
    if isinstance(raw, list):
        return [clean_text(item, 80) for item in raw if clean_text(item, 80)]
    if isinstance(raw, str) and raw.strip():
        return [part.strip() for part in raw.replace(";", ",").split(",") if part.strip()]
    raw_meds = body.get("meds")
    if isinstance(raw_meds, list):
        return [clean_text(item, 80) for item in raw_meds if clean_text(item, 80)]
    return []


def with_coords(body: dict, city: str) -> tuple[float | None, float | None, str]:
    lat = body.get("lat")
    lon = body.get("lon")
    resolved_city = city
    if (lat is None or lon is None) and city:
        coords = weather.geocode_city(city)
        if coords:
            lat, lon = coords
            resolved_city = city
    try:
        lat_value = float(lat) if lat is not None else None
        lon_value = float(lon) if lon is not None else None
    except (TypeError, ValueError):
        lat_value, lon_value = None, None
    return lat_value, lon_value, resolved_city


def build_parent_record(family_id: str, body: dict, primary: bool, parent_id: str) -> dict:
    name = clean_text(body.get("name"), 80) or clean_text(body.get("call"), 80) or "Parent"
    call = clean_text(body.get("call") or body.get("display_name"), 80) or name
    city = clean_text(body.get("city"), 80)
    lat, lon, city = with_coords(body, city)
    conditions = conditions_from(body)
    reminders = normalize_reminders(
        body.get("reminders") or body.get("reminder"),
        default_time=clean_text(body.get("checkin_time"), 5) or "07:30",
    )
    if not reminders:
        reminders = [
            {
                "id": "rem_primary",
                "label": clean_text(body.get("reminder_label"), 120),
                "time": clean_text(body.get("reminder_time") or body.get("checkin_time"), 5) or "07:30",
                "days": "Every day",
            }
        ]
    language = i18n.language_code(body.get("language"))
    code = clean_text(body.get("invite_code"), 12) or uuid.uuid4().hex[:6].upper()
    return {
        "parent_id": parent_id,
        "family_id": family_id,
        "name": name,
        "display_name": call,
        "call": call,
        "phone": clean_text(body.get("phone"), 30),
        "city": city,
        "lat": lat,
        "lon": lon,
        "language": language,
        "tz": "Asia/Kolkata",
        "checkin_time": reminders[0]["time"],
        "schedule_days": reminders[0]["days"],
        "reminders": reminders,
        "conditions": conditions,
        "meds": list(conditions),
        "desc": "; ".join(conditions),
        "invite_code": code,
        "invite_link": invite_link(code),
        "app_token": secrets.token_urlsafe(24),
        "consent_at": None,
        "paused": False,
        "primary": primary,
        "role": "parent",
        "created_at": timeutil.iso_utc(),
    }


def parent_view(parent: dict) -> dict:
    reminders = parent.get("reminders") or []
    return {
        "parent_id": parent.get("parent_id"),
        "name": parent.get("name") or parent.get("display_name") or "Parent",
        "call": parent.get("display_name") or parent.get("call") or parent.get("name") or "Parent",
        "phone": parent.get("phone") or "",
        "city": parent.get("city") or "",
        "language": i18n.language_code(parent.get("language")),
        "language_name": i18n.language_name(parent.get("language")),
        "conditions": parent.get("conditions") or [],
        "reminders": reminders,
        "invite_code": parent.get("invite_code"),
        "invite_link": parent.get("invite_link") or invite_link(parent.get("invite_code") or ""),
        "primary": bool(parent.get("primary")),
        "paused": bool(parent.get("paused")),
        "joined": bool(parent.get("consent_at")),
    }


def sorted_parents(family_id: str) -> list[dict]:
    parents = db.parents_for_family(family_id)
    return sorted(parents, key=lambda item: (not item.get("primary"), item.get("parent_id", "")))


def fallback_summary(extraction: dict) -> str:
    parts = []
    meds = extraction.get("meds_taken")
    if meds == "yes":
        parts.append("took medicine")
    elif meds == "partial":
        parts.append("took medicine partly")
    elif meds == "no":
        parts.append("did not take medicine")
    mood = extraction.get("mood")
    if mood in ("low", "anxious", "irritable"):
        parts.append(f"mood {mood}")
    symptoms = [
        SYMPTOM_LABELS.get(str(item.get("kind") or ""), str(item.get("kind") or "").replace("_", " "))
        for item in extraction.get("symptoms", [])
        if item.get("kind")
    ]
    if symptoms:
        parts.append("mentioned " + ", ".join(dict.fromkeys(symptoms)))
    if not parts:
        return ""
    text = ", ".join(parts) + "."
    return text[0].upper() + text[1:]


def day_view(row: dict) -> dict:
    extraction = row.get("extraction") or {}
    summary = extraction.get("one_line_summary") or fallback_summary(extraction)
    summary = weather.summary_with_weather(summary, row.get("weather"))
    symptoms = []
    for item in extraction.get("symptoms", []):
        kind = str(item.get("kind") or "")
        if kind:
            symptoms.append({"kind": kind, "label": SYMPTOM_LABELS.get(kind, kind.replace("_", " "))})
    mood = extraction.get("mood") or "not_clear"
    return {
        "date": row.get("date"),
        "status": row.get("status", "sent"),
        "level": row.get("level", "green"),
        "flags": row.get("flags", []),
        "mood": mood,
        "symptoms": symptoms,
        "meds_taken": extraction.get("meds_taken", "not_mentioned"),
        "summary": summary,
        "weather": row.get("weather") or {},
    }


def new_family_record(
    family_id: str,
    token: str,
    name: str,
    phone: str = "",
    email: str = "",
    picture: str = "",
    family_name: str = "",
) -> dict:
    family = {
        "family_id": family_id,
        "family_name": family_name or f"{name}'s family",
        "welcome_name": name,
        "child_name": name,
        "child_phone": phone,
        "child_email": email,
        "child_picture": picture,
        "dash_token": token,
        "settings": DEFAULT_SETTINGS,
        "created_at": timeutil.iso_utc(),
    }
    return family


def new_child_contact(family_id: str, name: str, phone: str, token: str) -> dict:
    return {
        "family_id": family_id,
        "contact_id": "child_1",
        "role": "child",
        "name": name,
        "phone": phone,
        "contact": phone,
        "relation": "Child",
        "notify_levels": ["red"],
        "opted_in": True,
        "dash_token": token,
    }


def child_view(family: dict) -> dict:
    return {
        "name": family.get("child_name") or family.get("welcome_name") or "",
        "phone": family.get("child_phone") or "",
        "email": family.get("child_email") or "",
    }


def child_session_payload(family: dict, created: bool = False) -> dict:
    child = child_view(family)
    return {
        "family_id": family.get("family_id"),
        "child_token": family.get("dash_token"),
        "child": child,
        "created": created,
        "needs_profile": not bool(child["phone"]),
    }


def handle_create_child(body: dict):
    name = clean_text(body.get("name"), 80)
    phone = clean_text(body.get("phone"), 30)
    if not name:
        return json_response(400, {"error": "name is required"})
    family_id = f"fam_{uuid.uuid4().hex[:10]}"
    token = secrets.token_urlsafe(24)
    family = new_family_record(
        family_id,
        token,
        name,
        phone=phone,
        family_name=clean_text(body.get("family_name"), 80),
    )
    contact = new_child_contact(family_id, name, phone, token)
    db.put_family(family)
    db.put_contact(contact)
    return json_response(
        201,
        {
            "family_id": family_id,
            "child_token": token,
            "child": {"name": name, "phone": phone},
        },
    )


def handle_google_auth(body: dict):
    token = str(body.get("id_token") or body.get("credential") or "").strip()
    if not token:
        return json_response(400, {"error": "id_token is required"})
    allowed = google_auth.allowed_client_ids()
    if not allowed:
        return json_response(503, {"error": "Google sign-in is not configured."})
    try:
        claims = google_auth.verify_google_id_token(token, allowed)
    except google_auth.GoogleUnavailableError:
        return json_response(503, {"error": "Google sign-in is temporarily unavailable. Please try again."})
    except google_auth.GoogleAuthError:
        return json_response(401, {"error": "Google sign-in could not be verified. Please try again."})
    subject = str(claims["sub"]).strip()
    email = clean_text(claims.get("email"), 160)
    name = clean_text(claims.get("name") or claims.get("given_name"), 80) or "Child"
    picture = clean_text(claims.get("picture"), 500)
    existing = db.get_child_auth(subject)
    if existing:
        family = db.get_family(str(existing.get("family_id") or ""))
        if family:
            return json_response(200, child_session_payload(family, created=False))
        db.delete_child_auth(subject)
    family_id = f"fam_{uuid.uuid4().hex[:10]}"
    token = secrets.token_urlsafe(24)
    family = new_family_record(family_id, token, name, email=email, picture=picture)
    if not db.claim_child_auth(subject, family_id, email):
        existing = db.get_child_auth(subject)
        family = db.get_family(str((existing or {}).get("family_id") or "")) if existing else None
        if not family:
            return json_response(409, {"error": "Sign-in is already in progress. Please try again."})
        return json_response(200, child_session_payload(family, created=False))
    try:
        db.put_family(family)
        db.put_contact(new_child_contact(family_id, name, "", token))
    except Exception:
        db.delete_child_auth(subject)
        raise
    return json_response(201, child_session_payload(family, created=True))


def handle_update_child(event: dict, body: dict):
    family, family_id, error = require_child(event, body)
    if error:
        return error
    updates = {}
    if "name" in body:
        name = clean_text(body.get("name"), 80)
        if not name:
            return json_response(400, {"error": "name is required"})
        updates["child_name"] = name
        updates["welcome_name"] = name
    if "phone" in body:
        phone = clean_text(body.get("phone"), 30)
        if not phone:
            return json_response(400, {"error": "phone is required"})
        updates["child_phone"] = phone
    if not updates:
        return json_response(400, {"error": "no fields to update"})
    db.update_family(family_id, updates)
    updated = {**family, **updates}
    contacts = db.list_contacts(family_id)
    child_contact = next((item for item in contacts if item.get("role") == "child"), None)
    if child_contact:
        db.put_contact(
            {
                **child_contact,
                "name": updated.get("child_name") or "",
                "phone": updated.get("child_phone") or "",
                "contact": updated.get("child_phone") or "",
            }
        )
    else:
        db.put_contact(
            new_child_contact(
                family_id,
                updated.get("child_name") or "",
                updated.get("child_phone") or "",
                updated.get("dash_token") or "",
            )
        )
    return json_response(200, child_session_payload(updated, created=False))


def handle_add_parent(event: dict, body: dict):
    family, family_id, error = require_child(event, body)
    if error:
        return error
    call = clean_text(body.get("call") or body.get("display_name"), 80)
    name = clean_text(body.get("name"), 80) or call
    if not name:
        return json_response(400, {"error": "parent name is required"})
    existing = sorted_parents(family_id)
    parent_id = clean_text(body.get("parent_id"), 40) or f"p_{uuid.uuid4().hex[:8]}"
    parent = build_parent_record(family_id, body, primary=len(existing) == 0, parent_id=parent_id)
    db.put_parent(parent)
    return json_response(201, {"parent": {**parent_view(parent), "invite_link": parent["invite_link"]}})


def handle_update_parent(event: dict, body: dict):
    family, family_id, error = require_child(event, body)
    if error:
        return error
    parent_id = clean_text(body.get("parent_id"), 40)
    if not parent_id:
        return json_response(400, {"error": "parent_id is required"})
    parent = db.get_parent(parent_id)
    if not parent or parent.get("family_id") != family_id:
        return json_response(404, {"error": "parent not found"})
    updates = {}
    if "name" in body:
        updates["name"] = clean_text(body.get("name"), 80)
    if "call" in body or "display_name" in body:
        value = clean_text(body.get("call") or body.get("display_name"), 80)
        updates["display_name"] = value
        updates["call"] = value
    if "phone" in body:
        updates["phone"] = clean_text(body.get("phone"), 30)
    if "city" in body:
        city = clean_text(body.get("city"), 80)
        lat, lon, city = with_coords(body, city)
        updates["city"] = city
        updates["lat"] = lat
        updates["lon"] = lon
    if "language" in body:
        updates["language"] = i18n.language_code(body.get("language"))
    if "conditions" in body or "meds" in body:
        conditions = conditions_from(body)
        updates["conditions"] = conditions
        updates["meds"] = conditions
        updates["desc"] = "; ".join(conditions)
    if "reminders" in body or "reminder" in body:
        reminders = normalize_reminders(body.get("reminders") or body.get("reminder"))
        if reminders:
            updates["reminders"] = reminders
            updates["checkin_time"] = reminders[0]["time"]
            updates["schedule_days"] = reminders[0]["days"]
    if updates:
        db.update_parent(parent_id, updates)
    updated = {**parent, **updates}
    return json_response(200, {"parent": parent_view(updated)})


def find_parent_by_code(code: str) -> dict | None:
    wanted = clean_text(code, 20).upper()
    if not wanted:
        return None
    for parent in db.all_parents():
        if str(parent.get("invite_code") or "").upper() == wanted:
            return parent
    return None


def handle_join(body: dict):
    code = clean_text(body.get("invite_code") or body.get("code"), 20)
    parent_id = clean_text(body.get("parent_id"), 40)
    parent = db.get_parent(parent_id) if parent_id else None
    if parent and code:
        if str(parent.get("invite_code") or "").upper() != code.upper():
            parent = None
    if parent is None and code:
        parent = find_parent_by_code(code)
    if not parent:
        return json_response(404, {"error": "invite code not found"})
    updates = {}
    if not parent.get("app_token"):
        updates["app_token"] = secrets.token_urlsafe(24)
    if not parent.get("consent_at"):
        updates["consent_at"] = timeutil.iso_utc()
    if updates:
        db.update_parent(parent["parent_id"], updates)
        parent = {**parent, **updates}
    return json_response(
        200,
        {
            "parent_id": parent["parent_id"],
            "parent_token": parent["app_token"],
            "family_id": parent.get("family_id"),
            "parent": parent_view(parent),
        },
    )


def handle_child_dashboard(event: dict, body: dict):
    family, family_id, error = require_child(event, body)
    if error:
        return error
    today = timeutil.today_ist()
    parents = sorted_parents(family_id)
    member_payloads = []
    for parent in parents:
        rows = db.recent_checkins(parent["parent_id"], 7)
        days = [day_view(row) for row in rows]
        today_row = next((row for row in rows if row.get("date") == today), None)
        member_payloads.append(
            {
                **parent_view(parent),
                "today": day_view(today_row) if today_row else None,
                "days": days,
            }
        )
    contacts = []
    for contact in db.list_contacts(family_id):
        contacts.append(
            {
                "id": contact.get("contact_id"),
                "role": contact.get("role"),
                "name": contact.get("name") or "",
                "phone": contact.get("phone") or contact.get("contact") or "",
                "relation": contact.get("relation") or "",
            }
        )
    alerts = []
    for alert in db.recent_alerts(family_id, 20):
        alerts.append(
            {
                "alert_id": alert.get("alert_id"),
                "parent_id": alert.get("parent_id"),
                "level": alert.get("level", "green"),
                "type": alert.get("type", "checkin"),
                "text": alert.get("text") or "",
                "ts": alert.get("ts"),
                "acked_at": alert.get("acked_at"),
            }
        )
    return json_response(
        200,
        {
            "family_id": family_id,
            "child": {
                "name": family.get("child_name") or family.get("welcome_name") or "",
                "phone": family.get("child_phone") or "",
                "email": family.get("child_email") or "",
            },
            "parents": member_payloads,
            "contacts": contacts,
            "alerts": alerts,
        },
    )
