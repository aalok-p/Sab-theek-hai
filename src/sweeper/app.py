"""sweeper Lambda — Person A (no-reply ladder + red-alert re-send).

Runs every 30 minutes (every minute with ``DEMO_SPEED=60``). For each parent
with a check-in row still unanswered:

    +2:30  nudge the parent on Telegram
    +4:30  message the child ("No reply from Papa yet. Maybe call.") with Got it
    +7:00  message the child again + the neighbour (if opted in)
           and on the second silent day in a row, a red alert to the family

Each step is appended to ``nudges_sent`` so a second run never repeats it. A
"Got it" from the child (any acked alert for the family after this check-in was
sent) stops the ladder. ``notify.resend_unacked`` is called for every family on
every run. All intervals are divided by ``DEMO_SPEED`` (default 1).
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone

from src.common import db, i18n, notify, telegram, timeutil

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

NUDGE_MIN = 2.5
CHILD_MIN = 4.5
NEIGHBOUR_MIN = 7.0
RESEND_MIN = 15.0
_SILENT_STATUSES = ("sent", "no_reply")


def _speed() -> float:
    raw = os.environ.get("DEMO_SPEED", "1")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 1.0
    return value if value > 0 else 1.0


def _recorded_steps(row: dict) -> set[str]:
    steps: set[str] = set()
    for item in row.get("nudges_sent") or []:
        if isinstance(item, dict) and item.get("step"):
            steps.add(str(item["step"]))
        elif isinstance(item, str):
            steps.add(item)
    return steps


def _stopped_by_ack(parent: dict, sent_at: datetime) -> bool:
    family_id = parent.get("family_id", "fam1")
    try:
        alerts = db.recent_alerts(family_id, 25)
    except Exception:
        logger.exception("could not check acks for %s", family_id)
        return False
    for alert in alerts:
        if not alert.get("acked_by") or not alert.get("acked_at"):
            continue
        acked_at = timeutil.parse_iso(alert.get("acked_at"))
        if acked_at is not None and acked_at >= sent_at:
            return True
    return False


def _yesterday(date: str) -> str:
    try:
        return (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=1)).strftime(
            "%Y-%m-%d"
        )
    except ValueError:
        return ""


def sweep_parent(
    parent: dict,
    now: datetime | None = None,
    dry_run: bool = False,
    speed: float | None = None,
) -> dict:
    speed = speed or _speed()
    now = timeutil.ensure_utc(now)
    parent_id = parent.get("parent_id")
    family_id = parent.get("family_id", "fam1")
    name = parent.get("display_name") or parent.get("name") or "Papa"
    result: dict = {"parent_id": parent_id, "actions": [], "dry_run": dry_run}

    if parent.get("paused"):
        result["skipped"] = "paused"
        return result
    if not parent.get("consent_at"):
        result["skipped"] = "no_consent"
        return result
    if not parent_id:
        result["skipped"] = "no_parent_id"
        return result

    date = timeutil.today_ist(now)
    result["date"] = date
    row = db.get_checkin(parent_id, date)
    if not row:
        result["skipped"] = "no_checkin"
        return result

    status = row.get("status")
    if status not in _SILENT_STATUSES:
        result["skipped"] = f"status:{status}"
        return result

    sent_at = timeutil.parse_iso(row.get("sent_at"))
    if sent_at is None:
        result["skipped"] = "no_sent_at"
        return result
    if sent_at > now:
        result["skipped"] = "not_due_yet"
        return result

    effective = (now - sent_at).total_seconds() * speed / 60.0
    result["effective_minutes"] = round(effective, 2)

    if _stopped_by_ack(parent, sent_at):
        result["stopped_by_ack"] = True
        return result

    steps = _recorded_steps(row)
    nudges = list(row.get("nudges_sent") or [])
    parent_chat = parent.get("tg_chat_id")

    def persist(new_status: str | None = None) -> None:
        if dry_run:
            return
        updates: dict = {"nudges_sent": nudges}
        if new_status:
            updates["status"] = new_status
            row["status"] = new_status
        db.update_checkin(parent_id, date, updates)
        row["nudges_sent"] = nudges

    def add_step(step: str) -> None:
        nudges.append({"step": step, "at": timeutil.iso_utc(now)})
        steps.add(step)

    # +2:30 — nudge the parent.
    if effective >= NUDGE_MIN and "nudge" not in steps:
        if dry_run:
            add_step("nudge")
            result["actions"].append("nudge")
        elif parent_chat:
            try:
                telegram.send_message(parent_chat, i18n.render_nudge(parent, parent.get("language")))
                add_step("nudge")
                persist()
                result["actions"].append("nudge")
            except Exception:
                logger.exception("nudge failed for %s", parent_id)
        else:
            logger.info("no parent chat id for %s; nudge skipped", parent_id)

    # +4:30 — first message to the child with a Got it button.
    if effective >= CHILD_MIN and "child" not in steps:
        alert_id = f"nr-{parent_id}-{date}-child"
        delivered = False
        if dry_run:
            delivered = True
        else:
            try:
                channels = notify.notify(
                    family_id,
                    "amber",
                    i18n.render_child_no_reply(name),
                    parent=parent,
                    alert_id=alert_id,
                    buttons=True,
                    store_alert=True,
                    email=False,
                )
                delivered = bool(channels)
            except Exception:
                logger.exception("child no-reply message failed for %s", parent_id)
        if delivered:
            add_step("child")
            persist()
            result["actions"].append("child")

    # +7:00 — child again + neighbour (if opted in).
    if effective >= NEIGHBOUR_MIN and "neighbour" not in steps:
        child_delivered = False
        neighbour_delivered = False
        if dry_run:
            child_delivered = True
            neighbour_delivered = True
        else:
            try:
                channels = notify.notify(
                    family_id,
                    "amber",
                    i18n.render_child_resend(name),
                    parent=parent,
                    alert_id=f"nr-{parent_id}-{date}-child-resend",
                    buttons=True,
                    store_alert=True,
                    email=False,
                )
                child_delivered = bool(channels)
            except Exception:
                logger.exception("child resend failed for %s", parent_id)
            try:
                for contact in db.list_contacts(family_id):
                    if contact.get("role") != "neighbour":
                        continue
                    if contact.get("opted_in") is False:
                        continue
                    chat_id = contact.get("tg_chat_id")
                    if not chat_id:
                        continue
                    telegram.send_message(chat_id, i18n.render_neighbour(name))
                    neighbour_delivered = True
            except Exception:
                logger.exception("neighbour message failed for %s", parent_id)

        if child_delivered or neighbour_delivered:
            add_step("neighbour")
            persist()
            if child_delivered:
                result["actions"].append("child_resend")
            if neighbour_delivered:
                result["actions"].append("neighbour")

    # Red alert on the second silent day in a row.
    if effective >= NEIGHBOUR_MIN and "red_second_day" not in steps:
        yesterday_date = _yesterday(date)
        yesterday_row = db.get_checkin(parent_id, yesterday_date) if yesterday_date else None
        yesterday_silent = (
            bool(yesterday_row) and yesterday_row.get("status") in _SILENT_STATUSES
        )
        if yesterday_silent:
            delivered = False
            if dry_run:
                delivered = True
            else:
                try:
                    channels = notify.notify(
                        family_id,
                        "red",
                        i18n.render_second_day_red(parent),
                        parent=parent,
                        alert_id=f"nr-{parent_id}-{date}-day2",
                        buttons=True,
                        store_alert=True,
                    )
                    delivered = bool(channels)
                except Exception:
                    logger.exception("second-day red alert failed for %s", parent_id)
            if delivered:
                add_step("red_second_day")
                persist(new_status="escalated")
                result["actions"].append("red_second_day")

    return result


def lambda_handler(event, context):  # pragma: no cover - AWS entry point
    event = event if isinstance(event, dict) else {}
    speed = _speed()
    now = timeutil.parse_iso(event.get("now")) or datetime.now(timezone.utc)
    dry_run = bool(event.get("dry_run"))

    parents = db.all_parents()
    swept = []
    for parent in parents:
        try:
            swept.append(sweep_parent(parent, now=now, dry_run=dry_run, speed=speed))
        except Exception:
            logger.exception("sweeper failed for %s", parent.get("parent_id"))
            swept.append({"parent_id": parent.get("parent_id"), "error": True})

    families = sorted({str(parent.get("family_id", "fam1")) for parent in parents})
    resent: dict[str, list[str]] = {}
    for family_id in families:
        try:
            resent[family_id] = notify.resend_unacked(
                family_id,
                minutes=RESEND_MIN / speed,
                now=now,
                dry_run=dry_run,
            )
        except Exception:
            logger.exception("resend_unacked failed for %s", family_id)
            resent[family_id] = []

    return {"swept": swept, "resent": resent}
