from __future__ import annotations

import logging

from src.app_api import chat, onboarding, parent
from src.app_api.common import (
    json_response,
    parse_body,
    request_method,
    request_path,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    event = event if isinstance(event, dict) else {}
    method = request_method(event)
    if method == "OPTIONS":
        return json_response(200, {})
    path = request_path(event)
    try:
        body = parse_body(event)
    except (ValueError, TypeError, UnicodeDecodeError):
        return json_response(400, {"error": "bad request"})
    try:
        if path == "/app/auth/google":
            if method == "POST":
                return onboarding.handle_google_auth(body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/child":
            if method == "POST":
                return onboarding.handle_create_child(body)
            if method == "PATCH":
                return onboarding.handle_update_child(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/join":
            if method == "POST":
                return onboarding.handle_join(body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/parents":
            if method == "POST":
                return onboarding.handle_add_parent(event, body)
            if method == "PATCH":
                return onboarding.handle_update_parent(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/child/dashboard":
            if method == "GET":
                return onboarding.handle_child_dashboard(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/child/chat":
            if method == "GET":
                return chat.handle_get_child_chat(event, body)
            if method == "POST":
                return chat.handle_post_child_chat(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/parent/dashboard":
            if method == "GET":
                return parent.handle_parent_dashboard(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/parent/chat":
            if method == "POST":
                return parent.handle_parent_chat(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/parent/reminders/done":
            if method == "POST":
                return parent.handle_reminder_done(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/parent/profile":
            if method == "PATCH":
                return parent.handle_parent_profile(event, body)
            return json_response(405, {"error": "method not allowed"})
        if path == "/app/parent/emergency":
            if method == "POST":
                return parent.handle_parent_emergency(event, body)
            return json_response(405, {"error": "method not allowed"})
        return json_response(404, {"error": "not found"})
    except Exception:
        logger.exception("app api failed path=%s method=%s", path, method)
        return json_response(500, {"error": "internal error"})
