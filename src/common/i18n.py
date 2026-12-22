"""Every user-facing string, in one place.

Templates keep the morning check-in predictable, warm and safe. No LLM writes
the check-in, the nudge, the red-alert text or the fallback summary.

Hindi is the demo language (build plan section 8). The strings are Hinglish on
purpose: they match how the parent actually talks and they are easy for the
family to read in the video. A Kannada or Marathi voice is a stretch goal; the
same functions take a ``language`` argument so a second set can be dropped in.
"""

from __future__ import annotations

from datetime import date as date_cls
from typing import Any, Iterable

DEFAULT_LANGUAGE = "hi-IN"

LANGUAGE_ALIASES = {
    "hindi": "hi-IN",
    "hi": "hi-IN",
    "hi-in": "hi-IN",
    "hinglish": "hi-IN",
    "english": "en-IN",
    "en": "en-IN",
    "en-in": "en-IN",
    "kannada": "kn-IN",
    "kn": "kn-IN",
    "kn-in": "kn-IN",
}


def language_code(value: str | None, default: str = DEFAULT_LANGUAGE) -> str:
    key = str(value or "").strip().lower()
    return LANGUAGE_ALIASES.get(key, default)


def language_name(value: str | None) -> str:
    code = language_code(value)
    if code == "en-IN":
        return "English"
    if code == "kn-IN":
        return "Kannada"
    return "Hindi"

# Four weekday-rotated openers and sign-offs: enough that it never sounds like
# a recording, small enough to keep the message under 20 seconds.
_OPENERS = [
    "Namaste {name}.",
    "{name}, namaste.",
    "Namaste {name}, subah ki shubhkamnayein.",
    "{name}, aapka subah ka haal?",
]

_CLOSINGS = [
    "Apna khayal rakhna.",
    "Aaram se lena.",
    "Main sun raha hoon.",
    "Dheere dheere batana.",
]

_FOLLOWUPS = {
    "dizziness_when": "Chakkar kab aaya tha, aur kya aap gir toh nahi gaye?",
    "fall_hurt": "Girte waqt kahin chot toh nahi lagi?",
    "meds_why": "Dawai kyun nahi li, kya khatam ho gayi?",
}

_FLAG_LINES = {
    "red_chest_breath": "Chest pain or breathlessness was mentioned.",
    "red_fall_hurt": "A fall was mentioned.",
    "red_speech_face": "A change in speech, face or alertness was mentioned.",
    "red_faint": "Fainting was mentioned.",
    "red_co_risk": "Closed-room heating was mentioned along with a symptom.",
    "backstop_red_words": "A red-flag word was heard.",
    "amber_co_env": "Heating in a closed room was mentioned.",
    "amber_dizzy_2_of_7": "Dizziness came up more than once this week.",
    "amber_meds_2_of_7": "A medicine was missed more than once this week.",
    "amber_dizzy_and_meds": "Dizziness and a missed medicine came up this week.",
    "amber_downplay_3": "On a few days he said he was fine while also mentioning a change.",
    "amber_mood_3": "Mood has been low for a few days.",
    "amber_activity": "A regular walk was stopped after a slip or fog.",
}


def _weekday_index(value: str | date_cls | None) -> int:
    if isinstance(value, date_cls):
        return value.weekday()
    try:
        return date_cls.fromisoformat(str(value)[:10]).weekday()
    except (TypeError, ValueError):
        return 0


def _pick(values: list[str], index: int) -> str:
    return values[index % len(values)]


def _is_english(language: str | None) -> bool:
    return str(language or "").lower().startswith("en")


def _is_kannada(language: str | None) -> bool:
    return str(language or "").lower().startswith("kn")


def _temp(weather: dict[str, Any]) -> float | None:
    for key in ("temp_c", "temp_min_c"):
        value = weather.get(key)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    return None


def render_checkin(
    parent: dict[str, Any],
    weather: dict[str, Any] | None,
    date: str | date_cls | None = None,
    language: str = DEFAULT_LANGUAGE,
) -> str:
    """The morning voice script: weather, medicines, one open question."""
    weather = weather or {}
    name = parent.get("display_name") or parent.get("name") or "Papa"
    city = parent.get("city") or "gaon"
    temp = _temp(weather)
    temp_txt = f"{round(temp)}" if temp is not None else "thanda"

    index = _weekday_index(date)

    fog = bool(weather.get("fog")) or "fog" in str(weather.get("summary", "")).lower() or "kohra" in str(
        weather.get("summary", "")).lower()
    meds = parent.get("meds") or []

    if _is_kannada(language):
        fog_line = " ಇವತ್ತು ಮಂಜು ಇದೆ, ನಿಧಾನವಾಗಿ ನಡೆಯಿರಿ." if fog else ""
        if temp is not None and temp < 12:
            cold_line = " ಬೆಚ್ಚಗಿನ ಬಟ್ಟೆ ಹಾಕಿಕೊಳ್ಳಿ ಮತ್ತು ತಲೆ ಮುಚ್ಚಿಕೊಳ್ಳಿ."
            angithi_line = " ಕೋಣೆಯಲ್ಲಿ ಅಂಗೀಠಿ ಹಚ್ಚಿದ್ದರೆ ಕಿಟಕಿ ಸ್ವಲ್ಪ ತೆರೆದಿಡಿ."
        elif temp is not None and temp < 18:
            cold_line = " ಹಗುರವಾದ ಸ್ವೆಟರ್ ಹಾಕಿಕೊಳ್ಳಿ."
            angithi_line = ""
        else:
            cold_line = ""
            angithi_line = ""
        medicine_question = (
            "ಬೆಳಗಿನ ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿರಾ?"
            if meds
            else "ಮಾತ್ರೆ ಸಮಯಕ್ಕೆ ತೆಗೆದುಕೊಂಡಿರಾ?"
        )
        return (
            f"ಶುಭೋದಯ, {name}. ಇವತ್ತು {city} ನಲ್ಲಿ {temp_txt} ಡಿಗ್ರಿ ಇದೆ.{fog_line}{cold_line} "
            f"{medicine_question} ತಲೆಸುತ್ತು ಅಥವಾ ಉಸಿರಾಟದಲ್ಲಿ ತೊಂದರೆ ಇದೆಯಾ? "
            f"ಒಂದು ಸಣ್ಣ ವಾಯ್ಸ್ ನೋಟ್ ಕಳುಹಿಸಿ.{angithi_line} ಜಾಗ್ರತೆ ವಹಿಸಿ."
        )

    if _is_english(language):
        fog_line = " It is foggy, so walk slowly this morning." if fog else ""
        if temp is not None and temp < 12:
            cold_line = " Wear warm clothes and cover your head."
            angithi_line = " If a room heater is on, keep a window slightly open."
        elif temp is not None and temp < 18:
            cold_line = " Wear a light sweater."
            angithi_line = ""
        else:
            cold_line = ""
            angithi_line = ""
        medicine_question = "Did you take your morning medicine?" if meds else "Did you take your medicine on time?"
        return (
            f"Good morning, {name}. It is {temp_txt} degrees in {city} today.{fog_line}{cold_line} "
            f"{medicine_question} Any dizziness or trouble breathing? "
            f"Just send a short voice note.{angithi_line} Take care."
        )

    fog_line = " Aur kohra hai, subah dheere chalna." if fog else ""

    if temp is not None and temp < 12:
        cold_line = " Garam kapde pehen lena aur sar dhak lena."
        angithi_line = " Kamre mein angithi jalayi ho toh darwaza thoda khula rakhna."
    elif temp is not None and temp < 18:
        cold_line = " Halka sweater pehen lena."
        angithi_line = ""
    else:
        cold_line = ""
        angithi_line = ""

    medicine_question = "Subah ki dawai li?" if meds else "Dawai waqt par li?"

    return (
        f"{_pick(_OPENERS, index).format(name=name)} "
        f"Aaj {city} mein {temp_txt} degree hai.{fog_line}{cold_line} "
        f"{medicine_question} Chakkar ya saans mein koi dikkat? "
        f"Bas ek chhota sa voice note bhej dena.{angithi_line} "
        f"{_pick(_CLOSINGS, index)}"
    )


def render_welcome(parent: dict[str, Any], language: str = DEFAULT_LANGUAGE) -> str:
    name = parent.get("display_name") or parent.get("name") or "Papa"
    if _is_kannada(language):
        return (
            f"ನಮಸ್ಕಾರ {name}. ನಾನು ನಿಮ್ಮ ಕುಟುಂಬದ ಆರೋಗ್ಯ ಸಹಾಯಕ. ಪ್ರತಿದಿನ ಬೆಳಿಗ್ಗೆ ನಿಮ್ಮ ಸ್ಥಿತಿ ಕೇಳುತ್ತೇನೆ. "
            "ಧ್ವನಿ ಸಂದೇಶದಲ್ಲಿ ಉತ್ತರಿಸಿ."
        )
    if _is_english(language):
        return (
            f"Namaste {name}. I am your family check-in bot. I will ask how you are every morning. "
            "You can reply with a voice note. If you are okay, just say 'haan' or 'yes'."
        )
    return (
        f"Namaste {name}. Main aapka dost bot hoon. Roz subah haal poochhunga. "
        "Aap bolkar jawab dena. Theek hai toh 'haan' bol do."
    )


def render_ack(language: str = DEFAULT_LANGUAGE, name: str = "") -> str:
    who = f" {name}" if name else ""
    if _is_kannada(language):
        return f"ಸರಿ{who}, ಕೇಳಿಸಿಕೊಂಡೆ. ನಾನು ನಿಮ್ಮ ಕುಟುಂಬಕ್ಕೆ ತಿಳಿಸುತ್ತೇನೆ. ನೀವು ಜಾಗ್ರತೆ ವಹಿಸಿ."
    if _is_english(language):
        return f"Okay{who}, I heard you. I will update your family. Please take care."
    return f"Theek hai{who}, sun liya maine. Main aapke parivaar ko update kar dunga. Aap apna khayal rakhiye."


def render_unclear(language: str = DEFAULT_LANGUAGE) -> str:
    if _is_kannada(language):
        return "ದಯವಿಟ್ಟು ಇನ್ನೊಮ್ಮೆ ಸ್ವಲ್ಪ ಸ್ಪಷ್ಟವಾಗಿ ಹೇಳಿ."
    if _is_english(language):
        return "Please say that again a little more clearly."
    return "Thoda saaf bolkar dobara bhejiye."


def render_nudge(parent: dict[str, Any], language: str = DEFAULT_LANGUAGE) -> str:
    name = parent.get("display_name") or parent.get("name") or "Papa"
    if _is_english(language):
        return f"{name}, please send a short voice note. I am listening."
    return f"{name}, ek chhota voice note bhej dena. Main sun raha hoon."


def render_consent_question(parent: dict[str, Any], language: str = DEFAULT_LANGUAGE) -> str:
    name = parent.get("display_name") or parent.get("name") or "Papa"
    if _is_english(language):
        return (
            f"{name}, would you like a short voice check-in every morning? "
            "Say 'haan' or 'yes' to start. Send /band to stop."
        )
    return (
        f"{name}, kya aap roz subah ek chhota voice check-in chahte hain? "
        "Haan bolne par main shuru karunga. Band karne ke liye /band bhejna."
    )


def render_consent_ack(parent: dict[str, Any], language: str = DEFAULT_LANGUAGE) -> str:
    name = parent.get("display_name") or parent.get("name") or "Papa"
    if _is_english(language):
        return f"Thank you {name}. I will ask how you are every morning now."
    return f"Dhanyavaad {name}. Ab main roz subah haal poochhunga."


def render_start_help() -> str:
    return (
        "Namaste! Check-in shuru karne ke liye invite link kholiye, "
        "ya parivaar se naya link mangiye."
    )


def render_invite_invalid() -> str:
    return "Yeh invite link kaam nahi kar raha. Parivaar se naya link mangiye."


def render_link_ok(parent: dict[str, Any], role: str) -> str:
    name = parent.get("display_name") or parent.get("name") or "Papa"
    if role == "neighbour":
        return (
            f"Dhanyavaad. Aap {name} ke padosi ke roop mein jud gaye hain. "
            "Zaroorat padne par hi message aayega."
        )
    return (
        f"Dhanyavaad. Aap {name} ke parivaar se jud gaye hain. "
        "Check-in ka summary aur zaroori alerts yahin aayenge."
    )


def render_checkin_ack() -> str:
    return "Check-in bhej raha hoon."


def render_dashboard_link(url: str) -> str:
    return f"Your private family dashboard: {url}"


def render_dashboard_link_missing() -> str:
    return "This account is linked, but the dashboard link is not configured yet. Please contact the family admin."


def render_child_paused(parent: dict[str, Any]) -> str:
    name = parent.get("display_name") or parent.get("name") or "Papa"
    return f"{name} has paused the daily check-ins."


def render_child_resumed(parent: dict[str, Any]) -> str:
    name = parent.get("display_name") or parent.get("name") or "Papa"
    return f"{name} has resumed the daily check-ins."


def render_second_day_red(parent: dict[str, Any]) -> str:
    """No reply for two days in a row: the one red alert built from templates."""
    name = parent.get("display_name") or parent.get("name") or "Papa"
    return (
        f"Alert: No reply from {name} for two days. Please call now. "
        "If you cannot reach him, call 112 or 108."
    )


_FOLLOWUPS_EN = {
    "dizziness_when": "When did the dizziness start, and did you fall?",
    "fall_hurt": "Did you hurt yourself anywhere when you fell?",
    "meds_why": "Why did you miss the medicine, did it run out?",
}

_FOLLOWUPS_KN = {
    "dizziness_when": "ತಲೆಸುತ್ತು ಯಾವಾಗ ಶುರುವಾಯಿತು, ಬಿದ್ದುಬಿಟ್ಟಿರಾ?",
    "fall_hurt": "ಬಿದ್ದಾಗ ಎಲ್ಲಾದರೂ ಗಾಯವಾಗಿದೆಯಾ?",
    "meds_why": "ಮಾತ್ರೆ ಏಕೆ ತೆಗೆದುಕೊಳ್ಳಲಿಲ್ಲ, ಖಾಲಿಯಾಯಿತೇ?",
}


def render_red_parent(parent: dict[str, Any], child_word: str = "bete", language: str = DEFAULT_LANGUAGE) -> str:
    """Fixed red text to the parent. No model, no medicine advice."""
    name = parent.get("display_name") or parent.get("name") or "Papa"
    if _is_kannada(language):
        return (
            f"{name}, ನಿಮ್ಮ ಮನೆಯವರಿಗೆ ತಿಳಿಸಿದ್ದೇನೆ. "
            "ತುಂಬಾ ಆರೋಗ್ಯ ಸರಿ ಇಲ್ಲದಿದ್ದರೆ ಈಗಲೇ 112 ಅಥವಾ 108 ಗೆ ಕರೆ ಮಾಡಿ."
        )
    if _is_english(language):
        return (
            f"{name}, I have informed your family. "
            "If you are very unwell, please call 112 or 108 right now."
        )
    return (
        f"{name}, maine aapke {child_word} ko khabar kar di hai. "
        "Agar takleef zyada ho toh abhi 112 ya 108 par phone kijiye."
    )


def render_followup(code: str, language: str = DEFAULT_LANGUAGE) -> str:
    if _is_kannada(language):
        return _FOLLOWUPS_KN.get(code, "")
    if _is_english(language):
        return _FOLLOWUPS_EN.get(code, "")
    return _FOLLOWUPS.get(code, "")


def render_child_no_reply(parent_name: str) -> str:
    return f"No reply from {parent_name} yet. Maybe call."


def render_child_resend(parent_name: str) -> str:
    return f"{parent_name} still has not replied. Please call when you can."


def render_neighbour(parent_name: str) -> str:
    return f"Could you check in on {parent_name}? The family has not heard from them today."


def render_pause_ack() -> str:
    return "Theek hai, main ruk gaya. Jab shuru karna ho toh /shuru bhej dena."


def render_resume_ack() -> str:
    return "Theek hai, main phir se subah haal poochhunga."


def describe_flags(rule_ids: Iterable[str]) -> list[str]:
    return [_FLAG_LINES[rule_id] for rule_id in rule_ids if rule_id in _FLAG_LINES]


def render_summary_fallback(
    parent: dict[str, Any], level: str, rule_ids: Iterable[str]
) -> str:
    """Fixed summary used when the model output trips safety.py.

    Built only from rule ids, so it cannot contain a diagnosis or a dose.
    """
    name = parent.get("display_name") or parent.get("name") or "Papa"
    if level == "red":
        head = f"{name} mentioned something serious today. Please call now."
    elif level == "amber":
        head = f"{name} is okay today. A few small changes are worth a look."
    else:
        head = f"{name} is okay today. Nothing new was flagged."

    lines = describe_flags(list(rule_ids))[:2]
    if lines:
        return " ".join([head, *lines, "Worth a call."])
    return head
