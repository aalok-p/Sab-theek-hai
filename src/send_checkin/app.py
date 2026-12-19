"""send_checkin Lambda — OWNED BY PERSON A (parent-voice loop).

Not implemented on this branch. What lands here (build plan section 8):
load parent (skip if paused / no consent), Open-Meteo weather, i18n template,
Polly Hindi voice, S3 put, Telegram sendVoice, write the checkins row with
status="sent".

Person B's side of the contract already exists:
    src.common.i18n.render_checkin(parent, weather, date)
    src.common.weather.get_weather(lat, lon)
    src.common.db.put_checkin({...})
    src.common.telegram.send_voice(chat_id, mp3_bytes, caption)
"""


def lambda_handler(event, context):  # pragma: no cover - placeholder
    raise NotImplementedError("send_checkin is Person A's Lambda; see module docstring")
