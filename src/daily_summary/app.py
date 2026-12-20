"""daily_summary: one safe message per parent per evening (8 PM IST).

Structured input only. The model may write the three or four lines, but the
output goes through safety.py; if the filter trips, the fixed fallback built
from rule ids is sent instead.
"""

from __future__ import annotations

import logging
import os

from agent.agent import write_summary
from src.common import db, i18n, notify, memory, timeutil

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _today() -> str:
    return timeutil.today_ist()


def summary_input(row: dict) -> dict:
    """The bits of a check-in the summary writer is allowed to see."""
    extraction = row.get("extraction") or {}
    return {
        "date": row.get("date"),
        "level": row.get("level", "green"),
        "flags": row.get("flags", []),
        "status": row.get("status"),
        "mood": extraction.get("mood"),
        "meds_taken": extraction.get("meds_taken"),
        "symptoms": [item.get("kind") for item in extraction.get("symptoms", [])],
        "downplaying": extraction.get("downplaying"),
        "summary": extraction.get("one_line_summary"),
        "weather": row.get("weather"),
    }


def summarize_parent(parent: dict, date: str | None = None, dry_run: bool = False) -> dict:
    date = date or _today()
    parent_id = parent["parent_id"]
    if parent.get("paused"):
        return {"parent_id": parent_id, "sent": False, "reason": "paused"}
    if not parent.get("consent_at"):
        return {"parent_id": parent_id, "sent": False, "reason": "no consent"}
    rows = db.recent_checkins(parent_id, 7)
    if not rows:
        return {"parent_id": parent_id, "sent": False, "reason": "no history"}

    today = next((row for row in rows if row.get("date") == date), None)
    if not today:
        return {"parent_id": parent_id, "sent": False, "reason": "no data today"}
    level = today.get("level", "green")
    flags = today.get("flags", [])
    days = [summary_input(row) for row in rows]

    parent_memory = memory.get_parent_memory(parent_id)

    today_data = summary_input(today)
    open_followup = today.get("open_followup")
    typical_topics = parent_memory.recent_topics
    weather = today.get("weather")
    memory.update_parent_memory(parent_memory, today_data, open_followup, typical_topics, weather, level, flags)
    memory.put_parent_memory(parent_memory, parent_id)

    fallback = i18n.render_summary_fallback(parent, level, flags)
    text = write_summary(parent, date, level, flags, days, fallback)

    channels = notify.notify(
        parent.get("family_id", "fam1"),
        level,
        text,
        parent=parent,
        dry_run=dry_run,
        store_alert=False,  # a summary is not an alert
        email=False,  # summaries stay in the normal family channel, not the alert inbox
        buttons=False,
    )
    return {
        "parent_id": parent_id,
        "date": date,
        "level": level,
        "sent": bool(channels) or dry_run,
        "channels": channels,
        "text": text,
    }


def lambda_handler(event, context):  # pragma: no cover - AWS entry point
    dry_run = bool(os.environ.get("DRY_RUN")) or bool((event or {}).get("dry_run"))
    date = (event or {}).get("date")

    if (event or {}).get("parent_id"):
        parent = db.get_parent(event["parent_id"])
        parents = [parent] if parent and not parent.get("paused") else []
    else:
        parents = [parent for parent in db.all_parents() if not parent.get("paused")]

    results = []
    for parent in parents:
        try:
            results.append(summarize_parent(parent, date, dry_run=dry_run))
        except Exception:
            logger.exception("summary failed for %s", parent.get("parent_id"))
            results.append({"parent_id": parent.get("parent_id"), "sent": False})
    return {"summaries": results}
