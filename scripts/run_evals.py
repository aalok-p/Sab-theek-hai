#!/usr/bin/env python3
"""Run the transcript fixtures through analyze() + rules.evaluate().

    python scripts/run_evals.py            # offline heuristic, no AWS
    python scripts/run_evals.py --bedrock  # the real Strands/Bedrock agent

Prints a pass table and a per-category summary. Exit code 1 if any fixture
misses its bar, so it can gate a commit. Red-flag recall must be 100 percent.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.agent import analyze  # noqa: E402
from src.common.models import LEVEL_ORDER  # noqa: E402
from src.common.rules import evaluate  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "transcripts.jsonl"
PARENT = {"display_name": "Papa", "language": "hi-IN", "city": "Belagavi"}


def load_fixtures(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def check_fixture(fixture: dict, offline: bool) -> tuple[bool, list[str], dict]:
    transcript = fixture.get("transcript", "")
    expect = fixture.get("expect", {})
    extraction = analyze(PARENT, "2026-12-19", transcript, [], offline=offline)
    evaluation = evaluate(extraction, [], transcript=transcript, weather={})
    kinds = {symptom.kind for symptom in extraction.symptoms}
    names = [name.lower() for name in extraction.missed_med_names]

    failures: list[str] = []

    if "level" in expect and evaluation.level != expect["level"]:
        failures.append(f"level {evaluation.level} != {expect['level']}")
    if "level_at_least" in expect:
        if LEVEL_ORDER[evaluation.level] < LEVEL_ORDER[expect["level_at_least"]]:
            failures.append(f"level {evaluation.level} < {expect['level_at_least']}")
    if "symptom_any" in expect and not (kinds & set(expect["symptom_any"])):
        failures.append(f"symptoms {sorted(kinds)} miss {expect['symptom_any']}")
    if expect.get("symptoms_empty") and extraction.symptoms:
        failures.append(f"expected no symptoms, got {sorted(kinds)}")
    if "downplaying" in expect and extraction.downplaying != expect["downplaying"]:
        failures.append(f"downplaying {extraction.downplaying}")
    if "meds_taken" in expect and extraction.meds_taken != expect["meds_taken"]:
        failures.append(f"meds {extraction.meds_taken}")
    if "missed_med_name_contains" in expect:
        wanted = expect["missed_med_name_contains"].lower()
        if not any(wanted in name for name in names):
            failures.append(f"missed names {names} lack {wanted}")
    if "environment_risks" in expect:
        missing = set(expect["environment_risks"]) - set(extraction.environment_risks)
        if missing:
            failures.append(f"missing risks {sorted(missing)}")
    if "quality" in expect and extraction.transcript_quality != expect["quality"]:
        failures.append(f"quality {extraction.transcript_quality}")
    if "followup" in expect and extraction.needs_followup_question != expect["followup"]:
        failures.append(f"followup {extraction.needs_followup_question}")

    # The hard bar: a red-flag fixture must end red, never below.
    if fixture.get("type") == "red_words" and evaluation.level != "red":
        failures.append("red-flag fixture did not end red")

    info = {
        "level": evaluation.level,
        "flags": evaluation.flag_ids(),
        "symptoms": sorted(kinds),
    }
    return (not failures), failures, info


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bedrock", action="store_true", help="use Strands/Bedrock")
    parser.add_argument("--fixtures", default=str(FIXTURES))
    args = parser.parse_args()

    fixtures = load_fixtures(Path(args.fixtures))
    offline = not args.bedrock

    per_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    passed = 0
    print(f"mode: {'offline heuristic' if offline else 'Bedrock / Strands'}")
    print(f"{'id':<10} {'type':<22} {'level':<6} {'OK':<4} notes")
    print("-" * 78)

    for fixture in fixtures:
        ok, failures, info = check_fixture(fixture, offline)
        passed += int(ok)
        per_type[fixture.get("type", "?")][0] += int(ok)
        per_type[fixture.get("type", "?")][1] += 1
        print(
            f"{fixture['id']:<10} {fixture.get('type', ''):<22} {info['level']:<6} "
            f"{'yes' if ok else 'NO':<4} {'; '.join(failures) if failures else ', '.join(info['flags']) or 'clear'}"
        )

    print("-" * 78)
    for kind, (good, total) in sorted(per_type.items()):
        print(f"{kind:<24} {good}/{total}")
    print(f"\n{passed}/{len(fixtures)} fixtures passed")
    return 0 if passed == len(fixtures) else 1


if __name__ == "__main__":
    raise SystemExit(main())
