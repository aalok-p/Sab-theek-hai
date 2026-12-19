#!/usr/bin/env python3
"""Simulate a parent reply with a fixed transcript.

    python scripts/simulate_reply.py --parent papa --text "thoda chakkar tha, kuch nahi"
    python scripts/simulate_reply.py --parent papa --text "seene mein dard hai" --dry-run

Without --dry-run it runs the real post-transcript path (analyze -> rules ->
DynamoDB -> alert) exactly as the SQS-triggered process_reply Lambda does, so
the demo and the eval never depend on Transcribe being fast.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.agent import analyze  # noqa: E402
from src.common.models import Extraction  # noqa: E402
from src.common.rules import evaluate  # noqa: E402


def dry_run(parent_id: str, transcript: str) -> int:
    parent = {"parent_id": parent_id, "display_name": parent_id.title(), "language": "hi-IN"}
    extraction = analyze(parent, datetime.now().strftime("%Y-%m-%d"), transcript, [], offline=True)
    evaluation = evaluate(extraction, [], transcript=transcript, weather={})
    print(
        json.dumps(
            {
                "transcript": transcript,
                "extraction": extraction.to_dict(),
                "level": evaluation.level,
                "flags": evaluation.flag_ids(),
                "primary_flag": evaluation.primary_flag,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent", default="papa")
    parser.add_argument("--text", required=True)
    parser.add_argument("--date", default=None)
    parser.add_argument("--message-id", default="sim-1")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="no AWS: run analyze + rules locally and print the result",
    )
    args = parser.parse_args()

    if args.dry_run:
        return dry_run(args.parent, args.text)

    from src.process_reply.app import handle_transcript

    result = handle_transcript(
        args.parent,
        args.date or datetime.now().strftime("%Y-%m-%d"),
        args.text,
        args.message_id,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
