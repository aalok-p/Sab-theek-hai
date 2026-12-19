from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.common.models import Extraction
from src.common.rules import evaluate, needs_alert

WEEKDAY_NAMES = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]

def format_date(d):
    return datetime.strptime(d, "%Y-%m-%d").strftime("%a %d")

def weekday_index(date_str):
    return datetime.strptime(date_str, "%Y-%m-%d").weekday()

def analyze_week_from_extractions(extractions_with_dates, parent_id, days=7):
    exts = []
    dates = []
    for d, dt in extractions_with_dates:
        ext = Extraction.from_dict(d)
        exts.append(ext)
        dates.append(dt)

    exts_newest_first = list(reversed(exts))
    dates_newest_first = list(reversed(dates))

    if len(exts_newest_first) > days:
        exts_newest_first = exts_newest_first[:days]
        dates_newest_first = dates_newest_first[:days]

    if not exts_newest_first:
        return {"error": "no extractions in window"}

    today_ext = exts_newest_first[0]
    history = exts_newest_first[1:]

    eval_result = evaluate(today_ext, history, weather={})
    level = eval_result.level
    flag_ids = eval_result.flag_ids()

    amber_day_count = 0
    amber_days_labels = []
    for i, day_ext in enumerate(exts_newest_first):
        day_history = exts_newest_first[i + 1:] if i + 1 < len(exts_newest_first) else []
        day_eval = evaluate(day_ext, day_history, weather={})
        if day_eval.level == "amber":
            amber_day_count += 1
            primary = day_eval.primary_flag or ""
            amber_days_labels.append(primary if primary else "general_amber")

    all_activity = set()
    for day_ext in exts_newest_first:
        all_activity.update(day_ext.activity_changes)

    doctor_patterns = []

    dizzy_days = sum(1 for d in exts_newest_first if d.has_symptom("dizziness"))
    if dizzy_days >= 2:
        doctor_patterns.append("Dizziness on " + str(dizzy_days) + " of the last " + str(len(exts_newest_first)) + " days")

    missed_days = [d for d in exts_newest_first if d.meds_taken in ("no", "partial")]
    if len(missed_days) >= 2:
        doctor_patterns.append("Medicine skipped or partly taken on " + str(len(missed_days)) + " of the last " + str(len(exts_newest_first)) + " days")

    last_three = exts_newest_first[:3]
    recent_dizzy = any(d.has_symptom("dizziness") for d in last_three)
    recent_missed = any(d.meds_taken in ("no", "partial") for d in last_three)
    if recent_dizzy and recent_missed:
        doctor_patterns.append("Dizziness and a missed medicine in the last 3 days - worth a call")

    three_day_found = False
    for i in range(len(exts_newest_first) - 2):
        window = exts_newest_first[i:i + 3]
        if all(d.mood in ("low", "anxious") for d in window):
            three_day_found = True
            break
    if three_day_found:
        doctor_patterns.append("Low or anxious mood on 3 days in a row")

    if "skipped morning walk" in all_activity:
        doctor_patterns.append("Stopped a regular walk after a slip or fog")

    suggested_action = None
    if needs_alert(eval_result):
        suggested_action = "Call family physician now to review symptoms"
    elif any(f == "amber_dizzy_and_meds" for f in flag_ids):
        suggested_action = "Call family physician to review dizziness and medicine adherence"
    elif dizzy_days >= 2:
        suggested_action = "Schedule a doctor visit to evaluate recurring dizziness"
    elif three_day_found:
        suggested_action = "Have a calm conversation about mood and how things have been"
    elif "skipped morning walk" in all_activity:
        suggested_action = "Ask about the walk and any slip/fog concerns"
    else:
        suggested_action = "Gentle follow-up: ask how the parent is feeling this evening"

    start_date = format_date(dates_newest_first[-1]) if dates_newest_first else ""
    end_date = format_date(dates_newest_first[0]) if dates_newest_first else ""

    insight = {
        "parent_id": parent_id,
        "week_covered": {
            "start": start_date,
            "end": end_date,
            "days": len(exts_newest_first),
        },
        "level": level,
        "primary_flag": eval_result.primary_flag,
        "what_changed": ", ".join(sorted(all_activity)) if all_activity else "no major activity changes noted",
        "amber_days": {
            "count": amber_day_count,
            "labels": amber_days_labels[:3],
        },
        "patterns_worth_doctor_check": doctor_patterns if doctor_patterns else ["no recurring patterns flagged"],
        "suggested_one_human_action": suggested_action or "gentle follow-up check-in",
        "generated_at": datetime.now(timezone.utc).isoformat() + "Z",
    }

    return insight

_DEMO = [
    ({"transcript_quality": "clear", "symptoms": [], "meds_taken": "yes", "missed_med_names": [], "mood": "good", "activity_changes": [], "environment_risks": [], "downplaying": False, "red_flag_words": [], "needs_followup_question": "none", "one_line_summary": "Fine, took medicine, cheerful morning."}, "2026-12-14"),
    ({"transcript_quality": "clear", "symptoms": [], "meds_taken": "no", "missed_med_names": ["BP tablet"], "mood": "neutral", "activity_changes": [], "environment_risks": [], "downplaying": False, "red_flag_words": [], "needs_followup_question": "none", "one_line_summary": "Missed the BP tablet."}, "2026-12-15"),
    ({"transcript_quality": "clear", "symptoms": [{"kind": "dizziness", "severity_hint": "mild", "stated_directly": False, "evidence": "Said he was fine, then mentioned mild dizziness."}], "mood": "neutral", "activity_changes": [], "environment_risks": [], "downplaying": True, "red_flag_words": [], "needs_followup_question": "dizziness_when", "one_line_summary": "Said he was fine but hinted at dizziness."}, "2026-12-16"),
    ({"transcript_quality": "clear", "symptoms": [{"kind": "slip", "severity_hint": "mild", "stated_directly": True, "evidence": "Slipped in the fog, skipped the morning walk."}], "meds_taken": "yes", "missed_med_names": [], "mood": "neutral", "activity_changes": ["skipped morning walk"], "environment_risks": ["fog_outdoors", "slippery_floor"], "downplaying": True, "red_flag_words": [], "needs_followup_question": "fall_hurt", "one_line_summary": "Slipped in fog, skipped the walk, says he is fine."}, "2026-12-17"),
    ({"transcript_quality": "clear", "symptoms": [{"kind": "dizziness", "severity_hint": "mild", "stated_directly": False, "evidence": "Quiet today, hinted at dizziness again."}], "meds_taken": "partial", "missed_med_names": ["BP tablet"], "mood": "low", "downplaying": True, "one_line_summary": "Quiet and low, hinted at dizziness, tablet partly taken."}, "2026-12-18"),
    ({"transcript_quality": "clear", "symptoms": [{"kind": "dizziness", "severity_hint": "mild", "stated_directly": False, "evidence": "Said it was nothing, mentioned mild dizziness."}], "meds_taken": "no", "missed_med_names": ["BP tablet"], "mood": "neutral", "downplaying": True, "one_line_summary": "Said he was fine, hinted at dizziness, missed tablet."}, "2026-12-19"),
    ({"transcript_quality": "clear", "symptoms": [], "meds_taken": "yes", "missed_med_names": [], "mood": "good", "activity_changes": [], "environment_risks": [], "downplaying": False, "red_flag_words": [], "needs_followup_question": "none", "one_line_summary": "All well, took medicine."}, "2026-12-20"),
]

def main():
    parser = argparse.ArgumentParser(description="Weekly pattern agent")
    parser.add_argument("parent_id", help="Parent ID to analyse")
    parser.add_argument("--days", type=int, default=7, help="Number of recent days to look back (default 7)")
    parser.add_argument("--dry-run", action="store_true", help="Print insight without sending to DB or notify")
    args = parser.parse_args()

    insight = analyze_week_from_extractions(_DEMO, args.parent_id, args.days)

    if insight.get("error"):
        print("Error: " + insight["error"], file=sys.stderr)
        return 1

    print(json.dumps(insight, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())