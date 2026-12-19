"""Small Telegram Bot API client.

Only the calls this project needs: send a text, send a voice note, get a file,
download a file. Standard library only, so the Lambda layer stays small.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request
import uuid

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"

_token_cache: str | None = None


def _token() -> str:
    global _token_cache
    if _token_cache:
        return _token_cache

    direct = os.environ.get("TG_TOKEN")
    if direct:
        _token_cache = direct
        return direct

    param = os.environ.get("TG_TOKEN_PARAM")
    if param:
        import boto3

        client = boto3.client("ssm", region_name=os.environ.get("AWS_REGION"))
        _token_cache = client.get_parameter(Name=param, WithDecryption=True)["Parameter"][
            "Value"
        ]
        return _token_cache

    raise RuntimeError("no Telegram token: set TG_TOKEN or TG_TOKEN_PARAM")


def _post_json(method: str, payload: dict) -> dict:
    body = json.dumps(payload).encode()
    request = urllib.request.Request(
        TELEGRAM_API.format(token=_token(), method=method),
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode())


def _post_multipart(
    method: str,
    fields: dict,
    filename: str,
    content: bytes,
    field_name: str = "voice",
    mime_type: str = "audio/mpeg",
) -> dict:
    boundary = "----sth" + uuid.uuid4().hex
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.append(f"--{boundary}\r\n".encode())
        chunks.append(f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode())
        chunks.append(str(value).encode())
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}\r\n".encode())
    chunks.append(
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode()
    )
    chunks.append(f"Content-Type: {mime_type}\r\n\r\n".encode())
    chunks.append(content)
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())

    request = urllib.request.Request(
        TELEGRAM_API.format(token=_token(), method=method),
        data=b"".join(chunks),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


def send_message(
    chat_id: int | str,
    text: str,
    reply_markup: dict | None = None,
    disable_notification: bool = False,
) -> dict:
    payload: dict = {
        "chat_id": chat_id,
        "text": text,
        "disable_notification": disable_notification,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return _post_json("sendMessage", payload)


def send_voice(
    chat_id: int | str,
    audio: bytes,
    caption: str = "",
    filename: str = "checkin.ogg",
    mime_type: str | None = None,
) -> dict:
    """Send a voice bubble. OGG/Opus is what Telegram shows as a voice note."""
    fields = {"chat_id": chat_id}
    if caption:
        fields["caption"] = caption
    content_type = mime_type or (
        "audio/ogg" if filename.lower().endswith((".ogg", ".oga", ".opus")) else "audio/mpeg"
    )
    return _post_multipart(
        "sendVoice", fields, filename, audio, field_name="voice", mime_type=content_type
    )


def send_audio(
    chat_id: int | str,
    audio: bytes,
    caption: str = "",
    filename: str = "checkin.mp3",
) -> dict:
    """Fallback when ffmpeg is unavailable: an audio attachment, not a bubble."""
    fields = {"chat_id": chat_id}
    if caption:
        fields["caption"] = caption
    return _post_multipart(
        "sendAudio", fields, filename, audio, field_name="audio", mime_type="audio/mpeg"
    )


def get_file(file_id: str) -> str:
    result = _post_json("getFile", {"file_id": file_id})
    return result["result"]["file_path"]


def download_file(file_path: str) -> bytes:
    url = f"https://api.telegram.org/file/bot{_token()}/{file_path}"
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read()


def answer_callback(callback_id: str, text: str = "") -> dict:
    return _post_json("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})


def answer_callback_query(callback_id: str, text: str = "") -> dict:
    return answer_callback(callback_id, text)
