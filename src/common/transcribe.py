from __future__ import annotations

import json
import logging
import mimetypes
import os
import urllib.error
import urllib.request
import uuid

logger = logging.getLogger(__name__)

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
DEFAULT_STT_MODEL = "saaras:v4"
DEFAULT_LANGUAGE = "hi-IN"


def safe(value: object) -> str:
    cleaned = str(value).replace(" ", "-").strip("-")
    return cleaned or "x"


def api_key() -> str:
    direct = os.environ.get("SARVAM_API_KEY")
    if direct:
        return direct
    param = os.environ.get("SARVAM_API_KEY_PARAM")
    if param:
        import boto3

        client = boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "us-east-1"))
        return client.get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    raise RuntimeError("no Sarvam API key: set SARVAM_API_KEY or SARVAM_API_KEY_PARAM")


def build_multipart(fields: dict, audio: bytes, media_format: str) -> tuple[bytes, str]:
    boundary = "----sth-" + uuid.uuid4().hex
    ext = (media_format or "ogg").lower().lstrip(".")
    mime = mimetypes.guess_type("voice." + ext)[0] or "application/octet-stream"

    chunks = []
    for name, value in fields.items():
        chunks.append(
            (
                "--" + boundary + "\r\n"
                'Content-Disposition: form-data; name="' + name + '"\r\n\r\n'
                + str(value) + "\r\n"
            ).encode()
        )
    chunks.append(
        (
            "--" + boundary + "\r\n"
            'Content-Disposition: form-data; name="file"; filename="voice.' + ext + '"\r\n'
            "Content-Type: " + mime + "\r\n\r\n"
        ).encode()
    )
    chunks.append(audio)
    chunks.append(("\r\n--" + boundary + "--\r\n").encode())
    return b"".join(chunks), "multipart/form-data; boundary=" + boundary


def transcribe_and_cleanup(
    audio: bytes,
    parent_id: str,
    date: str,
    message_id: object,
    *,
    model: str | None = None,
    language_code: str | None = None,
    media_format: str = "ogg",
    timeout: float | None = None,
) -> str:
    if not audio:
        raise ValueError("no audio to transcribe")

    fields = {
        "model": model or os.environ.get("SARVAM_STT_MODEL", DEFAULT_STT_MODEL),
        "language_code": language_code or os.environ.get("TRANSCRIBE_LANGUAGE", DEFAULT_LANGUAGE),
    }
    body, content_type = build_multipart(fields, bytes(audio), media_format)

    request = urllib.request.Request(
        os.environ.get("SARVAM_STT_URL", SARVAM_STT_URL),
        data=body,
        headers={
            "api-subscription-key": api_key(),
            "Content-Type": content_type,
        },
        method="POST",
    )

    timeout_val = timeout or float(os.environ.get("TRANSCRIBE_TIMEOUT", "120"))
    try:
        with urllib.request.urlopen(request, timeout=timeout_val) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore").strip()[:300]
        raise RuntimeError(f"Sarvam STT HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Sarvam STT request failed: {exc.reason}") from exc

    text = payload.get("transcript") or ""
    return " ".join(str(text).split()).strip()


def job_name(parent_id: str, date: str, message_id: object) -> str:
    raw = "sth-" + safe(parent_id) + "-" + safe(date) + "-" + safe(message_id)
    if len(raw) <= 190:
        return raw
    import hashlib

    digest = hashlib.sha1(raw.encode()).hexdigest()[:10]
    return raw[:178] + "-" + digest
