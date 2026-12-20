"""Sarvam speech and the Telegram voice bubble (Person A).

Telegram shows a proper voice bubble only for OGG/Opus. Sarvam returns MP3 by
default here, so we convert with ffmpeg when it is available (bundle it in a
layer or set ``FFMPEG_BIN``); if not, we send the MP3 as an audio attachment
and, when even TTS fails, optionally fall back to the same script as text so
the parent still gets their check-in.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import subprocess
import urllib.error
import urllib.request

from src.common import telegram

logger = logging.getLogger(__name__)

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
DEFAULT_MODEL = "bulbul:v4-flash"
DEFAULT_SPEAKER = "ritu"
MAX_TEXT_CHARS = 2500

_LANGUAGE_ALIASES = {
    "en": "en-IN",
    "en-US": "en-IN",
    "en-GB": "en-IN",
}
_api_key_cache: str | None = None


def _api_key() -> str:
    """Return the Sarvam API key from the environment or SSM."""
    global _api_key_cache
    if _api_key_cache:
        return _api_key_cache

    direct = os.environ.get("SARVAM_API_KEY")
    if direct:
        _api_key_cache = direct
        return direct

    param = os.environ.get("SARVAM_API_KEY_PARAM")
    if param:
        import boto3

        client = boto3.client("ssm", region_name=os.environ.get("AWS_REGION"))
        _api_key_cache = client.get_parameter(Name=param, WithDecryption=True)["Parameter"][
            "Value"
        ]
        return _api_key_cache

    raise RuntimeError("no Sarvam API key: set SARVAM_API_KEY or SARVAM_API_KEY_PARAM")


def synthesize(
    text: str,
    language_code: str = "hi-IN",
    speaker: str | None = None,
    output_format: str = "mp3",
) -> bytes:
    """Return audio bytes from Sarvam's text-to-speech API."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Sarvam TTS text must not be empty")
    if len(text) > MAX_TEXT_CHARS:
        logger.warning(
            "Sarvam TTS text truncated from %s to %s characters",
            len(text),
            MAX_TEXT_CHARS,
        )
        text = text[:MAX_TEXT_CHARS]

    language_code = language_code or "hi-IN"
    payload = {
        "text": text,
        "language_code": _LANGUAGE_ALIASES.get(language_code, language_code),
        "model": os.environ.get("SARVAM_MODEL", DEFAULT_MODEL),
        "speaker": speaker or os.environ.get("SARVAM_SPEAKER", DEFAULT_SPEAKER),
        "output_audio_codec": output_format,
    }
    if output_format == "opus":
        payload["speech_sample_rate"] = 48000

    request = urllib.request.Request(
        os.environ.get("SARVAM_TTS_URL", SARVAM_TTS_URL),
        data=json.dumps(payload).encode(),
        headers={
            "api-subscription-key": _api_key(),
            "Content-Type": "application/json",
        },
        method="POST",
    )

    timeout = float(os.environ.get("SARVAM_TTS_TIMEOUT", "20"))
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore").strip()[:300]
        raise RuntimeError(f"Sarvam TTS HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Sarvam TTS request failed: {exc.reason}") from exc

    try:
        data = json.loads(body.decode())
        encoded = data["audios"][0]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Sarvam TTS returned no audio") from exc

    return base64.b64decode(encoded)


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
    speaker: str | None = None,
) -> str:
    """Speak ``text`` and send it to Telegram.

    Returns ``"ogg"`` (voice bubble), ``"mp3"`` (audio fallback) or ``"text"``
    (when TTS/send failed and ``fallback_text`` was supplied).
    """
    try:
        audio = synthesize(text, language_code=language_code, speaker=speaker)
    except Exception:
        logger.exception("Sarvam synthesis failed")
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
