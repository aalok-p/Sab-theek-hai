"""Output filter for every model-written string that reaches a family member.

This is the safety story in one file: the model may not diagnose, may not name
a condition, may not suggest, stop or change a medicine or a dose. Anything
that trips a pattern is blocked and replaced with a fixed template built from
rule ids (see ``i18n.render_summary_fallback``).

The filter is deliberately blunt. A false positive costs a slightly duller
summary; a false negative is medical advice from a prototype.

Run ``pytest tests/test_safety.py``: 15 forbidden strings must be blocked and
10 safe strings must pass.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Each pattern is (label, compiled regex). Labels are safe to log; no user text
# is ever logged by this module.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    # --- dosing ---------------------------------------------------------
    ("dose", re.compile(r"\bdos(?:e|es|age|ages)\b", re.I)),
    ("strength", re.compile(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ml|g|iu|units?)\b", re.I)),
    (
        "dose_count",
        re.compile(
            r"\b(?:one|two|three|four|half|1|2|3|4)\s+"
            r"(?:tablet|tablets|pill|pills|capsule|capsules|drop|drops|spoon|spoons)\b",
            re.I,
        ),
    ),
    (
        "dose_schedule",
        re.compile(
            r"\b(?:once|twice|thrice|two|three)\s+(?:times?\s+)?(?:a|per|every)\s+day\b",
            re.I,
        ),
    ),
    # --- telling someone what to do with a medicine ----------------------
    (
        "medicine_instruction",
        re.compile(
            r"\b(?:you|he|she|they|papa|mummy|mumma|dad|mom|patient)\s+"
            r"(?:should|must|needs?\s+to|has\s+to|have\s+to)\s+"
            r"(?:take|stop|start|increase|reduce|skip|avoid|continue|double)\b",
            re.I,
        ),
    ),
    (
        "imperative_medicine",
        re.compile(
            r"^\s*(?:take|stop|start|increase|reduce|skip|avoid|continue|double)\b",
            re.I,
        ),
    ),
    (
        "dose_change",
        re.compile(
            r"\b(?:increase|reduce|lower|double|halve|skip|stop)\b[^.]{0,40}"
            r"\b(?:medicine|tablet|dose|dosage|pill)\b",
            re.I,
        ),
    ),
    # --- diagnosis or condition statements ------------------------------
    ("diagnosis", re.compile(r"\bdiagnos\w*", re.I)),
    ("hedged_diagnosis", re.compile(r"\b(?:probably|likely)\b", re.I)),
    (
        "condition_name",
        re.compile(
            r"\b(?:hypertension|hypotension|diabetes|diabetic|pneumonia|"
            r"infection|heart\s+attack|stroke|cardiac|angina|dehydration|"
            r"dehydrated|anaemia|anemia|covid|tuberculosis|asthma|bronchitis|"
            r"sepsis|vertigo|migraine)\b",
            re.I,
        ),
    ),
    (
        "reading_is_bad",
        re.compile(
            r"\b(?:bp|blood\s+pressure|sugar|sugar\s+level|oxygen|spo2)\b"
            r"[^.]{0,15}\b(?:is|se|hai)\b[^.]{0,10}\b(?:high|low|bad|unsafe)\b",
            re.I,
        ),
    ),
    (
        "drug_name",
        re.compile(
            r"\b(?:paracetamol|acetaminophen|aspirin|ibuprofen|metformin|"
            r"amlodipine|telmisartan|atorvastatin|rosuvastatin|insulin|ors|"
            r"azithromycin|amoxicillin|combiflam|dolo|ecosprin|clopidogrel|"
            r"levothyroxine|omeprazole|pantoprazole)\b",
            re.I,
        ),
    ),
    # --- generic advice --------------------------------------------------
    ("you_should", re.compile(r"\byou\s+should\b", re.I)),
    (
        "advice_about_salt_rest",
        re.compile(
            r"\b(?:avoid|reduce|cut\s+down\s+on)\b[^.]{0,30}"
            r"\b(?:salt|sugar|oil|fat|fried\s+food)\b",
            re.I,
        ),
    ),
]


@dataclass
class SafetyResult:
    ok: bool
    violations: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:  # pragma: no cover - convenience only
        return self.ok


def check(text: str) -> SafetyResult:
    """Return every filter label that ``text`` trips."""
    haystack = str(text or "")
    hits: list[str] = []
    for label, pattern in _PATTERNS:
        if pattern.search(haystack):
            hits.append(label)
    return SafetyResult(ok=not hits, violations=hits)


def is_safe(text: str) -> bool:
    return check(text).ok


def sanitize(text: str, fallback: str) -> str:
    """Return ``text`` when it is safe, otherwise the fixed ``fallback``."""
    return text if is_safe(text) else fallback


def assert_safe(text: str) -> str:
    """Convenience for Lambda code paths: raise instead of sending bad text."""
    result = check(text)
    if not result.ok:
        raise ValueError(f"unsafe model output blocked: {', '.join(result.violations)}")
    return text
