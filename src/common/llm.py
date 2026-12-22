from __future__ import annotations

import json
import logging
import os
import re
import urllib.request
from functools import lru_cache

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://bedrock-mantle.ap-south-1.api.aws/v1"
DEFAULT_MODEL = "deepseek.v3.1"


@lru_cache(maxsize=1)
def api_key() -> str | None:
    direct = os.environ.get("LLM_API_KEY")
    if direct:
        return direct.strip()
    param = os.environ.get("LLM_API_KEY_PARAM")
    if not param:
        return None
    import boto3

    client = boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "ap-south-1"))
    value = client.get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    return value.strip()


def base_url() -> str:
    return (os.environ.get("LLM_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")


def model_name() -> str:
    return os.environ.get("LLM_MODEL") or DEFAULT_MODEL


def mantle_enabled() -> bool:
    return "bedrock-mantle" in base_url()


def bearer_token() -> str | None:
    key = api_key()
    if key:
        return key
    if mantle_enabled():
        try:
            from aws_bedrock_token_generator import provide_token

            return provide_token()
        except Exception:
            logger.exception("mantle token generation failed")
            return None
    return None


def ready() -> bool:
    if os.environ.get("STH_OFFLINE", "").lower() in ("1", "true", "yes"):
        return False
    if api_key():
        return True
    if mantle_enabled():
        return True
    return False


def chat(
    messages: list[dict],
    model: str | None = None,
    max_tokens: int = 1500,
    temperature: float = 0.1,
    timeout: float | None = None,
) -> str:
    url = base_url() + "/chat/completions"
    key = bearer_token()
    headers = {"Content-Type": "application/json"}
    if "sarvam.ai" in url:
        headers["api-subscription-key"] = key or ""
    else:
        headers["Authorization"] = "Bearer " + (key or "")
    payload = {
        "model": model or model_name(),
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
    )
    wait = timeout or float(os.environ.get("LLM_TIMEOUT", "60"))
    with urllib.request.urlopen(request, timeout=wait) as response:
        data = json.loads(response.read().decode("utf-8"))
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("LLM API returned no choices")
    message = choices[0].get("message") or {}
    return str(message.get("content") or "").strip()


def extract_json(text: str) -> dict | None:
    raw = (text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S)
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(raw[start : end + 1])
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None
