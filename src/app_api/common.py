from __future__ import annotations

import base64
import json
import os

from src.common import db


def cors_headers() -> dict:
    headers = {
        "Access-Control-Allow-Headers": "content-type,x-child-token,x-parent-token",
        "Access-Control-Allow-Methods": "GET,POST,PATCH,OPTIONS",
        "Content-Type": "application/json",
    }
    origin = os.environ.get("APP_ORIGIN", "").strip()
    if origin:
        values = [item.strip() for item in origin.split(",") if item.strip()]
        if len(values) == 1:
            headers["Access-Control-Allow-Origin"] = values[0]
        elif values:
            headers["Access-Control-Allow-Origin"] = "*"
    return headers


def json_response(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": cors_headers(),
        "body": json.dumps(body, ensure_ascii=False, default=str),
    }


def parse_body(event: dict) -> dict:
    body = event.get("body")
    if body is None:
        return {}
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    if isinstance(body, (bytes, bytearray)):
        body = body.decode("utf-8")
    if isinstance(body, str):
        if not body.strip():
            return {}
        body = json.loads(body)
    return body if isinstance(body, dict) else {}


def header_value(event: dict, name: str) -> str | None:
    headers = event.get("headers") or {}
    wanted = name.lower()
    for key, value in headers.items():
        if str(key).lower() == wanted:
            return value
    return None


def query_params(event: dict) -> dict:
    return event.get("queryStringParameters") or {}


def path_params(event: dict) -> dict:
    return event.get("pathParameters") or {}


def request_path(event: dict) -> str:
    request = event.get("requestContext", {}).get("http", {})
    return (request.get("path") or event.get("rawPath") or event.get("path") or "").rstrip("/")


def request_method(event: dict) -> str:
    request = event.get("requestContext", {}).get("http", {})
    return (request.get("method") or event.get("httpMethod") or "GET").upper()


def child_auth(event: dict, body: dict):
    family_id = (
        body.get("family_id")
        or query_params(event).get("family_id")
        or path_params(event).get("family_id")
    )
    token = (
        header_value(event, "x-child-token")
        or body.get("child_token")
        or query_params(event).get("token")
    )
    if not family_id or not token:
        return None, None
    family = db.get_family(str(family_id))
    if not family or family.get("dash_token") != str(token):
        return None, None
    return family, str(family_id)


def parent_auth(event: dict, body: dict):
    parent_id = (
        body.get("parent_id")
        or query_params(event).get("parent_id")
        or path_params(event).get("parent_id")
    )
    token = (
        header_value(event, "x-parent-token")
        or body.get("parent_token")
        or query_params(event).get("token")
    )
    if not parent_id or not token:
        return None
    parent = db.get_parent(str(parent_id))
    if not parent or not parent.get("app_token") or parent.get("app_token") != str(token):
        return None
    return parent


def require_child(event: dict, body: dict):
    family, family_id = child_auth(event, body)
    if not family:
        return None, None, json_response(403, {"error": "forbidden"})
    return family, family_id, None


def require_parent(event: dict, body: dict):
    parent = parent_auth(event, body)
    if not parent:
        return None, json_response(403, {"error": "forbidden"})
    return parent, None
