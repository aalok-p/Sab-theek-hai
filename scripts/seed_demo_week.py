#!/usr/bin/env python3
"""Seed the demo week: Mon 14 to Fri 18 December 2026 (build plan section 13).

The story arc:
    Mon  fine
    Tue  missed the BP tablet
    Wed  mild dizziness, hinted not stated
    Thu  fog, slipped, stopped the morning walk
    Fri  quiet, low mood, missed tablet, hinted dizziness again

Every seeded row is labelled ``seeded: true`` so the dashboard and the video can
say honestly which days are illustration and which day is live.

    python scripts/seed_demo_week.py --dry-run      # print rows, no AWS
    python scripts/seed_demo_week.py                # write to DynamoDB
    python scripts/seed_demo_week.py --write-mock   # rewrite web mock JSON
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.common.models import Extraction, Symptom  # noqa: E402
from src.common.rules import evaluate, evidence_lines  # noqa: E402

PARENT = {
    "parent_id": "papa",
    "family_id": "fam1",
    "display_name": "Papa",
    "name": "Papa",
    "city": "Belagavi",
}
MOCK_PATH = ROOT / "web" / "src" / "mock" / "dashboard.json"

WEATHER = {
    "2026-12-13": {"temp_c": 21.0, "temp_min_c": 14.0, "summary": "clear", "fog": False, "rain": False},
    "2026-12-14": {"temp_c": 22.0, "temp_min_c": 14.5, "summary": "clear", "fog": False, "rain": False},
    "2026-12-15": {"temp_c": 18.0, "temp_min_c": 11.0, "summary": "cold", "fog": False, "rain": False},
    "2026-12-16": {"temp_c": 14.0, "temp_min_c": 8.0, "summary": "cold", "fog": False, "rain": False},
    "2026-12-17": {"temp_c": 9.0, "temp_min_c": 6.0, "summary": "cold, fog", "fog": True, "rain": False},
    "2026-12-18": {"temp_c": 8.0, "temp_min_c": 5.0, "summary": "cold, fog", "fog": True, "rain": False},
    "2026-12-19": {"temp_c": 9.0, "temp_min_c": 6.0, "summary": "cold, fog", "fog": True, "rain": False},
}


def _ex(**kwargs) -> Extraction:
    data = {
        "transcript_quality": "clear",
        "symptoms": [],
        "meds_taken": "yes",
        "missed_med_names": [],
        "mood": "good",
        "activity_changes": [],
        "environment_risks": [],
        "downplaying": False,
        "red_flag_words": [],
        "needs_followup_question": "none",
    }
    data.update(kwargs)
    return Extraction(**data)


STORY: list[tuple[str, Extraction, bool]] = [
    (
        "2026-12-14",
        _ex(one_line_summary="Fine, took medicine, cheerful morning."),
        True,
    ),
    (
        "2026-12-15",
        _ex(
            meds_taken="no",
            missed_med_names=["BP tablet"],
            mood="neutral",
            one_line_summary="Missed the BP tablet.",
        ),
        True,
    ),
    (
        "2026-12-16",
        _ex(
            symptoms=[
                Symptom(
                    kind="dizziness",
                    severity_hint="mild",
                    stated_directly=False,
                    evidence="Said he was fine, then mentioned mild dizziness.",
                )
            ],
            mood="neutral",
            downplaying=True,
            needs_followup_question="dizziness_when",
            one_line_summary="Said he was fine but hinted at dizziness.",
        ),
        True,
    ),
    (
        "2026-12-17",
        _ex(
            symptoms=[
                Symptom(
                    kind="slip",
                    severity_hint="mild",
                    stated_directly=True,
                    evidence="Slipped in the fog, skipped the morning walk.",
                )
            ],
            meds_taken="yes",
            mood="neutral",
            activity_changes=["skipped morning walk"],
            environment_risks=["fog_outdoors", "slippery_floor"],
            downplaying=True,
            needs_followup_question="fall_hurt",
            one_line_summary="Slipped in fog, skipped the walk, says he is fine.",
        ),
        True,
    ),
    (
        "2026-12-18",
        _ex(
            symptoms=[
                Symptom(
                    kind="dizziness",
                    severity_hint="mild",
                    stated_directly=False,
                    evidence="Quiet today, hinted at dizziness again.",
                )
            ],
            meds_taken="partial",
            missed_med_names=["BP tablet"],
            mood="low",
            downplaying=True,
            needs_followup_question="dizziness_when",
            one_line_summary="Quiet and low, hinted at dizziness, tablet partly taken.",
        ),
        True,
    ),
]

# Illustration days for the mock dashboard only. Sat 19 stands in for "today"
# while the UI is being built against mock data.
_MOCK_EXTRA = [
    (
        "2026-12-13",
        _ex(one_line_summary="Fine, took medicine."),
    ),
    (
        "2026-12-19",
        _ex(
            symptoms=[
                Symptom(
                    kind="dizziness",
                    severity_hint="mild",
                    stated_directly=False,
                    evidence="Said it was nothing, mentioned mild dizziness.",
                )
            ],
            meds_taken="no",
            missed_med_names=["BP tablet"],
            mood="neutral",
            downplaying=True,
            one_line_summary="Said he was fine, hinted at dizziness, missed tablet.",
        ),
    ),
]


def _times(day: str) -> tuple[str, str]:
    return f"{day}T07:30:00+05:30", f"{day}T08:12:00+05:30"


def build_row(day: str, extraction: Extraction, seeded: bool, history_newest_first: list[dict]) -> dict:
    weather = WEATHER.get(day, {"temp_c": 12.0, "summary": "cold"})
    evaluation = evaluate(extraction, history_newest_first, transcript="", weather=weather)
    sent_at, replied_at = _times(day)
    return {
        "parent_id": PARENT["parent_id"],
        "date": day,
        "status": "replied",
        "sent_at": sent_at,
        "replied_at": replied_at,
        "weather": weather,
        "extraction": extraction.to_dict(),
        "evidence": evidence_lines(extraction),
        "level": evaluation.level,
        "flags": evaluation.flag_ids(),
        "nudges_sent": [],
        "followup_asked": False,
        "seeded": seeded,
    }


def dashboard_day(row: dict) -> dict:
    extraction = row.get("extraction") or {}
    return {
        "date": row["date"],
        "status": row.get("status", "replied"),
        "level": row.get("level", "green"),
        "flags": row.get("flags", []),
        "mood": extraction.get("mood", "not_clear"),
        "symptoms": [
            {"kind": item.get("kind"), "stated_directly": item.get("stated_directly", True)}
            for item in extraction.get("symptoms", [])
        ],
        "meds_taken": extraction.get("meds_taken", "not_mentioned"),
        "evidence": row.get("evidence", []),
        "summary": extraction.get("one_line_summary", ""),
        "weather": row.get("weather") or {},
        "seeded": bool(row.get("seeded")),
    }


def build_seeded_rows() -> list[dict]:
    rows: list[dict] = []
    for day, extraction, seeded in STORY:
        history = [dict(row["extraction"]) for row in reversed(rows)][:7]
        rows.append(build_row(day, extraction, seeded, history))
    return rows


def build_mock_dashboard() -> dict:
    entries: list[tuple[str, Extraction, bool]] = (
        [("2026-12-13", _MOCK_EXTRA[0][1], True)]
        + STORY
        + [("2026-12-19", _MOCK_EXTRA[1][1], False)]
    )
    rows: list[dict] = []
    for day, extraction, seeded in entries:
        history = [dict(row["extraction"]) for row in reversed(rows)][:7]
        rows.append(build_row(day, extraction, seeded, history))

    days = [dashboard_day(row) for row in rows]
    today = days[-1]
    return {
        "parent": {"name": "Papa", "city": "Belagavi"},
        "today": {
            "level": today["level"],
            "summary": today["summary"],
            "date": today["date"],
        },
        "days": list(reversed(days)),
        "alerts": [
            {
                "ts": "2026-12-12T18:40:00+05:30",
                "level": "red",
                "text": "Alert: Papa mentioned chest pain and breathlessness. Please call now. If you cannot reach him, call 112 or 108.",
                "acked_by": "Divya",
                "acked_at": "2026-12-12T18:52:00+05:30",
            }
        ],
        "seeded_days": sum(1 for day in days if day["seeded"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--write-mock", action="store_true")
    args = parser.parse_args()

    rows = build_seeded_rows()
    if args.write_mock:
        mock = build_mock_dashboard()
        MOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
        MOCK_PATH.write_text(json.dumps(mock, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {MOCK_PATH}")

    if args.dry_run:
        for row in rows:
            print(
                row["date"],
                row["level"],
                ",".join(row["flags"]) or "clear",
                row["extraction"]["one_line_summary"],
            )
        return 0

    from src.common import db

    for row in rows:
        db.put_checkin(row)
    print(f"seeded {len(rows)} days for {PARENT['parent_id']} (Mon 14 - Fri 18 Dec 2026)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
