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
from datetime import datetime, timedelta, timezone
from typing import Any

import boto3

from src.common import db, telegram

logger = logging.getLogger(__name__)


def new_alert_id() -> str:
    return f"{int(time.time())}-{uuid.uuid4().hex[:6]}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def dashboard_url(family_id: str) -> str:
    base = os.environ.get("DASHBOARD_URL", "").rstrip("/")
    if not base:
        return ""
    try:
        family = db.get_family(family_id)
        token = (family or {}).get("dash_token", "")
    except Exception:
        logger.exception("could not load family %s for dashboard url", family_id)
        token = ""
    if not token:
        return ""
    return f"{base}/?family={family_id}&k={token}"


def alert_keyboard(alert_id: str, family_id: str) -> dict:
    rows: list[list[dict]] = [
        [{"text": "Got it", "callback_data": f"ack:{family_id}:{alert_id}"}]
    ]
    url = dashboard_url(family_id)
    if url:
        rows.append([{"text": "Open dashboard", "url": url}])
    return {"inline_keyboard": rows}


def parse_ack(callback_data: str) -> tuple[str, str] | None:
    """Split ``ack:<family_id>:<alert_id>`` for Person A's webhook.

    Returns ``(family_id, alert_id)`` or ``None`` for any other callback.
    """
    if not callback_data or not callback_data.startswith("ack:"):
        return None
    parts = callback_data.split(":", 2)
    if len(parts) != 3 or not parts[1] or not parts[2]:
        return None
    return parts[1], parts[2]


def ack(family_id: str, alert_id: str, by: str = "child", at: str | None = None) -> bool:
    """Record the child tapping "Got it". Returns False if the alert is unknown.

    The alert id is found among the family's recent alerts because the sort key
    is ``ts#alert_id`` and callback_data only carries the id.
    """
    try:
        alerts = db.recent_alerts(family_id, 25)
    except Exception:
        logger.exception("could not load alerts to acknowledge %s", alert_id)
        return False

    match = next((item for item in alerts if item.get("alert_id") == alert_id), None)
    if not match:
        return False
    if match.get("acked_by"):
        return True  # idempotent: a double tap is fine

    sk = match.get("sk") or f"{match.get('ts')}#{alert_id}"
    try:
        db.ack_alert(family_id, sk, by, at or _now_iso())
        return True
    except Exception:
        logger.exception("could not acknowledge alert %s", alert_id)
        return False


def resend_unacked(
    family_id: str,
    minutes: int = 15,
    now: datetime | None = None,
    dry_run: bool = False,
) -> list[str]:
    """Re-send each unacknowledged red alert once after ``minutes``.

    Person A's sweeper (or the 15-minute check) calls this per family. Returns
    the alert ids that were re-sent. Acknowledged, recent or already re-sent
    alerts are skipped, so running it every minute is safe.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    try:
        alerts = db.recent_alerts(family_id, 25)
    except Exception:
        logger.exception("could not load alerts for resend in %s", family_id)
        return []

    contacts: list[dict] = []
    if not dry_run:
        try:
            contacts = db.list_contacts(family_id)
        except Exception:
            logger.exception("could not load contacts for resend in %s", family_id)

    resent: list[str] = []
    for alert in alerts:
        if alert.get("level") != "red":
            continue
        if alert.get("acked_by") or alert.get("acked_at") or alert.get("resent_at"):
            continue
        try:
            when = datetime.fromisoformat(str(alert.get("ts", "")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if now - when < timedelta(minutes=minutes):
            continue

        alert_id = alert.get("alert_id") or ""
        text = "Still no answer. " + str(alert.get("text", ""))
        channels: list[str] = []

        for contact in contacts:
            if contact.get("opted_in") is False:
                continue
            if "red" not in _levels_for(contact):
                continue
            chat_id = contact.get("tg_chat_id")
            if not chat_id:
                continue
            channel = f"telegram:{contact.get('role', 'child')}"
            if dry_run:
                channels.append(channel)
                continue
            try:
                telegram.send_message(
                    chat_id, text, reply_markup=alert_keyboard(alert_id, family_id)
                )
                channels.append(channel)
            except Exception:
                logger.exception("resend to %s failed for alert %s", channel, alert_id)

        if not dry_run and not channels:
            continue

        resent.append(alert_id)
        if dry_run:
            continue
        sk = alert.get("sk") or f"{alert.get('ts')}#{alert_id}"
        try:
            db.update_alert(
                family_id,
                sk,
                {
                    "resent_at": _now_iso(),
                    "resent_count": int(alert.get("resent_count") or 0) + 1,
                },
            )
        except Exception:
            logger.exception("could not mark alert %s as resent", alert_id)

    return resent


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
