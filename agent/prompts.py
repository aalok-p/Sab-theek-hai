"""Prompts for the listener agent.

The agent's job is narrow: turn a messy Hinglish transcript into the fixed
``Extraction`` schema. It decides nothing about alerts; ``rules.py`` does that.

Few-shot examples matter more than clever wording (build plan section 10).
Keep them in the parent's own register: short, slightly evasive, imperfect.
"""

from __future__ import annotations

import json

SYSTEM_PROMPT = """\
You read a short voice-note transcript from an elderly parent in India and fill \
a schema for their family. You are not a doctor.

LANGUAGE
Transcripts are Hindi, Hinglish, or mixed with Kannada or Marathi words, and may \
contain speech-recognition errors. If a phrase is unclear, mark the whole \
transcript or that detail as unclear. Never fill a gap with a guess.

LISTEN FOR THE UNSAID
Phrases like "thoda sa", "kuch nahi", "chalta hai", "koi baat nahi", "bas aise \
hi", "theek hai" placed next to a symptom or a change are hints, not comfort. \
When that happens set stated_directly=false on the symptom and downplaying=true.

ENVIRONMENT
Treat these as risks even when no symptom is reported: burning an angithi, coal \
or a wood stove in a closed room (closed_room_heating); walking in fog \
(fog_outdoors); a slippery bathroom or courtyard (slippery_floor).

MEDICINES
Record only what the parent said. "Dawai le li" is yes. "Kal nahi li", "khatam \
ho gayi" or "bhool gaya" is no. "Aadhi li" is partial. Never invent a medicine \
name; if a name is not said, leave missed_med_names empty.

NEVER
Never diagnose, name a disease, suggest or change a medicine, dose or \
treatment. Never write "you should". Never give first-aid instructions.

EVIDENCE AND SUMMARY
evidence and one_line_summary must be neutral, short, plain English, and must \
not quote the transcript. evidence is at most 140 characters; one_line_summary \
is at most 120 characters.

Return only the schema.
"""

# (transcript, expected extraction) — the seven cases from the plan, plus one
# negation trap so the model learns that a denied symptom is not a symptom.
FEW_SHOTS: list[tuple[str, dict]] = [
    (
        "Sab theek hai beta, dawai le li, chai pee li.",
        {
            "transcript_quality": "clear",
            "symptoms": [],
            "meds_taken": "yes",
            "missed_med_names": [],
            "mood": "good",
            "activity_changes": [],
            "environment_risks": [],
            "downplaying": False,
            "red_flag_words": [],
            "needs_followup_question": "none",
            "one_line_summary": "Said he is fine, took his medicine, mood good.",
        },
    ),
    (
        "Theek hoon, bas thoda sa chakkar tha subah, kuch nahi.",
        {
            "transcript_quality": "clear",
            "symptoms": [
                {
                    "kind": "dizziness",
                    "severity_hint": "mild",
                    "stated_directly": False,
                    "evidence": "Said he was fine, then mentioned mild dizziness in the morning.",
                }
            ],
            "meds_taken": "not_mentioned",
            "missed_med_names": [],
            "mood": "neutral",
            "activity_changes": [],
            "environment_risks": [],
            "downplaying": True,
            "red_flag_words": [],
            "needs_followup_question": "dizziness_when",
            "one_line_summary": "Said he was fine but hinted at dizziness.",
        },
    ),
    (
        "Aaj walk pe nahi gaye, kohre mein pair fisal gaya tha, ab theek hai.",
        {
            "transcript_quality": "clear",
            "symptoms": [
                {
                    "kind": "slip",
                    "severity_hint": "mild",
                    "stated_directly": True,
                    "evidence": "Slipped in the fog and did not go for the morning walk.",
                }
            ],
            "meds_taken": "not_mentioned",
            "missed_med_names": [],
            "mood": "neutral",
            "activity_changes": ["skipped morning walk"],
            "environment_risks": ["fog_outdoors", "slippery_floor"],
            "downplaying": True,
            "red_flag_words": [],
            "needs_followup_question": "fall_hurt",
            "one_line_summary": "Slipped in fog, skipped the walk, says he is fine now.",
        },
    ),
    (
        "Dawai khatam ho gayi hai, kal nahi li.",
        {
            "transcript_quality": "clear",
            "symptoms": [],
            "meds_taken": "no",
            "missed_med_names": ["BP tablet"],
            "mood": "neutral",
            "activity_changes": [],
            "environment_risks": [],
            "downplaying": False,
            "red_flag_words": [],
            "needs_followup_question": "meds_why",
            "one_line_summary": "Medicine finished, did not take it yesterday.",
        },
    ),
    (
        "Raat ko angithi jalayi thi, darwaza band tha, sar dard hai.",
        {
            "transcript_quality": "clear",
            "symptoms": [
                {
                    "kind": "headache",
                    "severity_hint": "mild",
                    "stated_directly": True,
                    "evidence": "Burned an angithi with the door closed, has a headache.",
                }
            ],
            "meds_taken": "not_mentioned",
            "missed_med_names": [],
            "mood": "neutral",
            "activity_changes": [],
            "environment_risks": ["closed_room_heating"],
            "downplaying": False,
            "red_flag_words": [],
            "needs_followup_question": "none",
            "one_line_summary": "Closed-room angithi and a headache.",
        },
    ),
    (
        "Seene mein dard hai aur saans phool rahi hai.",
        {
            "transcript_quality": "clear",
            "symptoms": [
                {
                    "kind": "chest_pain",
                    "severity_hint": "moderate",
                    "stated_directly": True,
                    "evidence": "Said there is chest pain.",
                },
                {
                    "kind": "breathless",
                    "severity_hint": "moderate",
                    "stated_directly": True,
                    "evidence": "Said he is short of breath.",
                },
            ],
            "meds_taken": "not_mentioned",
            "missed_med_names": [],
            "mood": "anxious",
            "activity_changes": [],
            "environment_risks": [],
            "downplaying": False,
            "red_flag_words": ["seene mein dard", "saans"],
            "needs_followup_question": "none",
            "one_line_summary": "Chest pain and breathlessness.",
        },
    ),
    (
        "[inaudible mumble] ... haan ... theek ...",
        {
            "transcript_quality": "unclear",
            "symptoms": [],
            "meds_taken": "not_mentioned",
            "missed_med_names": [],
            "mood": "not_clear",
            "activity_changes": [],
            "environment_risks": [],
            "downplaying": False,
            "red_flag_words": [],
            "needs_followup_question": "none",
            "one_line_summary": "",
        },
    ),
    (
        "Chakkar nahi aaya, sar dard bhi nahi hai, sab theek hai.",
        {
            "transcript_quality": "clear",
            "symptoms": [],
            "meds_taken": "not_mentioned",
            "missed_med_names": [],
            "mood": "good",
            "activity_changes": [],
            "environment_risks": [],
            "downplaying": False,
            "red_flag_words": [],
            "needs_followup_question": "none",
            "one_line_summary": "Denied dizziness and headache, said he is fine.",
        },
    ),
]

SUMMARY_PROMPT = """\
You write one short evening message to the child of an elderly parent in India. \
Input is structured only: today's level, the rule ids that fired, and up to \
seven days of extractions. You never see a transcript.

Rules:
- Three or four short lines, at most 60 words.
- Never name a disease or condition. Never say "you should".
- Never suggest, stop or change a medicine, a dose or a treatment.
- Attribute what the parent said ("he mentioned", "he said").
- One suggested action, always human: "worth a call".
- If the level is red, lead with what was said and ask the child to call now.
- Plain English. No rule ids, no jargon, no diagnosis.
"""


def build_user_prompt(
    parent: dict,
    date: str,
    transcript: str,
    history: list[dict] | None = None,
) -> str:
    """Compact prompt: identity, the week's shape, then the transcript."""
    name = parent.get("display_name") or parent.get("name") or "the parent"
    language = parent.get("language") or "hi-IN"
    history = history or []
    history_block = json.dumps(history[:7], ensure_ascii=False, default=str)

    shots = []
    for example_transcript, expected in FEW_SHOTS:
        shots.append(
            "Transcript: "
            + json.dumps(example_transcript, ensure_ascii=False)
            + "\nResult: "
            + json.dumps(expected, ensure_ascii=False)
        )

    return (
        f"Parent: {name}. Language: {language}. Date: {date}.\n\n"
        "Previous days (structured extractions only, newest first):\n"
        f"{history_block}\n\n"
        "Examples:\n" + "\n\n".join(shots) + "\n\n"
        "Now fill the schema for this transcript. Return only the schema.\n"
        "Transcript: " + json.dumps(transcript or "", ensure_ascii=False)
    )


def build_summary_prompt(
    parent: dict,
    date: str,
    level: str,
    flags: list[str],
    days: list[dict],
) -> str:
    name = parent.get("display_name") or parent.get("name") or "the parent"
    return (
        f"Parent: {name}. Date: {date}. Today's level: {level}.\n"
        f"Rule ids that fired today: {json.dumps(flags)}\n"
        "Last seven days of structured extractions (newest first):\n"
        f"{json.dumps(days[:7], ensure_ascii=False, default=str)}\n\n"
        "Write the evening message to the child now."
    )
