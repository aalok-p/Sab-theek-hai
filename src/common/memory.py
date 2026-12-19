from __future__ import annotations

import json
import logging
from typing import Any, Dict, List
from pydantic import BaseModel, ConfigDict, Field
from src.common.models import ParentMemory
logger = logging.getLogger(__name__)

def getParentMemory(parentId: str) -> ParentMemory:
    from src.common.db import getParent, putParent

    parent = getParent(parentId)
    if not parent:
        return ParentMemory()

    memoryData = parent.get("memory")
    if memoryData:
        try:
            import json
            data = json.loads(memoryData)
            return ParentMemory.model_validate(data)
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse parent memory: {e}")

    return ParentMemory()

def putParentMemory(memory: ParentMemory, parentId: str) -> None:
    from src.common.db import getParent, putParent

    parent = getParent(parentId)
    if not parent:
        logger.warning(f"Parent {parentId} not found, cannot store memory")
        return

    import json
    try:
        parent["memory"] = memory.model_dumpJson()
        putParent(parent)
        logger.debug(f"Stored parent memory for {parentId}")
    except Exception as e:
        logger.error(f"Failed to store parent memory: {e}")

def updateParentMemory(
    memory: ParentMemory,
    yesterdayData: Dict[str, Any],
    openFollowUp: str,
    typicalTopics: List[str],
    weather: Dict[str, Any],
    level: str,
    flags: List[str],
) -> None:
    symptoms = yesterdayData.get("symptoms", [])
    if symptoms:
        for sym in symptoms:
            if sym not in memory.recurringSymptoms:
                memory.recurringSymptoms.append(sym)

    medsTaken = yesterdayData.get("missed_meds", [])
    if medsTaken:
        if not memory.medicineAdherence or memory.medicineAdherence == "not_mentioned":
            memory.medicineAdherence = "declining"
    elif memory.medicineAdherence == "declining":
        memory.medicineAdherence = "improving"

    if openFollowUp and openFollowUp != "none":
        if openFollowUp not in memory.openQuestions:
            memory.openQuestions.append(openFollowUp)

    if typicalTopics:
        for topic in typicalTopics:
            if topic not in memory.recentTopics:
                if len(memory.recentTopics) >= 5:
                    memory.recentTopics = memory.recentTopics[1:]
                memory.recentTopics.append(topic)

    if level == "red" and "red_co_risk" in flags:
        memory.voiceNotePreference = "avoid_mornings"

class ParentMemory(BaseModel):
    model_config = ConfigDict(extra="ignore")

    openQuestions: List[str] = Field(default_factory=list)
    recurringSymptoms: List[str] = Field(default_factory=list)
    medicineAdherence: str = "not_mentioned"
    preferredLanguage: str = "hi-IN"
    preferredTone: str = "respectful"
    recentTopics: List[str] = Field(default_factory=list)
    voiceNotePreference: str = "default"