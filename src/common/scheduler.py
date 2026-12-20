from __future__ import annotations

import json
import logging
import os

from src.common import db

logger = logging.getLogger(__name__)

DAY_TOKENS = {
    "mon": "MON",
    "monday": "MON",
    "tue": "TUE",
    "tues": "TUE",
    "tuesday": "TUE",
    "wed": "WED",
    "wednesday": "WED",
    "thu": "THU",
    "thur": "THU",
    "thurs": "THU",
    "thursday": "THU",
    "fri": "FRI",
    "friday": "FRI",
    "sat": "SAT",
    "saturday": "SAT",
    "sun": "SUN",
    "sunday": "SUN",
}


def schedule_name(parent_id: str) -> str:
    return f"sth-checkin-{parent_id}"


def time_expression(checkin_time: str) -> str:
    try:
        hour_text, minute_text = str(checkin_time).strip().split(":")
        hour, minute = int(hour_text), int(minute_text)
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError
    except (TypeError, ValueError):
        hour, minute = 7, 30
    return f"cron({minute} {hour} * * ? *)"


def day_expression(days: str, checkin_time: str = "07:30") -> str:
    expr = time_expression(checkin_time).strip("cron()").split()
    minute, hour = expr[0], expr[1]
    base = f"cron({minute} {hour} "
    text = str(days or "Every day").strip().lower().replace("–", "-")
    if not text or "every" in text:
        return base + "* * ? *)"
    if "weekday" in text:
        return base + "* * MON-FRI *)"
    tokens = [part.strip() for part in text.replace("/", ",").split(",") if part.strip()]
    if len(tokens) > 1:
        mapped = []
        for token in tokens:
            key = "".join(ch for ch in token if ch.isalpha())
            day = DAY_TOKENS.get(key)
            if day and day not in mapped:
                mapped.append(day)
        if mapped:
            return base + "* * " + ",".join(mapped) + " *)"
    if "mon" in text and "sat" in text and "sun" not in text:
        return base + "* * MON-SAT *)"
    if "mon" in text and "fri" in text and "sat" not in text and "sun" not in text:
        return base + "* * MON-FRI *)"
    return base + "* * ? *)"


def schedule_config() -> dict | None:
    if os.environ.get("STH_OFFLINE", "").lower() in ("1", "true", "yes"):
        return None
    role_arn = os.environ.get("SCHEDULER_ROLE_ARN", "")
    function_arn = os.environ.get("SEND_CHECKIN_FUNCTION_ARN", "")
    if not role_arn or not function_arn:
        return None
    return {
        "group": os.environ.get("SCHEDULE_GROUP", "sth"),
        "role_arn": role_arn,
        "function_arn": function_arn,
    }


def build_schedule(parent: dict, config: dict) -> dict:
    checkin_time = parent.get("checkin_time") or "07:30"
    return {
        "Name": schedule_name(parent["parent_id"]),
        "GroupName": config["group"],
        "Description": f"Check-in for {parent.get('display_name') or parent['parent_id']}",
        "ScheduleExpression": day_expression(parent.get("schedule_days") or "Every day", checkin_time),
        "ScheduleExpressionTimezone": parent.get("tz") or "Asia/Kolkata",
        "FlexibleTimeWindow": {"Mode": "OFF"},
        "State": "DISABLED" if parent.get("paused") else "ENABLED",
        "Target": {
            "Arn": config["function_arn"],
            "RoleArn": config["role_arn"],
            "Input": json.dumps({"parent_id": parent["parent_id"]}),
        },
    }


def client():
    import boto3

    return boto3.client("scheduler", region_name=os.environ.get("AWS_REGION"))


def sync_parent_schedule(parent: dict) -> str | None:
    config = schedule_config()
    if config is None:
        return None
    schedule = build_schedule(parent, config)
    scheduler = client()
    try:
        scheduler.get_schedule(Name=schedule["Name"], GroupName=schedule["GroupName"])
        exists = True
    except scheduler.exceptions.ResourceNotFoundException:
        exists = False
    if exists:
        scheduler.update_schedule(**schedule)
        return "updated"
    scheduler.create_schedule(**schedule)
    return "created"


def delete_parent_schedule(parent_id: str) -> bool:
    config = schedule_config()
    if config is None:
        return False
    scheduler = client()
    try:
        scheduler.delete_schedule(Name=schedule_name(parent_id), GroupName=config["group"])
        return True
    except scheduler.exceptions.ResourceNotFoundException:
        return False


def sync_family_schedules(family_id: str) -> None:
    for parent in db.parents_for_family(family_id):
        try:
            sync_parent_schedule(parent)
        except Exception:
            logger.exception("could not sync schedule for %s", parent.get("parent_id"))
