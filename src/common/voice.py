"""Polly speech and the Telegram voice bubble (Person A).

Telegram shows a proper voice bubble only for OGG/Opus. Polly gives us MP3, so
we convert with ffmpeg when it is available (bundle it in a layer or set
FFMPEG_BIN); if not, we send the MP3 as an audio attachment and, when even TTS
fails, optionally fall back to the same script as text so the parent still gets
their check-in.
"""

from __future__ import annotations

import logging
import os
import subprocess

from src.common import telegram

logger = logging.getLogger(__name__)

_DEFAULT_VOICES = {
    "hi-IN": "Aditi",
    "en-IN": "Raveena",
    "en-US": "Joanna",
}


def synthesize(
    text: str,
    language_code: str = "hi-IN",
    voice_id: str | None = None,
    output_format: str = "mp3",
) -> bytes:
    """Return MP3 audio bytes from Amazon Polly."""
    import boto3

    voice = (
        voice_id
        or os.environ.get("POLLY_VOICE_ID")
        or _DEFAULT_VOICES.get(language_code)
        or "Aditi"
    )
    client = boto3.client("polly", region_name=os.environ.get("AWS_REGION"))
    response = client.synthesize_speech(
        Text=text,
        OutputFormat=output_format,
        VoiceId=voice,
    )
    return response["AudioStream"].read()


def to_ogg_opus(audio: bytes) -> bytes:
    """Convert MP3 bytes to OGG/Opus with ffmpeg. Raises on any failure."""
    ffmpeg = os.environ.get("FFMPEG_BIN", "ffmpeg")
    completed = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-c:a",
            "libopus",
            "-b:a",
            "32k",
            "-ar",
            "48000",
            "-ac",
            "1",
            "-f",
            "ogg",
            "pipe:1",
        ],
        input=audio,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
    )
    if completed.returncode != 0 or not completed.stdout:
        detail = completed.stderr.decode("utf-8", errors="ignore").strip()
        raise RuntimeError(f"ffmpeg ogg conversion failed: {detail[:200]}")
    return completed.stdout


def send_spoken(
    chat_id: int | str,
    text: str,
    language_code: str = "hi-IN",
    caption: str = "",
    fallback_text: str | None = None,
    voice_id: str | None = None,
) -> str:
    """Speak ``text`` and send it to Telegram.

    Returns ``"ogg"`` (voice bubble), ``"mp3"`` (audio fallback) or ``"text"``
    (when TTS/send failed and ``fallback_text`` was supplied).
    """
    try:
        audio = synthesize(text, language_code=language_code, voice_id=voice_id)
    except Exception:
        logger.exception("Polly synthesis failed")
        if fallback_text is not None:
            telegram.send_message(chat_id, fallback_text)
            return "text"
        raise

    try:
        ogg = to_ogg_opus(audio)
        telegram.send_voice(
            chat_id,
            ogg,
            caption=caption,
            filename="checkin.ogg",
            mime_type="audio/ogg",
        )
        return "ogg"
    except Exception:
        logger.exception("ogg voice bubble failed; trying MP3 voice")

    # Newer Bot API accepts MP3 as a voice message; try that before attachment.
    try:
        telegram.send_voice(
            chat_id,
            audio,
            caption=caption,
            filename="checkin.mp3",
            mime_type="audio/mpeg",
        )
        return "mp3"
    except Exception:
        logger.exception("MP3 voice bubble failed; sending audio attachment")

    try:
        telegram.send_audio(
            chat_id, audio, caption=caption, filename="checkin.mp3"
        )
        return "mp3"
    except Exception:
        logger.exception("audio send failed")
        if fallback_text is not None:
            telegram.send_message(chat_id, fallback_text)
            return "text"
        raise
