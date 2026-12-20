"""webhook Lambda — Person A (Telegram -> API Gateway -> SQS/commands).

Every update:
  1. X-Telegram-Bot-Api-Secret-Token must match (401 otherwise).
  2. update_id is claimed in ``updates_seen`` (one row/handling on Telegram retry).
  3. Voice -> reply-queue SQS, text -> reply-queue as a transcript.
  4. /start <code>, /start child_<code>, /start neighbour_<code>, /band,
     /shuru, /checkin and /link are handled here.
  5. callback_query ack:<family>:<alert_id> -> notify.ack().
  6. Return 200 fast with the instant "Sun liya, dhanyavaad.".
"""

from __future__ import annotations

import base64
import hmac
import json
import logging
import os

from src.common import db, i18n, notify, onboarding, telegram, timeutil, voice

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, ensure_ascii=False),
    }


def _header(event: dict, name: str) -> str | None:
    headers = event.get("headers") or {}
    wanted = name.lower()
    for key, value in headers.items():
        if str(key).lower() == wanted:
            return value
    return None


def _secret() -> str | None:
    direct = os.environ.get("TG_SECRET")
    if direct:
        return direct
    param = os.environ.get("TG_SECRET_PARAM")
    if not param:
        return None
    try:
        import boto3

        client = boto3.client("ssm", region_name=os.environ.get("AWS_REGION"))
        return client.get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    except Exception:
        logger.exception("could not read Telegram secret from SSM")
        return None


def _authorised(event: dict) -> bool:
    expected = _secret()
    provided = _header(event, "X-Telegram-Bot-Api-Secret-Token")
    if not expected or not provided:
        return False
    return hmac.compare_digest(str(expected), str(provided))


def _parse_update(event: dict) -> dict | None:
    body = event.get("body")
    if body is None:
        return None
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8")
    if isinstance(body, str):
        body = json.loads(body) if body.strip() else None
    return body if isinstance(body, dict) else None


def _enqueue(payload: dict) -> None:
    queue_url = os.environ.get("REPLY_QUEUE_URL") or os.environ.get("QUEUE_URL")
    if not queue_url:
        raise RuntimeError("REPLY_QUEUE_URL is not set")
    import boto3

    boto3.client("sqs", region_name=os.environ.get("AWS_REGION")).send_message(
        QueueUrl=queue_url, MessageBody=json.dumps(payload, ensure_ascii=False)
    )


def _invoke_send_checkin(parent_id: str) -> None:
    function = os.environ.get("SEND_CHECKIN_FUNCTION")
    if not function:
        raise RuntimeError("SEND_CHECKIN_FUNCTION is not set")
    import boto3

    boto3.client("lambda", region_name=os.environ.get("AWS_REGION")).invoke(
        FunctionName=function,
        InvocationType="Event",
        Payload=json.dumps({"parent_id": parent_id}).encode("utf-8"),
    )


def _send(chat_id, text: str) -> None:
    if chat_id is None or chat_id == "":
        return
    try:
        telegram.send_message(chat_id, text)
    except Exception:
        logger.exception("could not send Telegram reply to %s", chat_id)


def _handle_callback(callback: dict) -> None:
    data = callback.get("data") or ""
    parsed = notify.parse_ack(data)
    if not parsed:
        return
    family_id, alert_id = parsed
    by = (callback.get("from") or {}).get("first_name") or "child"
    acknowledged = notify.ack(family_id, alert_id, by=by)
    callback_id = callback.get("id") or ""
    try:
        telegram.answer_callback(
            callback_id,
            "Got it. Alert acknowledged."
            if acknowledged
            else "That alert is no longer active.",
        )
    except Exception:
        logger.exception("answerCallbackQuery failed for %s", callback_id)


def _start(arg: str, chat_id, first_name: str | None) -> None:
    if not arg:
        _send(chat_id, i18n.render_start_help())
        return

    for role in ("child", "neighbour"):
        prefix = f"{role}_"
        if arg.startswith(prefix):
            code = arg[len(prefix) :]
            parent = onboarding.find_parent_by_code(code)
            if not parent:
                _send(chat_id, i18n.render_invite_invalid())
                return
            try:
                onboarding.link_contact(
                    parent["family_id"], role, chat_id, name=first_name
                )
            except Exception:
                logger.exception("could not link %s contact", role)
                _send(chat_id, "Abhi link nahi ho paya. Thodi der baad try kijiye.")
                return
            _send(chat_id, i18n.render_link_ok(parent, role))
            return

    parent = onboarding.find_parent_by_code(arg)
    if not parent:
        _send(chat_id, i18n.render_invite_invalid())
        return
    try:
        onboarding.link_parent_chat(parent, chat_id)
    except Exception:
        logger.exception("could not store parent chat id")
        _send(chat_id, "Abhi shuru nahi ho paya. Thodi der baad try kijiye.")
        return
    language = parent.get("language") or "hi-IN"
    welcome = i18n.render_welcome(parent, language)
    question = i18n.render_consent_question(parent, language)
    script = f"{welcome} {question}"
    try:
        voice.send_spoken(
            chat_id,
            script,
            language_code=language,
            fallback_text=script,
        )
    except Exception:
        logger.exception("welcome voice failed for %s", parent.get("parent_id"))
        _send(chat_id, script)


def _band(chat_id) -> None:
    parent = onboarding.find_parent_by_chat(chat_id)
    if not parent:
        _send(chat_id, i18n.render_start_help())
        return
    db.update_parent(parent["parent_id"], {"paused": True})
    parent = {**parent, "paused": True}
    _send(chat_id, i18n.render_pause_ack())
    try:
        notify.notify(
            parent.get("family_id", "fam1"),
            "amber",
            i18n.render_child_paused(parent),
            parent=parent,
            buttons=False,
            store_alert=False,
            email=False,
        )
    except Exception:
        logger.exception("could not tell the child about pause")


def _shuru(chat_id) -> None:
    parent = onboarding.find_parent_by_chat(chat_id)
    if not parent:
        _send(chat_id, i18n.render_start_help())
        return
    db.update_parent(parent["parent_id"], {"paused": False})
    parent = {**parent, "paused": False}
    _send(chat_id, i18n.render_resume_ack())
    try:
        notify.notify(
            parent.get("family_id", "fam1"),
            "amber",
            i18n.render_child_resumed(parent),
            parent=parent,
            buttons=False,
            store_alert=False,
            email=False,
        )
    except Exception:
        logger.exception("could not tell the child about resume")
    if not parent.get("consent_at"):
        _send(chat_id, i18n.render_consent_question(parent, parent.get("language")))


def _checkin(chat_id) -> None:
    parent = onboarding.find_parent_by_chat(chat_id)
    if not parent:
        _send(chat_id, i18n.render_start_help())
        return
    if not parent.get("consent_at"):
        _send(chat_id, i18n.render_consent_question(parent, parent.get("language")))
        return
    if parent.get("paused"):
        _send(chat_id, i18n.render_pause_ack())
        return
    _send(chat_id, i18n.render_checkin_ack())
    _invoke_send_checkin(parent["parent_id"])


def _link(chat_id) -> None:
    contact = onboarding.find_contact_by_chat(chat_id)
    if not contact or contact.get("role") != "child":
        _send(chat_id, i18n.render_start_help())
        return
    url = notify.dashboard_url(contact.get("family_id", ""))
    if not url:
        _send(chat_id, i18n.render_dashboard_link_missing())
        return
    _send(chat_id, i18n.render_dashboard_link(url))


def _handle_command(
    text: str, chat_id, message_id: object, first_name: str | None
) -> None:
    parts = text.strip().split(maxsplit=1)
    command = parts[0].split("@", 1)[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if command == "/start":
        _start(arg, chat_id, first_name)
    elif command == "/band":
        _band(chat_id)
    elif command == "/shuru":
        _shuru(chat_id)
    elif command == "/checkin":
        _checkin(chat_id)
    elif command == "/link":
        _link(chat_id)
    else:
        logger.info("ignored unknown command %s message_id=%s", command, message_id)


def _route(update: dict) -> None:
    callback = update.get("callback_query")
    if callback:
        _handle_callback(callback)
        return

    message = update.get("message") or update.get("edited_message")
    if not isinstance(message, dict):
        return
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    message_id = message.get("message_id")
    sender = message.get("from") or {}
    first_name = sender.get("first_name")
    date = timeutil.date_from_timestamp(message.get("date"))
    text = (message.get("text") or "").strip()
    voice_note = message.get("voice") or message.get("audio")

    if text.startswith("/"):
        _handle_command(text, chat_id, message_id, first_name)
        return

    parent = onboarding.find_parent_by_chat(chat_id)
    if not parent:
        logger.info("ignored message from unlinked chat %s", chat_id)
        return

    # Consent is required before any voice note or text can enter the queue.
    if not parent.get("consent_at"):
        if text and onboarding.is_affirmative(text):
            onboarding.mark_consent(parent)
            _send(chat_id, i18n.render_consent_ack(parent, parent.get("language")))
        else:
            _send(chat_id, i18n.render_consent_question(parent, parent.get("language")))
        return

    if voice_note:
        file_id = voice_note.get("file_id")
        if not file_id:
            return
        _enqueue(
            {
                "parent_id": parent["parent_id"],
                "date": date,
                "file_id": file_id,
                "message_id": message_id,
                "chat_id": chat_id,
                "kind": "voice",
            }
        )
        _send(chat_id, i18n.render_ack(parent.get("language")))
        return

    if not text:
        return

    _enqueue(
        {
            "parent_id": parent["parent_id"],
            "date": date,
            "transcript": text,
            "message_id": message_id,
            "chat_id": chat_id,
            "kind": "text",
        }
    )
    _send(chat_id, i18n.render_ack(parent.get("language")))


def lambda_handler(event, context):  # pragma: no cover - AWS entry point
    event = event if isinstance(event, dict) else {}
    if not _authorised(event):
        return _response(401, {"error": "unauthorized"})

    try:
        update = _parse_update(event)
    except (ValueError, TypeError, UnicodeDecodeError):
        return _response(400, {"error": "bad request"})
    if not update:
        return _response(400, {"error": "bad request"})

    update_id = update.get("update_id")
    if update_id is not None:
        try:
            claimed = db.claim_update(update_id)
        except Exception:
            logger.exception("could not claim update_id=%s", update_id)
            return _response(500, {"ok": False})
        if not claimed:
            logger.info("duplicate update_id=%s ignored", update_id)
            return _response(200, {"ok": True, "duplicate": True})

    try:
        _route(update)
    except Exception:
        logger.exception("webhook routing failed for update_id=%s", update_id)
        if update_id is not None:
            try:
                db.release_update(update_id)
            except Exception:
                logger.exception("could not release update_id=%s", update_id)
        return _response(500, {"ok": False})

    return _response(200, {"ok": True})
