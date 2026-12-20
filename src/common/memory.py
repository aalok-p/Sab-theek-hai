from __future__ import annotations

import json
import logging
from typing import Any

from src.common import db
from src.common.models import ParentMemory

logger = logging.getLogger(__name__)


def get_parent_memory(parent_id: str) -> ParentMemory:
    parent = db.get_parent(parent_id)
    if not parent or not parent.get("memory"):
        return ParentMemory()
    try:
        data = json.loads(parent["memory"])
        return ParentMemory.model_validate(data)
    except Exception as exc:
        logger.warning("Failed to parse parent memory: %s", exc)
        return ParentMemory()


def put_parent_memory(memory: ParentMemory, parent_id: str) -> None:
    parent = db.get_parent(parent_id)
    if not parent:
        logger.warning("Parent %s not found, cannot store memory", parent_id)
        return
    parent["memory"] = memory.model_dump_json()
    db.put_parent(parent)


def update_parent_memory(
    memory: ParentMemory,
    yesterday_data: dict[str, Any],
    open_follow_up: str,
    typical_topics: list[str],
    weather: dict[str, Any],
    level: str,
    flags: list[str],
) -> None:
    for symptom in yesterday_data.get("symptoms", []):
        if symptom not in memory.recurring_symptoms:
            memory.recurring_symptoms.append(symptom)

    if yesterday_data.get("missed_meds"):
        if not memory.medicine_adherence or memory.medicine_adherence == "not_mentioned":
            memory.medicine_adherence = "declining"
    elif memory.medicine_adherence == "declining":
        memory.medicine_adherence = "improving"

    if open_follow_up and open_follow_up != "none":
        if open_follow_up not in memory.open_questions:
            memory.open_questions.append(open_follow_up)

    for topic in typical_topics:
        if topic not in memory.recent_topics:
            if len(memory.recent_topics) >= 5:
                memory.recent_topics = memory.recent_topics[1:]
            memory.recent_topics.append(topic)

    if level == "red" and "red_co_risk" in flags:
        memory.voice_note_preference = "avoid_mornings"
