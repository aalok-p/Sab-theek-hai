"""Person A: webhook secret, dedupe, routing, onboarding, commands, acks."""

import json
from datetime import datetime, timezone

from src.common import i18n
from src.webhook import app as webhook

SECRET = "s3cret"
PARENT = {
    "parent_id": "papa",
    "family_id": "fam1",
    "display_name": "Papa",
    "name": "Papa",
    "tg_chat_id": 111,
    "consent_at": "2026-12-01T00:00:00+00:00",
    "paused": False,
    "language": "hi-IN",
    "invite_code": "abc123",
}


def _event(update, secret=SECRET):
    return {
        "headers": (
            {"X-Telegram-Bot-Api-Secret-Token": secret}
            if secret is not None
            else {}
        ),
        "body": json.dumps(update),
        "requestContext": {"http": {"method": "POST"}},
    }


def _message_update(text=None, voice=False, chat_id=111, update_id=1, message_id=10):
    ts = datetime(2026, 12, 19, 2, 0, tzinfo=timezone.utc).timestamp()
    message = {
        "message_id": message_id,
        "date": int(ts),
        "chat": {"id": chat_id, "type": "private"},
        "from": {"id": chat_id, "first_name": "Papa"},
    }
    if voice:
        message["voice"] = {"file_id": "voice-file-1", "duration": 4}
    if text is not None:
        message["text"] = text
    return {"update_id": update_id, "message": message}


def _patch_common(monkeypatch, parent=PARENT):
    monkeypatch.setenv("TG_SECRET", SECRET)
    monkeypatch.setattr(webhook.db, "claim_update", lambda _uid: True)
    monkeypatch.setattr(webhook.onboarding, "find_parent_by_chat", lambda _chat: parent)
    captured = {"enqueued": [], "sent": [], "voice": [], "claims": []}
    monkeypatch.setattr(webhook, "_enqueue", lambda payload: captured["enqueued"].append(payload))
    monkeypatch.setattr(
        webhook.telegram,
        "send_message",
        lambda chat_id, text, **kw: captured["sent"].append((chat_id, text)),
    )
    return captured


def test_bad_secret_returns_401_without_claiming(monkeypatch):
    called = []
    monkeypatch.setenv("TG_SECRET", SECRET)
    monkeypatch.setattr(webhook.db, "claim_update", lambda uid: called.append(uid) or True)
    result = webhook.lambda_handler(_event(_message_update("hi"), secret="wrong"), None)
    assert result["statusCode"] == 401
    assert called == []


def test_missing_secret_header_returns_401(monkeypatch):
    monkeypatch.setenv("TG_SECRET", SECRET)
    result = webhook.lambda_handler(_event(_message_update("hi"), secret=None), None)
    assert result["statusCode"] == 401


def test_no_secret_configured_fails_closed(monkeypatch):
    monkeypatch.delenv("TG_SECRET", raising=False)
    monkeypatch.delenv("TG_SECRET_PARAM", raising=False)
    result = webhook.lambda_handler(_event(_message_update("hi"), secret="anything"), None)
    assert result["statusCode"] == 401


def test_voice_message_is_queued_and_acked(monkeypatch):
    captured = _patch_common(monkeypatch)
    result = webhook.lambda_handler(_event(_message_update(voice=True)), None)
    assert result["statusCode"] == 200
    assert captured["enqueued"] == [
        {
            "parent_id": "papa",
            "date": "2026-12-19",
            "file_id": "voice-file-1",
            "message_id": 10,
            "chat_id": 111,
            "kind": "voice",
        }
    ]
    assert captured["sent"] == [(111, i18n.render_ack())]


def test_same_update_id_twice_makes_one_queue_message(monkeypatch):
    captured = _patch_common(monkeypatch)
    claimed = {"seen": set()}

    def claim(update_id):
        if update_id in claimed["seen"]:
            return False
        claimed["seen"].add(update_id)
        return True

    monkeypatch.setattr(webhook.db, "claim_update", claim)
    event = _event(_message_update(voice=True, update_id=77))

    first = webhook.lambda_handler(event, None)
    second = webhook.lambda_handler(event, None)

    assert first["statusCode"] == 200
    assert second["statusCode"] == 200
    assert json.loads(second["body"]) == {"ok": True, "duplicate": True}
    assert len(captured["enqueued"]) == 1
    assert len(captured["sent"]) == 1


def test_text_reply_is_treated_as_transcript(monkeypatch):
    captured = _patch_common(monkeypatch)
    result = webhook.lambda_handler(_event(_message_update("thoda chakkar tha, kuch nahi")), None)
    assert result["statusCode"] == 200
    assert captured["enqueued"] == [
        {
            "parent_id": "papa",
            "date": "2026-12-19",
            "transcript": "thoda chakkar tha, kuch nahi",
            "message_id": 10,
            "chat_id": 111,
            "kind": "text",
        }
    ]
    assert captured["sent"] == [(111, i18n.render_ack())]


def test_callback_got_it_acks_alert(monkeypatch):
    captured = _patch_common(monkeypatch)
    acked = []
    answered = []
    monkeypatch.setattr(webhook.db, "claim_update", lambda _uid: True)
    monkeypatch.setattr(
        webhook.notify,
        "ack",
        lambda family_id, alert_id, by="child", at=None: acked.append((family_id, alert_id, by))
        or True,
    )
    monkeypatch.setattr(
        webhook.telegram,
        "answer_callback",
        lambda callback_id, text="": answered.append((callback_id, text)),
    )
    update = {
        "update_id": 9,
        "callback_query": {
            "id": "cb-1",
            "from": {"first_name": "Divya"},
            "data": "ack:fam1:alert-1",
        },
    }
    result = webhook.lambda_handler(_event(update), None)
    assert result["statusCode"] == 200
    assert acked == [("fam1", "alert-1", "Divya")]
    assert answered[0][0] == "cb-1"
    assert "acknowledged" in answered[0][1]
    assert captured["enqueued"] == []


def test_callback_unknown_alert_still_answers_telegram(monkeypatch):
    _patch_common(monkeypatch)
    answered = []
    monkeypatch.setattr(webhook.notify, "ack", lambda *a, **k: False)
    monkeypatch.setattr(
        webhook.telegram,
        "answer_callback",
        lambda callback_id, text="": answered.append((callback_id, text)),
    )
    update = {
        "update_id": 10,
        "callback_query": {"id": "cb-2", "data": "ack:fam1:missing", "from": {}},
    }
    assert webhook.lambda_handler(_event(update), None)["statusCode"] == 200
    assert answered == [("cb-2", "That alert is no longer active.")]


def test_start_with_code_links_parent_and_sends_welcome_voice(monkeypatch):
    captured = _patch_common(monkeypatch)
    monkeypatch.setattr(webhook.onboarding, "find_parent_by_code", lambda code: PARENT if code == "abc123" else None)
    linked = []
    monkeypatch.setattr(
        webhook.onboarding,
        "link_parent_chat",
        lambda parent, chat_id: linked.append((parent["parent_id"], chat_id)) or parent,
    )
    spoken = []
    monkeypatch.setattr(
        webhook.voice,
        "send_spoken",
        lambda chat_id, text, **kw: spoken.append((chat_id, text, kw)) or "ogg",
    )
    result = webhook.lambda_handler(_event(_message_update("/start abc123")), None)
    assert result["statusCode"] == 200
    assert linked == [("papa", 111)]
    assert len(spoken) == 1
    chat_id, script, kwargs = spoken[0]
    assert chat_id == 111
    assert i18n.render_welcome(PARENT) in script
    assert i18n.render_consent_question(PARENT) in script
    assert kwargs["fallback_text"] == script
    assert captured["enqueued"] == []


def test_start_with_bad_code_is_rejected(monkeypatch):
    captured = _patch_common(monkeypatch)
    monkeypatch.setattr(webhook.onboarding, "find_parent_by_code", lambda _code: None)
    webhook.lambda_handler(_event(_message_update("/start nope")), None)
    assert captured["sent"] == [(111, i18n.render_invite_invalid())]


def test_start_without_code_sends_help(monkeypatch):
    captured = _patch_common(monkeypatch)
    webhook.lambda_handler(_event(_message_update("/start")), None)
    assert captured["sent"] == [(111, i18n.render_start_help())]


def test_start_child_code_links_child_contact(monkeypatch):
    captured = _patch_common(monkeypatch)
    monkeypatch.setattr(webhook.onboarding, "find_parent_by_code", lambda code: PARENT if code == "abc123" else None)
    linked = []
    monkeypatch.setattr(
        webhook.onboarding,
        "link_contact",
        lambda family_id, role, chat_id, name=None: linked.append((family_id, role, chat_id, name))
        or {},
    )
    webhook.lambda_handler(_event(_message_update("/start child_abc123", chat_id=222)), None)
    assert linked == [("fam1", "child", 222, "Papa")]
    assert captured["sent"] == [(222, i18n.render_link_ok(PARENT, "child"))]


def test_start_neighbour_code_links_neighbour_contact(monkeypatch):
    captured = _patch_common(monkeypatch)
    monkeypatch.setattr(webhook.onboarding, "find_parent_by_code", lambda code: PARENT if code == "abc123" else None)
    linked = []
    monkeypatch.setattr(
        webhook.onboarding,
        "link_contact",
        lambda family_id, role, chat_id, name=None: linked.append((family_id, role, chat_id, name))
        or {},
    )
    webhook.lambda_handler(_event(_message_update("/start neighbour_abc123", chat_id=333)), None)
    assert linked == [("fam1", "neighbour", 333, "Papa")]
    assert captured["sent"] == [(333, i18n.render_link_ok(PARENT, "neighbour"))]


def test_text_haan_sets_consent_and_is_not_queued(monkeypatch):
    parent = {**PARENT, "consent_at": None}
    captured = _patch_common(monkeypatch, parent=parent)
    consented = []
    monkeypatch.setattr(webhook.onboarding, "mark_consent", lambda p, at=None: consented.append(p["parent_id"]) or "now")
    webhook.lambda_handler(_event(_message_update("haan")), None)
    assert consented == ["papa"]
    assert captured["sent"] == [(111, i18n.render_consent_ack(parent))]
    assert captured["enqueued"] == []


def test_text_without_consent_asks_consent_and_is_not_queued(monkeypatch):
    parent = {**PARENT, "consent_at": None}
    captured = _patch_common(monkeypatch, parent=parent)
    consented = []
    monkeypatch.setattr(webhook.onboarding, "mark_consent", lambda p, at=None: consented.append(p) or "now")
    webhook.lambda_handler(_event(_message_update("mujhe chakkar aa raha hai")), None)
    assert consented == []
    assert captured["sent"] == [(111, i18n.render_consent_question(parent))]
    assert captured["enqueued"] == []


def test_band_pauses_parent_and_tells_child(monkeypatch):
    captured = _patch_common(monkeypatch)
    updates = []
    notified = []
    monkeypatch.setattr(webhook.db, "update_parent", lambda pid, values: updates.append((pid, values)))
    monkeypatch.setattr(
        webhook.notify,
        "notify",
        lambda family_id, level, text, **kw: notified.append((family_id, level, text, kw)) or ["telegram:child"],
    )
    webhook.lambda_handler(_event(_message_update("/band")), None)
    assert updates == [("papa", {"paused": True})]
    assert captured["sent"] == [(111, i18n.render_pause_ack())]
    family_id, level, text, kwargs = notified[0]
    assert (family_id, level, text) == ("fam1", "amber", i18n.render_child_paused(PARENT))
    assert kwargs["email"] is False and kwargs["store_alert"] is False


def test_shuru_resumes_parent_and_tells_child(monkeypatch):
    parent = {**PARENT, "paused": True}
    captured = _patch_common(monkeypatch, parent=parent)
    updates = []
    notified = []
    monkeypatch.setattr(webhook.db, "update_parent", lambda pid, values: updates.append((pid, values)))
    monkeypatch.setattr(
        webhook.notify,
        "notify",
        lambda family_id, level, text, **kw: notified.append((family_id, level, text, kw)) or ["telegram:child"],
    )
    webhook.lambda_handler(_event(_message_update("/shuru")), None)
    assert updates == [("papa", {"paused": False})]
    assert captured["sent"] == [(111, i18n.render_resume_ack())]
    assert notified[0][0:3] == ("fam1", "amber", i18n.render_child_resumed(parent))
    # already consented: no extra consent question
    assert len(captured["sent"]) == 1


def test_checkin_invokes_send_checkin_for_consented_parent(monkeypatch):
    captured = _patch_common(monkeypatch)
    invoked = []
    monkeypatch.setattr(webhook, "_invoke_send_checkin", lambda pid: invoked.append(pid))
    webhook.lambda_handler(_event(_message_update("/checkin")), None)
    assert invoked == ["papa"]
    assert captured["sent"] == [(111, i18n.render_checkin_ack())]


def test_checkin_without_consent_only_asks_consent(monkeypatch):
    parent = {**PARENT, "consent_at": None}
    captured = _patch_common(monkeypatch, parent=parent)
    invoked = []
    monkeypatch.setattr(webhook, "_invoke_send_checkin", lambda pid: invoked.append(pid))
    webhook.lambda_handler(_event(_message_update("/checkin")), None)
    assert invoked == []
    assert captured["sent"] == [(111, i18n.render_consent_question(parent))]


def test_checkin_when_paused_is_not_invoked(monkeypatch):
    parent = {**PARENT, "paused": True}
    captured = _patch_common(monkeypatch, parent=parent)
    invoked = []
    monkeypatch.setattr(webhook, "_invoke_send_checkin", lambda pid: invoked.append(pid))
    webhook.lambda_handler(_event(_message_update("/checkin")), None)
    assert invoked == []
    assert captured["sent"] == [(111, i18n.render_pause_ack())]


def test_message_from_unlinked_chat_is_ignored(monkeypatch):
    captured = _patch_common(monkeypatch)
    monkeypatch.setattr(webhook.onboarding, "find_parent_by_chat", lambda _chat: None)
    result = webhook.lambda_handler(_event(_message_update(voice=True, chat_id=999)), None)
    assert result["statusCode"] == 200
    assert captured["enqueued"] == []
    assert captured["sent"] == []


def test_routing_failure_releases_update_claim(monkeypatch):
    _patch_common(monkeypatch)
    released = []
    monkeypatch.setattr(webhook.db, "release_update", lambda uid: released.append(uid))
    monkeypatch.setattr(webhook, "_route", lambda _update: (_ for _ in ()).throw(RuntimeError("boom")))
    result = webhook.lambda_handler(_event(_message_update("hi", update_id=5)), None)
    assert result["statusCode"] == 500
    assert released == [5]


def test_base64_body_is_decoded(monkeypatch):
    import base64

    captured = _patch_common(monkeypatch)
    event = _event(_message_update(voice=True))
    event["isBase64Encoded"] = True
    event["body"] = base64.b64encode(event["body"].encode()).decode()
    result = webhook.lambda_handler(event, None)
    assert result["statusCode"] == 200
    assert len(captured["enqueued"]) == 1


def test_bad_json_body_returns_400(monkeypatch):
    monkeypatch.setenv("TG_SECRET", SECRET)
    event = _event({})
    event["body"] = "{not json"
    result = webhook.lambda_handler(event, None)
    assert result["statusCode"] == 400
