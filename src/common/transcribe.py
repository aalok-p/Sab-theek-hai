from __future__ import annotations
import json
import logging
logger = logging.getLogger(__name__)

SARVAM_ASR_URL = "https://api.sarvam.ai/speech-to-text"

_SAFE = "__"


def _safe(value: object) -> str:
    cleaned = str(value).replace(" ", "-").strip("-")
    return cleaned or "x"


def api_key() -> str:
    direct = __import__("os").environ.get("SARVAM_API_KEY")
    if direct:
        return direct
    param = __import__("os").environ.get("SARVAM_API_KEY_PARAM")
    if param:
        import boto3

        client = boto3.client("ssm", region_name=__import__("os").environ.get("AWS_REGION", "us-east-1"))
        return client.get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    raise RuntimeError("no sarvam key added")


def transcribe_and_cleanup(
    audio: bytes,
    parent_id: str,
    date: str,
    message_id: object,
    *,
    model: str | None = None,
    language_code: str = "hi-IN",
    sleep=lambda x: None,
    timeout: float | None = None,
    poll_interval: float | None = None,
) -> str:
    payload = {
        "audio": audio,
        "language_code": language_code,
        "model": model or "saarvam:latest",
    }
    api_key = api_key()
    url = SARVAM_ASR_URL + "?api_key=" + api_key

    timeout_val = timeout or float(__import__("os").environ.get("SARVAM_ASR_TIMEOUT", "120"))
    poll_val = poll_interval or float(__import__("os").environ.get("SARVAM_ASR_POLL_SECONDS", "2"))

    import urllib.request

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_val) as response:
        result = json.loads(response.read().decode("utf-8"))

    if isinstance(result, dict) and result.get("status") == "processing":
        job_id = result.get("job_id", "")
        deadline = __import__("time").monotonic() + timeout_val
        while __import__("time").monotonic() < deadline:
            __import__("time").sleep(poll_val or 2)
            poll_req = urllib.request.Request(
                url,
                data=json.dumps({"job_id": job_id, "status": "poll"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(poll_req, timeout=timeout_val) as poll_response:
                poll_result = json.loads(poll_response.read().decode("utf-8"))
            if poll_result.get("status") == "completed":
                transcripts = poll_result.get("transcripts") or []
                text = transcripts[0].get("transcript", "") if transcripts else ""
                return " ".join(str(text).split()).strip()
            if poll_result.get("status") == "failed":
                logger.exception("Sarvam ASR job failed %s", job_id)
                return ""
    elif isinstance(result, dict):
        transcripts = result.get("transcripts") or []
        text = transcripts[0].get("transcript", "") if transcripts else ""
        return " ".join(str(text).split()).strip()

    return ""


def job_name(parent_id: str, date: str, message_id: object) -> str:
    raw = "sth-" + _safe(parent_id) + "-" + _safe(date) + "-" + _safe(message_id)
    if len(raw) <= 190:
        return raw
    import hashlib

    digest = hashlib.sha1(raw.encode()).hexdigest()[:10]
    return raw[:178] + "-" + digest