"""Pydantic schemas shared by the agent, the rules engine and the dashboard.

The agent only ever fills an :class:`Extraction`. Plain code in ``rules.py``
decides the level. Keeping the schema here means the Lambda functions, the seed
script and the eval harness all validate against exactly the same shape.

Privacy: an Extraction contains short paraphrases, never the raw transcript.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SymptomKind = Literal[
    "dizziness",
    "chest_pain",
    "breathless",
    "fall",
    "slip",
    "headache",
    "joint_pain",
    "weakness",
    "cough_cold",
    "poor_sleep",
    "poor_appetite",
    "confusion",
    "speech_or_face",
    "other",
]

SeverityHint = Literal["none_stated", "mild", "moderate", "severe"]
Level = Literal["green", "amber", "red"]
FollowUp = str
EnvironmentRisk = Literal[
    "closed_room_heating", "fog_outdoors", "slippery_floor", "none"
]

LEVEL_ORDER: dict[str, int] = {"green": 0, "amber": 1, "red": 2}


def highest_level(levels: list[str]) -> Level:
    """Return the most serious level in ``levels`` (green when empty)."""
    best = "green"
    for level in levels:
        if LEVEL_ORDER.get(level, 0) > LEVEL_ORDER[best]:
            best = level
    return best  # type: ignore[return-value]


class Symptom(BaseModel):
    model_config = ConfigDict(extra="ignore")

    kind: SymptomKind
    severity_hint: SeverityHint = "none_stated"
    stated_directly: bool = True
    evidence: str = Field(default="", max_length=140)

    @field_validator("evidence", mode="before")
    @classmethod
    def _tidy_evidence(cls, value: Any) -> str:
        # one line, no stray whitespace, hard cap from the build plan
        return " ".join(str(value or "").split())[:140]


class Extraction(BaseModel):
    """The only thing the model is allowed to return."""

    model_config = ConfigDict(extra="ignore")

    transcript_quality: Literal["clear", "partial", "unclear"] = "clear"
    symptoms: list[Symptom] = Field(default_factory=list)
    meds_taken: Literal["yes", "no", "partial", "not_mentioned"] = "not_mentioned"
    missed_med_names: list[str] = Field(default_factory=list)
    mood: Literal["good", "neutral", "low", "anxious", "irritable", "not_clear"] = (
        "not_clear"
    )
    activity_changes: list[str] = Field(default_factory=list)
    environment_risks: list[EnvironmentRisk] = Field(default_factory=list)
    downplaying: bool = False
    red_flag_words: list[str] = Field(default_factory=list)
    needs_followup_question: FollowUp = "none"
    one_line_summary: str = Field(default="", max_length=120)

    @field_validator(
        "symptoms",
        "missed_med_names",
        "activity_changes",
        "environment_risks",
        "red_flag_words",
        mode="before",
    )
    @classmethod
    def _none_to_empty_list(cls, value: Any) -> Any:
        return [] if value is None else value

    @field_validator("one_line_summary", mode="before")
    @classmethod
    def _tidy_summary(cls, value: Any) -> str:
        return " ".join(str(value or "").split())[:120]

    # ---- convenience helpers used by rules.py and the seed script ----------

    def symptom_kinds(self) -> set[str]:
        return {symptom.kind for symptom in self.symptoms}

    def has_symptom(self, kind: str) -> bool:
        return kind in self.symptom_kinds()

    def symptom(self, kind: str) -> Symptom | None:
        for item in self.symptoms:
            if item.kind == kind:
                return item
        return None

    def has_risk(self, risk: str) -> bool:
        return risk in self.environment_risks

    def to_dict(self) -> dict[str, Any]:
        """JSON-safe dict (floats, plain lists) for DynamoDB and the API."""
        return self.model_dump(mode="json")

    @classmethod
    def from_dict(cls, data: dict[str, Any] | "Extraction" | None) -> "Extraction":
        if isinstance(data, Extraction):
            return data
        if not data:
            return cls.empty()
        return cls.model_validate(data)

    @classmethod
    def empty(cls, quality: Literal["clear", "partial", "unclear"] = "unclear") -> "Extraction":
        return cls(transcript_quality=quality)


class Weather(BaseModel):
    temp_c: float | None = None
    temp_min_c: float | None = None
    summary: str = ""
    fog: bool = False
    rain: bool = False


class Flag(BaseModel):
    rule_id: str
    level: Level
    message: str


class Evaluation(BaseModel):
    level: Level = "green"
    flags: list[Flag] = Field(default_factory=list)
    primary_flag: str | None = None
    backstop_hits: list[str] = Field(default_factory=list)

    def flag_ids(self) -> list[str]:
        return [flag.rule_id for flag in self.flags]

    def has(self, rule_id: str) -> bool:
        return rule_id in self.flag_ids()

    def describe(self) -> list[str]:
        """Plain-language lines for the dashboard flags strip."""
        return [flag.message for flag in self.flags]

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class CheckIn(BaseModel):
    """One row in the ``checkins`` table (partition key parent_id, sort key date)."""

    model_config = ConfigDict(extra="ignore")

    parent_id: str
    date: str
    status: Literal[
        "sent", "replied", "replied_unclear", "no_reply", "escalated"
    ] = "sent"
    sent_at: str | None = None
    replied_at: str | None = None
    weather: Weather = Field(default_factory=Weather)
    extraction: Extraction | None = None
    evidence: list[str] = Field(default_factory=list)
    level: Level = "green"
    flags: list[str] = Field(default_factory=list)
    nudges_sent: list[dict[str, Any]] = Field(default_factory=list)
    ttl: int | None = None
    followup_asked: bool = False
    seeded: bool = False

    @field_validator("flags", "evidence", "nudges_sent", "followup_asked", mode="before")
    @classmethod
    def _guard(cls, value: Any) -> Any:
        return value

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class Alert(BaseModel):
    family_id: str
    alert_id: str
    ts: str
    level: Level
    parent_id: str
    text: str
    channels_sent: list[str] = Field(default_factory=list)
    acked_by: str | None = None
    acked_at: str | None = None

class ParentMemory(BaseModel):
    model_config = ConfigDict(extra="ignore")

    open_questions: list[str] = Field(default_factory=list)
    recurring_symptoms: list[str] = Field(default_factory=list)
    medicine_adherence: str = "not_mentioned"  # "improving", "stable", "declining", "not_mentioned"
    preferred_language: str = "hi-IN"
    preferred_tone: str = "respectful"
    recent_topics: list[str] = Field(default_factory=list)
    voice_note_preference: str = "default"  # "default", "avoid_mornings", "specific_time"
