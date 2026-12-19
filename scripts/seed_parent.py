#!/usr/bin/env python3
"""Create one parent and their family contacts.

    python scripts/seed_parent.py --parent-id papa --family-id fam1 \
        --name Papa --city Belagavi --lat 15.85 --lon 74.50 \
        --invite-code k8x2p1 --child-chat 123456789 --dash-token demo-token

The child should then press Start on https://t.me/<bot>?start=child_<invite_code>
so their own chat id is stored by the webhook. A neighbour is optional and only
messaged on a red escalation.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def checkin_schedule_expression(checkin_time: str) -> str:
    """'07:30' -> 'cron(30 7 * * ? *)' (every day, including Sunday)."""
    try:
        hour_text, minute_text = str(checkin_time).strip().split(":")
        hour, minute = int(hour_text), int(minute_text)
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError
    except (TypeError, ValueError):
        hour, minute = 7, 30
    return f"cron({minute} {hour} * * ? *)"


def schedule_name(parent_id: str) -> str:
    return f"sth-checkin-{parent_id}"


def build_schedule(parent: dict, role_arn: str, function_arn: str, group: str) -> dict:
    return {
        "Name": schedule_name(parent["parent_id"]),
        "GroupName": group,
        "Description": f"Morning check-in for {parent['display_name']} (Asia/Kolkata)",
        "ScheduleExpression": checkin_schedule_expression(
            parent.get("checkin_time", "07:30")
        ),
        "ScheduleExpressionTimezone": parent.get("tz") or "Asia/Kolkata",
        "FlexibleTimeWindow": {"Mode": "OFF"},
        "State": "ENABLED",
        "Target": {
            "Arn": function_arn,
            "RoleArn": role_arn,
            "Input": json.dumps({"parent_id": parent["parent_id"]}),
        },
    }


def upsert_schedule(schedule: dict) -> None:
    """Create one EventBridge Scheduler schedule per parent, or update it."""
    import boto3

    client = boto3.client("scheduler", region_name=os.environ.get("AWS_REGION"))
    name = schedule["Name"]
    group = schedule["GroupName"]
    try:
        client.get_schedule(Name=name, GroupName=group)
        exists = True
    except client.exceptions.ResourceNotFoundException:
        exists = False
    if exists:
        client.update_schedule(**schedule)
    else:
        client.create_schedule(**schedule)


def build_parent(args) -> dict:
    return {
        "parent_id": args.parent_id,
        "family_id": args.family_id,
        "display_name": args.name,
        "name": args.name,
        "tg_chat_id": args.parent_chat,
        "language": args.language,
        "tz": "Asia/Kolkata",
        "checkin_time": args.checkin_time,
        "city": args.city,
        "lat": args.lat,
        "lon": args.lon,
        "meds": [{"name": "BP tablet", "time": "morning"}],
        "invite_code": args.invite_code,
        "consent_at": None,
        "paused": False,
    }


def build_contacts(args) -> list[dict]:
    contacts = [
        {
            "family_id": args.family_id,
            "contact_id": "child_1",
            "role": "child",
            "name": args.child_name,
            "tg_chat_id": args.child_chat,
            "email": args.child_email,
            "notify_levels": ["green", "amber", "red"],
            "opted_in": True,
            "dash_token": args.dash_token,
        }
    ]
    if args.neighbour_chat:
        contacts.append(
            {
                "family_id": args.family_id,
                "contact_id": "neighbour_1",
                "role": "neighbour",
                "name": "Neighbour",
                "tg_chat_id": args.neighbour_chat,
                "email": None,
                "notify_levels": ["red"],
                "opted_in": True,
            }
        )
    return contacts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent-id", default="papa")
    parser.add_argument("--family-id", default="fam1")
    parser.add_argument("--name", default="Papa")
    parser.add_argument("--city", default="Belagavi")
    parser.add_argument("--lat", type=float, default=15.85)
    parser.add_argument("--lon", type=float, default=74.50)
    parser.add_argument("--language", default="hi-IN")
    parser.add_argument("--checkin-time", default="07:30")
    parser.add_argument("--invite-code", default="k8x2p1")
    parser.add_argument("--parent-chat", default=None)
    parser.add_argument("--child-name", default="Divya")
    parser.add_argument("--child-chat", default=None)
    parser.add_argument("--child-email", default=None)
    parser.add_argument("--neighbour-chat", default=None)
    parser.add_argument(
        "--dash-token",
        default=uuid.uuid4().hex,
        help="secret token for /dashboard?family=<id>&k=<token>",
    )
    parser.add_argument(
        "--create-schedule",
        action="store_true",
        help="also create/update the parent's EventBridge Scheduler 07:30 IST schedule",
    )
    parser.add_argument(
        "--schedule-group",
        default=os.environ.get("SCHEDULE_GROUP", "sth"),
    )
    parser.add_argument(
        "--schedule-role-arn",
        default=os.environ.get("SCHEDULER_ROLE_ARN", ""),
    )
    parser.add_argument(
        "--send-checkin-arn",
        default=os.environ.get("SEND_CHECKIN_FUNCTION_ARN", ""),
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    parent = build_parent(args)
    contacts = build_contacts(args)
    schedule = None
    if args.create_schedule:
        schedule = build_schedule(
            parent, args.schedule_role_arn, args.send_checkin_arn, args.schedule_group
        )

    if args.dry_run:
        payload = {"parent": parent, "contacts": contacts}
        if schedule:
            payload["schedule"] = schedule
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    from src.common import db

    db.put_parent(parent)
    for contact in contacts:
        db.put_contact(contact)
    print(f"seeded parent {parent['parent_id']} in family {parent['family_id']}")
    print(f"invite link: https://t.me/<your-bot>?start={parent['invite_code']}")
    print(f"child link:  https://t.me/<your-bot>?start=child_{parent['invite_code']}")
    print(f"dash token:  {args.dash_token}")

    if args.create_schedule:
        if not args.schedule_role_arn or not args.send_checkin_arn:
            print(
                "schedule NOT created: pass --schedule-role-arn and --send-checkin-arn "
                "(or export SCHEDULER_ROLE_ARN and SEND_CHECKIN_FUNCTION_ARN; see stack Outputs)",
                file=sys.stderr,
            )
            return 2
        upsert_schedule(schedule)
        print(
            f"schedule:    {schedule['Name']} in group {schedule['GroupName']} "
            f"({schedule['ScheduleExpression']} {schedule['ScheduleExpressionTimezone']})"
        )
        print(
            "check with:  aws scheduler get-schedule --name "
            f"{schedule['Name']} --group-name {schedule['GroupName']}"
        )
    else:
        print(
            "schedule:    not created; re-run with --create-schedule "
            "--schedule-role-arn <SchedulerRoleArn> --send-checkin-arn <SendCheckinFunctionArn>"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
