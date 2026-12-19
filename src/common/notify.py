"""The one alert entry point: notify(family_id, level, text).

Either person's Lambda can call this. Red goes to the child on Telegram at once
and is mirrored to SNS email; amber waits for the evening summary. A neighbour
is only messaged on a red escalation and only when opted in.

The function never raises: a failed channel is recorded and the demo continues.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from typing import Any

import boto3

from src.common import db, telegram

logger = logging.getLogger(__name__)


def new_alert_id() -> str:
    return f"{int(time.time())}-{uuid.uuid4().hex[:6]}"


def dashboard_url(family_id: str) -> str:
    base = os.environ.get("DASHBOARD_URL", "").rstrip("/")
    token = os.environ.get("DASHBOARD_TOKEN", "")
    if not base:
        return ""
    return f"{base}/?family={family_id}&k={token}"


def alert_keyboard(alert_id: str, family_id: str) -> dict:
    rows: list[list[dict]] = [
        [{"text": "Got it", "callback_data": f"ack:{alert_id}"}]
    ]
    url = dashboard_url(family_id)
    if url:
        rows.append([{"text": "Open dashboard", "url": url}])
    return {"inline_keyboard": rows}


def _levels_for(contact: dict) -> list[str]:
    levels = contact.get("notify_levels")
    if levels:
        return list(levels)
    return ["red"] if contact.get("role") == "neighbour" else ["green", "amber", "red"]


def _send_email(text: str) -> bool:
    topic = os.environ.get("ALERT_TOPIC_ARN")
    if not topic:
        return False
    try:
        boto3.client("sns", region_name=os.environ.get("AWS_REGION")).publish(
            TopicArn=topic, Subject="Sab Theek Hai", Message=text
        )
        return True
    except Exception:
        logger.exception("sns publish failed")
        return False


def notify(
    family_id: str,
    level: str,
    text: str,
    parent: dict[str, Any] | None = None,
    alert_id: str | None = None,
    contacts: list[dict] | None = None,
    dry_run: bool = False,
    store_alert: bool = True,
    email: bool | None = None,
    buttons: bool | None = None,
) -> list[str]:
    """Send ``text`` to everyone in the family allowed to see ``level``.

    Returns the channels that were attempted, e.g. ``["telegram:child"]``.
    """
    alert_id = alert_id or new_alert_id()
    parent_name = (parent or {}).get("display_name") or (parent or {}).get("name") or "Papa"
    channels: list[str] = []
    use_buttons = buttons if buttons is not None else level == "red"
    keyboard = alert_keyboard(alert_id, family_id) if use_buttons else None

    if not dry_run:
        try:
            contacts = contacts if contacts is not None else db.list_contacts(family_id)
        except Exception:
            logger.exception("could not load family contacts; telegram skipped")
            contacts = []

    for contact in contacts or []:
        if contact.get("opted_in") is False:
            continue
        if level not in _levels_for(contact):
            continue
        chat_id = contact.get("tg_chat_id")
        if not chat_id:
            continue
        channel = f"telegram:{contact.get('role', 'child')}"
        if dry_run:
            logger.info("dry-run %s -> %s", channel, text)
            channels.append(channel)
            continue
        try:
            telegram.send_message(chat_id, text, reply_markup=keyboard)
            channels.append(channel)
        except Exception:
            logger.exception("telegram send failed for %s", channel)

    want_email = email if email is not None else level == "red"
    if want_email:
        if dry_run:
            channels.append("sns:email")
        elif _send_email(text):
            channels.append("sns:email")

    if store_alert and not dry_run:
        try:
            db.put_alert(
                {
                    "family_id": family_id,
                    "alert_id": alert_id,
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "level": level,
                    "parent_id": (parent or {}).get("parent_id", ""),
                    "text": text,
                    "channels_sent": channels,
                }
            )
        except Exception:
            logger.exception("could not write alert row for %s", parent_name)

    return channels
