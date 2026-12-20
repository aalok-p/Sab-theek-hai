import base64
import json
import logging
import os
import re
import uuid

from src.common import db, i18n, notify, scheduler, telegram, timeutil

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

DEFAULT_SETTINGS = {
    "theme": "teal",
    "child_language": "English",
    "parent_language": "Hindi",
    "paused": False,
    "checkin_time": "07:30",
    "schedule_days": "Every day",
}

LANGUAGE_CODES = {
    "English": "en-IN",
    "Hindi": "hi-IN",
    "Hinglish": "hi-IN",
    "Marathi": "mr-IN",
}

SETTINGS_FIELDS = {
    "theme": "theme",
    "child_language": "child_language",
    "childLanguage": "child_language",
    "parent_language": "parent_language",
    "parentLanguage": "parent_language",
    "paused": "paused",
    "checkin_time": "checkin_time",
    "checkinTime": "checkin_time",
    "schedule_days": "schedule_days",
    "scheduleDays": "schedule_days",
}

MEMBER_TEXT_FIELDS = {
    "name": "name",
    "display_name": "display_name",
    "call": "display_name",
    "phone": "phone",
    "tg": "tg",
    "tg_chat_id": "tg_chat_id",
    "tgChatId": "tg_chat_id",
    "city": "city",
    "language": "language",
    "tz": "tz",
    "desc": "desc",
    "parent_addon": "parent_addon",
    "parentAddon": "parent_addon",
    "child_addon": "child_addon",
    "childAddon": "child_addon",
    "role": "role",
}

def cors_headers():
    headers = {
        "Access-Control-Allow-Headers": "content-type,x-dashboard-token,authorization",
        "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,PATCH,OPTIONS",
        "Content-Type": "application/json",
    }
    origin = os.environ.get("CORS_ORIGIN", "").strip()
    if origin:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
    return headers

def json_response(status, body):
    return {
        "statusCode": status,
        "headers": cors_headers(),
        "body": json.dumps(body, ensure_ascii=False, default=str),
    }

def parse_body(event):
    body = event.get("body")
    if body is None:
        return {}
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8")
    if isinstance(body, str):
        if not body.strip():
            return {}
        body = json.loads(body)
    return body if isinstance(body, dict) else {}

def header_value(event, name):
    headers = event.get("headers") or {}
    wanted = name.lower()
    for key, value in headers.items():
        if str(key).lower() == wanted:
            return value
    return None

def query_params(event):
    return event.get("queryStringParameters") or {}

def request_token(event, body):
    direct = header_value(event, "x-dashboard-token")
    if direct:
        return direct
    auth = header_value(event, "authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    params = query_params(event)
    for value in (params.get("k"), params.get("token"), body.get("k"), body.get("token")):
        if value:
            return str(value)
    return None

def family_from_request(event, body):
    params = query_params(event)
    return (
        body.get("family_id")
        or body.get("family")
        or params.get("family")
        or params.get("family_id")
        or os.environ.get("DEMO_FAMILY_ID", "fam1")
    )

def authorised(family_id, token):
    if not token:
        return False
    try:
        family = db.get_family(family_id)
        if family and family.get("dash_token") == token:
            return True
        contacts = db.list_contacts(family_id)
    except Exception:
        logger.exception("could not check family token")
        return False
    return any(contact.get("dash_token") == token for contact in contacts)

def normalize_reminder(reminder, index):
    if not isinstance(reminder, dict):
        reminder = {}
    return {
        "id": reminder.get("id") or f"rem_{index + 1}",
        "label": reminder.get("label") or "",
        "time": reminder.get("time") or "07:30",
        "days": reminder.get("days") or "Every day",
    }

def normalize_reminders(item):
    reminders = item.get("reminders")
    if isinstance(reminders, list) and reminders:
        return [normalize_reminder(reminder, index) for index, reminder in enumerate(reminders)]
    time = item.get("time") or item.get("checkin_time") or item.get("checkinTime") or "07:30"
    days = item.get("days") or item.get("schedule_days") or item.get("scheduleDays") or "Every day"
    return [{"id": "rem_primary", "label": "", "time": time, "days": days}]

def normalize_settings(raw, base=None):
    merged = dict(DEFAULT_SETTINGS)
    if isinstance(base, dict):
        merged.update(base)
    for key, value in (raw or {}).items():
        target = SETTINGS_FIELDS.get(key)
        if not target:
            continue
        if target == "paused":
            merged[target] = bool(value)
        else:
            merged[target] = value
    return merged

def chat_id_from_telegram(value):
    text = str(value or "").strip()
    if not text or not re.fullmatch(r"-?\d+", text):
        return None
    try:
        return int(text)
    except ValueError:
        return None

def build_parent(family_id, item, primary, parent_id=None):
    reminders = normalize_reminders(item)
    first = reminders[0]
    call = item.get("call") or item.get("display_name") or item.get("name") or "Parent"
    name = item.get("name") or call
    tg = item.get("tg") or ""
    tg_chat_id = item.get("tg_chat_id")
    if tg_chat_id in (None, "") and tg:
        tg_chat_id = chat_id_from_telegram(tg)
    return {
        "parent_id": parent_id or f"p_{uuid.uuid4().hex[:8]}",
        "family_id": family_id,
        "display_name": call,
        "name": name,
        "call": call,
        "phone": item.get("phone") or "",
        "tg": tg,
        "tg_chat_id": tg_chat_id,
        "city": item.get("city") or "",
        "lat": item.get("lat"),
        "lon": item.get("lon"),
        "language": item.get("language") or "hi-IN",
        "tz": item.get("tz") or "Asia/Kolkata",
        "checkin_time": first["time"],
        "schedule_days": first["days"],
        "reminders": reminders,
        "desc": item.get("desc") or "",
        "parent_addon": item.get("parent_addon") or item.get("parentAddon") or "",
        "child_addon": item.get("child_addon") or item.get("childAddon") or "",
        "meds": item.get("meds") or [],
        "invite_code": item.get("invite_code") or uuid.uuid4().hex[:6],
        "consent_at": item.get("consent_at"),
        "paused": bool(item.get("paused", False)),
        "primary": bool(primary),
        "role": item.get("role") or "parent",
    }

def member_view(parent, index):
    reminders = parent.get("reminders") or [
        {
            "id": "rem_primary",
            "label": "",
            "time": parent.get("checkin_time") or "07:30",
            "days": parent.get("schedule_days") or "Every day",
        }
    ]
    return {
        "id": parent.get("parent_id"),
        "parent_id": parent.get("parent_id"),
        "name": parent.get("name") or parent.get("display_name") or "Parent",
        "call": parent.get("display_name") or parent.get("call") or parent.get("name") or "Parent",
        "city": parent.get("city") or "",
        "lat": parent.get("lat"),
        "lon": parent.get("lon"),
        "phone": parent.get("phone") or "",
        "tg": parent.get("tg") or "",
        "tg_chat_id": parent.get("tg_chat_id"),
        "reminders": reminders,
        "time": parent.get("checkin_time") or reminders[0].get("time") or "07:30",
        "days": parent.get("schedule_days") or reminders[0].get("days") or "Every day",
        "desc": parent.get("desc") or "",
        "parentAddon": parent.get("parent_addon") or "",
        "childAddon": parent.get("child_addon") or "",
        "role": parent.get("role") or "parent",
        "primary": bool(parent.get("primary")) or index == 0,
        "paused": bool(parent.get("paused")),
        "consent_at": parent.get("consent_at"),
        "invite_code": parent.get("invite_code"),
        "language": parent.get("language"),
    }

def sorted_parents(family_id):
    parents = db.parents_for_family(family_id)
    return sorted(parents, key=lambda item: (not item.get("primary"), item.get("parent_id", "")))

def contact_view(contact):
    data = dict(contact)
    data.pop("dash_token", None)
    data.setdefault("id", data.get("contact_id"))
    if not data.get("contact"):
        tg = data.get("tg") or ""
        tg_chat_id = data.get("tg_chat_id")
        data["contact"] = tg or (f"Telegram ID {tg_chat_id}" if tg_chat_id else data.get("email") or "")
    if not data.get("relation"):
        role = data.get("role") or "family"
        data["relation"] = "Child" if role == "child" else "Neighbour" if role == "neighbour" else "Family"
    return data

def family_view(family):
    return {
        "family_id": family.get("family_id"),
        "family_name": family.get("family_name") or "",
        "welcome_name": family.get("welcome_name") or "",
        "settings": normalize_settings(family.get("settings") or {}),
        "created_at": family.get("created_at"),
    }

def member_updates(body):
    updates = {}
    for source, target in MEMBER_TEXT_FIELDS.items():
        if source in body:
            updates[target] = body[source]
    if "tg" in body and not body.get("tg_chat_id") and not body.get("tgChatId"):
        parsed_chat_id = chat_id_from_telegram(body.get("tg"))
        if parsed_chat_id is not None:
            updates["tg_chat_id"] = parsed_chat_id
    for field in ("lat", "lon", "meds", "invite_code", "consent_at", "primary"):
        if field in body:
            updates[field] = body[field]
    if "paused" in body:
        updates["paused"] = bool(body["paused"])
    if "reminders" in body or any(key in body for key in ("time", "days", "checkin_time", "schedule_days")):
        reminders = normalize_reminders(body)
        updates["reminders"] = reminders
        updates["checkin_time"] = reminders[0]["time"]
        updates["schedule_days"] = reminders[0]["days"]
    return updates

def sync_schedule(parent):
    try:
        scheduler.sync_parent_schedule(parent)
    except Exception:
        logger.exception("could not sync schedule for %s", parent.get("parent_id"))

def send_parent_greeting(parent):
    """Send the first bot message if the parent already has a Telegram chat id.

    Telegram bots cannot initiate a chat with an @username, so parents without
    a numeric chat id still need to tap their invite link first.
    """
    chat_id = parent.get("tg_chat_id")
    if chat_id in (None, "") or parent.get("welcome_sent_at"):
        return False
    language = parent.get("language") or "hi-IN"
    script = f"{i18n.render_welcome(parent, language)} {i18n.render_consent_question(parent, language)}"
    try:
        telegram.send_message(chat_id, script)
    except Exception:
        logger.exception("could not send greeting to parent=%s chat_id=%s", parent.get("parent_id"), chat_id)
        return False
    try:
        db.update_parent(parent["parent_id"], {"welcome_sent_at": timeutil.iso_utc()})
    except Exception:
        logger.exception("could not mark greeting sent for %s", parent.get("parent_id"))
    return True

def remove_schedule(parent_id):
    try:
        scheduler.delete_parent_schedule(parent_id)
    except Exception:
        logger.exception("could not delete schedule for %s", parent_id)

def handle_create_family(body):
    family_id = body.get("family_id") or f"fam_{uuid.uuid4().hex[:8]}"
    if db.get_family(family_id):
        return json_response(409, {"error": "family already exists"})
    dash_token = body.get("dash_token") or uuid.uuid4().hex
    settings = normalize_settings(body.get("settings") or {})
    family = {
        "family_id": family_id,
        "family_name": body.get("family_name") or body.get("familyName") or "My Family",
        "welcome_name": body.get("welcome_name") or body.get("welcomeName") or "Family",
        "dash_token": dash_token,
        "settings": settings,
        "created_at": timeutil.iso_utc(),
    }
    members_input = body.get("members")
    if not isinstance(members_input, list) or not members_input:
        if body.get("name") or body.get("call") or body.get("display_name"):
            members_input = [body]
        else:
            members_input = []
    if not members_input:
        return json_response(400, {"error": "at least one member is required"})
    db.put_family(family)
    created = []
    greetings_sent = 0
    default_language = LANGUAGE_CODES.get(settings.get("parent_language"), "hi-IN")
    for index, item in enumerate(members_input):
        parent_id = item.get("id") or item.get("member_id") or item.get("parent_id")
        item_with_language = {**item, "language": item.get("language") or default_language}
        parent = build_parent(family_id, item_with_language, primary=(index == 0), parent_id=parent_id)
        db.put_parent(parent)
        sync_schedule(parent)
        if send_parent_greeting(parent):
            greetings_sent += 1
        created.append(member_view(parent, index))
    child = body.get("child") or {}
    contact = {
        "family_id": family_id,
        "contact_id": child.get("contact_id") or "child_1",
        "role": child.get("role") or "child",
        "name": child.get("name") or family["welcome_name"],
        "tg_chat_id": child.get("tg_chat_id"),
        "email": child.get("email"),
        "notify_levels": child.get("notify_levels") or ["green", "amber", "red"],
        "opted_in": True,
        "dash_token": dash_token,
    }
    db.put_contact(contact)
    return json_response(
        201,
        {
            **family_view(family),
            "dash_token": dash_token,
            "members": created,
            "contacts": [contact_view(contact)],
            "greetings_sent": greetings_sent,
        },
    )

def handle_get_family(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    family = db.get_family(family_id)
    if not family:
        return json_response(404, {"error": "family not found"})
    parents = sorted_parents(family_id)
    contacts = [contact_view(contact) for contact in db.list_contacts(family_id)]
    return json_response(
        200,
        {
            **family_view(family),
            "members": [member_view(parent, index) for index, parent in enumerate(parents)],
            "contacts": contacts,
        },
    )

def handle_post_member(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    family = db.get_family(family_id)
    if not family:
        return json_response(404, {"error": "family not found"})
    existing = sorted_parents(family_id)
    primary = bool(body.get("primary")) or len(existing) == 0
    parent_id = body.get("id") or body.get("member_id") or body.get("parent_id")
    settings = normalize_settings(family.get("settings") or {})
    default_language = LANGUAGE_CODES.get(settings.get("parent_language"), "hi-IN")
    body_with_language = {**body, "language": body.get("language") or default_language}
    parent = build_parent(family_id, body_with_language, primary=primary, parent_id=parent_id)
    db.put_parent(parent)
    sync_schedule(parent)
    greeting_sent = send_parent_greeting(parent)
    return json_response(201, {"member": member_view(parent, len(existing)), "greeting_sent": greeting_sent})


def resolve_member_id(event, body):
    params = query_params(event)
    path_params = event.get("pathParameters") or {}
    return (
        body.get("id")
        or body.get("member_id")
        or body.get("parent_id")
        or params.get("id")
        or params.get("member_id")
        or params.get("parent_id")
        or path_params.get("id")
    )

def handle_put_member(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    member_id = resolve_member_id(event, body)
    if not member_id:
        return json_response(400, {"error": "member id is required"})
    parent = db.get_parent(member_id)
    if not parent or parent.get("family_id") != family_id:
        return json_response(404, {"error": "member not found"})
    updates = member_updates(body)
    if updates:
        db.update_parent(member_id, updates)
    updated = {**parent, **updates}
    if updates:
        sync_schedule(updated)
    greeting_sent = False
    if "tg_chat_id" in updates and updates.get("tg_chat_id") != parent.get("tg_chat_id"):
        greeting_sent = send_parent_greeting({**updated, "welcome_sent_at": None})
    parents = sorted_parents(family_id)
    index = next((i for i, item in enumerate(parents) if item.get("parent_id") == member_id), 0)
    return json_response(200, {"member": member_view(updated, index), "greeting_sent": greeting_sent})

def handle_delete_member(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    member_id = resolve_member_id(event, body)
    if not member_id:
        return json_response(400, {"error": "member id is required"})
    parent = db.get_parent(member_id)
    if not parent or parent.get("family_id") != family_id:
        return json_response(404, {"error": "member not found"})
    parents = sorted_parents(family_id)
    if len(parents) <= 1:
        return json_response(409, {"error": "at least one member is required"})
    db.delete_parent(member_id)
    remove_schedule(member_id)
    remaining = [item for item in parents if item.get("parent_id") != member_id]
    if parent.get("primary") and remaining:
        db.update_parent(remaining[0]["parent_id"], {"primary": True})
    return json_response(200, {"deleted": member_id})

def handle_post_contact(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    if not db.get_family(family_id):
        return json_response(404, {"error": "family not found"})
    name = str(body.get("name") or "").strip()
    contact_value = str(body.get("contact") or body.get("tg") or "").strip()
    if not name or not contact_value:
        return json_response(400, {"error": "name and phone or Telegram ID are required"})
    relation = str(body.get("relation") or "Family").strip()
    role = body.get("role") or ("neighbour" if "neighbour" in relation.lower() else "family")
    contact = {
        "family_id": family_id,
        "contact_id": body.get("id") or body.get("contact_id") or f"contact_{uuid.uuid4().hex[:8]}",
        "role": role,
        "name": name,
        "relation": relation,
        "contact": contact_value,
        "tg": contact_value if contact_value.startswith("@") else "",
        "tg_chat_id": chat_id_from_telegram(contact_value),
        "notify": body.get("notify") or "Red only",
        "notify_levels": body.get("notify_levels") or ["red"],
        "opted_in": True,
    }
    db.put_contact(contact)
    return json_response(201, {"contact": contact_view(contact)})

def handle_delete_contact(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    contact_id = body.get("id") or body.get("contact_id") or query_params(event).get("id")
    if not contact_id:
        return json_response(400, {"error": "contact id is required"})
    contact = db.get_contact(family_id, contact_id)
    if not contact:
        return json_response(404, {"error": "contact not found"})
    db.delete_contact(family_id, contact_id)
    return json_response(200, {"deleted": contact_id})

def handle_ack_alert(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    params = query_params(event)
    alert_id = body.get("alert_id") or params.get("alert_id")
    if not alert_id:
        return json_response(400, {"error": "alert_id is required"})
    by = body.get("by") or body.get("acked_by") or "child"
    if not notify.ack(family_id, alert_id, by=by):
        return json_response(404, {"error": "alert not found"})
    return json_response(200, {"acked": True, "family_id": family_id, "alert_id": alert_id, "by": by})

def handle_patch_settings(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    family = db.get_family(family_id)
    if not family:
        return json_response(404, {"error": "family not found"})
    patch = body.get("settings") if isinstance(body.get("settings"), dict) else body
    settings = normalize_settings(patch, base=family.get("settings") or {})
    updates = {"settings": settings}
    if "family_name" in body or "familyName" in body:
        updates["family_name"] = body.get("family_name") or body.get("familyName")
    if "welcome_name" in body or "welcomeName" in body:
        updates["welcome_name"] = body.get("welcome_name") or body.get("welcomeName")
    db.update_family(family_id, updates)
    changed_keys = {SETTINGS_FIELDS.get(key) for key in patch if SETTINGS_FIELDS.get(key)}
    for parent in db.parents_for_family(family_id):
        parent_updates = {}
        if "paused" in changed_keys:
            parent_updates["paused"] = bool(settings["paused"])
        reminders = parent.get("reminders")
        if "checkin_time" in changed_keys or "schedule_days" in changed_keys:
            reminders = [dict(item) for item in (reminders or [])]
            if not reminders:
                reminders = [{
                    "id": "rem_primary",
                    "label": "",
                    "time": parent.get("checkin_time") or "07:30",
                    "days": parent.get("schedule_days") or "Every day",
                }]
            if "checkin_time" in changed_keys:
                parent_updates["checkin_time"] = settings["checkin_time"]
                reminders[0]["time"] = settings["checkin_time"]
            if "schedule_days" in changed_keys:
                parent_updates["schedule_days"] = settings["schedule_days"]
                reminders[0]["days"] = settings["schedule_days"]
            parent_updates["reminders"] = reminders
        if "parent_language" in changed_keys:
            parent_updates["language"] = LANGUAGE_CODES.get(settings.get("parent_language"), "hi-IN")
        if parent_updates:
            db.update_parent(parent["parent_id"], parent_updates)
            sync_schedule({**parent, **parent_updates})
    return json_response(
        200,
        {
            "family_id": family_id,
            "family_name": updates.get("family_name", family.get("family_name")),
            "welcome_name": updates.get("welcome_name", family.get("welcome_name")),
            "settings": settings,
        },
    )

def invoke_send_checkin(parent_id):
    function = os.environ.get("SEND_CHECKIN_FUNCTION")
    if not function:
        return False
    if os.environ.get("STH_OFFLINE", "").lower() in ("1", "true", "yes"):
        return False
    import boto3

    boto3.client("lambda", region_name=os.environ.get("AWS_REGION")).invoke(
        FunctionName=function,
        InvocationType="Event",
        Payload=json.dumps({"parent_id": parent_id}).encode("utf-8"),
    )
    return True

def handle_checkin_test(event, body):
    family_id = family_from_request(event, body)
    if not authorised(family_id, request_token(event, body)):
        return json_response(403, {"error": "forbidden"})
    parents = sorted_parents(family_id)
    if not parents:
        return json_response(404, {"error": "family has no members"})
    member_id = resolve_member_id(event, body)
    parent = next((item for item in parents if item.get("parent_id") == member_id), None) if member_id else parents[0]
    if not parent:
        return json_response(404, {"error": "member not found"})
    if parent.get("paused"):
        return json_response(409, {"error": "check-ins are paused"})
    if not parent.get("tg_chat_id"):
        return json_response(409, {"error": "parent has not connected Telegram yet"})
    if not parent.get("consent_at"):
        return json_response(409, {"error": "parent has not said Haan on Telegram yet"})
    try:
        queued = invoke_send_checkin(parent["parent_id"])
    except Exception:
        logger.exception("could not invoke send_checkin for %s", parent["parent_id"])
        return json_response(500, {"error": "could not queue check-in"})
    return json_response(
        202,
        {
            "queued": queued,
            "test": True,
            "family_id": family_id,
            "parent_id": parent["parent_id"],
        },
    )

def lambda_handler(event, context):
    event = event if isinstance(event, dict) else {}
    request = event.get("requestContext", {}).get("http", {})
    method = (request.get("method") or event.get("httpMethod") or "GET").upper()
    if method == "OPTIONS":
        return json_response(200, {})
    path = (request.get("path") or event.get("rawPath") or event.get("path") or "").rstrip("/")
    try:
        body = parse_body(event)
    except (ValueError, TypeError, UnicodeDecodeError):
        return json_response(400, {"error": "bad request"})

    try:
        if path.endswith("/alerts/ack"):
            if method != "POST":
                return json_response(405, {"error": "method not allowed"})
            return handle_ack_alert(event, body)
        if path.endswith("/checkin/test"):
            if method != "POST":
                return json_response(405, {"error": "method not allowed"})
            return handle_checkin_test(event, body)
        if path.endswith("/settings"):
            if method != "PATCH":
                return json_response(405, {"error": "method not allowed"})
            return handle_patch_settings(event, body)
        if path.endswith("/members"):
            if method == "POST":
                return handle_post_member(event, body)
            if method == "PUT":
                return handle_put_member(event, body)
            if method == "DELETE":
                return handle_delete_member(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path.endswith("/contacts"):
            if method == "POST":
                return handle_post_contact(event, body)
            if method == "DELETE":
                return handle_delete_contact(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path.endswith("/family"):
            if method == "POST":
                return handle_create_family(body)
            if method == "GET":
                return handle_get_family(event, body)
            return json_response(405, {"error": "method not allowed"})
        return json_response(404, {"error": "not found"})
    except Exception:
        logger.exception("family api request failed path=%s method=%s", path, method)
        return json_response(500, {"error": "internal error"})
