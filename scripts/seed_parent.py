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
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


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
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    parent = build_parent(args)
    contacts = build_contacts(args)

    if args.dry_run:
        print(json.dumps({"parent": parent, "contacts": contacts}, indent=2, ensure_ascii=False))
        return 0

    from src.common import db

    db.put_parent(parent)
    for contact in contacts:
        db.put_contact(contact)
    print(f"seeded parent {parent['parent_id']} in family {parent['family_id']}")
    print(f"invite link: https://t.me/<your-bot>?start={parent['invite_code']}")
    print(f"child link:  https://t.me/<your-bot>?start=child_{parent['invite_code']}")
    print(f"dash token:  {args.dash_token}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
