"""dashboard_api: GET /dashboard?family=fam1&k=<token>

One read-only JSON document for the Amplify page: parent, today, seven days,
ten recent alerts. A random per-family token in ``family_contacts`` is the only
auth; no Cognito for a hackathon. Returns 403 on a mismatch.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from src.common import db, timeutil, weather

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

MOCK_PATH = Path(__file__).resolve().parents[2] / "web" / "src" / "mock" / "dashboard.json"

CORS_HEADERS = {
    "Access-Control-Allow-Headers": "content-type",
    "Access-Control-Allow-Methods": "GET,OPTIONS",
    "Cache-Control": "max-age=15",
    "Content-Type": "application/json",
}
_origin = os.environ.get("CORS_ORIGIN", "").strip()
if _origin:
    CORS_HEADERS["Access-Control-Allow-Origin"] = _origin
    CORS_HEADERS["Access-Control-Allow-Credentials"] = "true"


def _response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": CORS_HEADERS,
        "body": json.dumps(body, ensure_ascii=False, default=str),
    }


def _authorised(family_id: str, token: str | None) -> bool:
    if not token:
        return False
    try:
        contacts = db.list_contacts(family_id)
    except Exception:
        logger.exception("could not check dashboard token")
        return False
    return any(contact.get("dash_token") == token for contact in contacts)


def _day(row: dict) -> dict:
    extraction = row.get("extraction") or {}
    summary = extraction.get("one_line_summary") or _fallback_summary(extraction, row)
    summary = weather.summary_with_weather(summary, row.get("weather"))
    return {
        "date": row.get("date"),
        "status": row.get("status", "sent"),
        "level": row.get("level", "green"),
        "flags": row.get("flags", []),
        "mood": extraction.get("mood", "not_clear"),
        "symptoms": [
            {
                "kind": item.get("kind"),
                "stated_directly": item.get("stated_directly", True),
            }
            for item in extraction.get("symptoms", [])
        ],
        "meds_taken": extraction.get("meds_taken", "not_mentioned"),
        "evidence": row.get("evidence", []),
        "summary": summary,
        "weather": row.get("weather") or {},
        "seeded": bool(row.get("seeded")),
    }


def _fallback_summary(extraction: dict, row: dict) -> str:
    if row.get("status") != "replied" and not extraction:
        return ""
    parts: list[str] = []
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
        str(item.get("kind") or "").replace("_", " ")
        for item in extraction.get("symptoms", [])
        if item.get("kind")
    ]
    if symptoms:
        parts.append("mentioned " + ", ".join(symptoms))
    if not parts:
        return ""
    text = ", ".join(parts) + "."
    return text[0].upper() + text[1:]


def build_payload(family_id: str) -> dict:
    parents = sorted(
        db.parents_for_family(family_id),
        key=lambda item: (not item.get("primary"), item.get("parent_id", "")),
    )
    if not parents:
        return {
            "parent": {"name": "Papa", "city": ""},
            "today": {},
            "days": [],
            "alerts": [],
            "members": [],
            "member_days": {},
        }

    parent = parents[0]
    member_days = {}
    for item in parents:
        parent_id = item.get("parent_id") or ""
        rows = db.recent_checkins(parent_id, 7) if parent_id else []
        member_days[parent_id] = [_day(row) for row in rows]
    days = member_days.get(parent.get("parent_id") or "", [])
    today_date = timeutil.today_ist()
    today = next((day for day in days if day.get("date") == today_date), {})
    members = [
        {
            "id": item.get("parent_id") or f"member_{index + 1}",
            "name": item.get("display_name") or item.get("name") or "Parent",
            "call": item.get("display_name") or item.get("name") or "Parent",
            "time": item.get("checkin_time") or "07:30",
            "days": item.get("schedule_days") or "Every day",
            "city": item.get("city") or "",
            "primary": index == 0,
        }
        for index, item in enumerate(parents)
    ]
    return {
        "parent": {
            "name": parent.get("display_name") or parent.get("name") or "Papa",
            "city": parent.get("city", ""),
        },
        "members": members,
        "member_days": member_days,
        "today": {
            "level": today.get("level", "green"),
            "summary": today.get("summary", ""),
            "date": today.get("date"),
        },
        "days": days,
        "alerts": db.recent_alerts(family_id, 10),
        "seeded_days": sum(1 for day in days if day["seeded"]),
    }


def _mock_payload() -> dict:
    try:
        return json.loads(MOCK_PATH.read_text())
    except Exception:
        logger.exception("could not read mock dashboard")
        return {"parent": {"name": "Papa", "city": "Belagavi"}, "today": {}, "days": [], "alerts": []}


def lambda_handler(event, context):  # pragma: no cover - AWS entry point
    request = event.get("requestContext", {}).get("http", {})
    method = request.get("method", "GET")
    if method == "OPTIONS":
        return _response(200, {})

    params = event.get("queryStringParameters") or {}
    family_id = params.get("family") or os.environ.get("DEMO_FAMILY_ID", "fam1")
    token = params.get("k")

    offline = os.environ.get("STH_OFFLINE", "").lower() in ("1", "true", "yes")
    if offline:
        return _response(200, _mock_payload())

    if not _authorised(family_id, token):
        return _response(403, {"error": "forbidden"})

    try:
        return _response(200, build_payload(family_id))
    except Exception:
        logger.exception("dashboard query failed for %s", family_id)
        return _response(500, {"error": "dashboard unavailable"})


if __name__ == "__main__":  # pragma: no cover - local preview
    print(json.dumps(_mock_payload(), indent=2, ensure_ascii=False))
