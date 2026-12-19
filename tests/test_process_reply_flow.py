"""Person A: process_reply orchestration (Transcribe payload, order, fallbacks)."""

import json
from unittest.mock import patch

from src.common import i18n
from src.common.models import Extraction
from src.process_reply import app as pr

PARENT = {
    "parent_id": "papa",
    "family_id": "fam1",
    "display_name": "Papa",
    "name": "Papa",
    "language": "hi-IN",
    "tg_chat_id": 111,
    "consent_at": "2026-12-01T00:00:00+00:00",
}

RED_PHRASE = "seene mein dard hai aur saans phool rahi hai"


def _patch_store(monkeypatch, parent=PARENT, existing=None, recent=None):
    events = []
    monkeypatch.setattr(pr.db, "get_parent", lambda _pid: parent)
    monkeypatch.setattr(pr.db, "get_checkin", lambda _pid, _date: existing or {})
    monkeypatch.setattr(pr.db, "recent_checkins", lambda _pid, _n: recent or [])
    monkeypatch.setattr(
        pr.db,
        "put_checkin",
        lambda row: events.append(("put_checkin", row)),
    )
    monkeypatch.setattr(
        pr.db,
        "update_checkin",
        lambda pid, date, updates: events.append(("update_checkin", updates)),
    )
    monkeypatch.setattr(
        pr.db,
        "update_parent",
        lambda pid, updates: events.append(("update_parent", pid, updates)),
    )
    sent = []
    monkeypatch.setattr(
        pr.telegram,
        "send_message",
        lambda chat_id, text, **kw: sent.append((chat_id, text)),
    )
    notified = []
    monkeypatch.setattr(
        pr.notify,
        "notify",
        lambda family_id, level, text, **kw: events.append(("notify", family_id, level, text, kw))
        or notified.append((family_id, level, text, kw))
        or ["telegram:child"],
    )
    return events, sent, notified


def test_analyze_failure_still_runs_keyword_backstop_and_alerts(monkeypatch):
    events, sent, notified = _patch_store(monkeypatch)
    monkeypatch.setattr(pr, "analyze", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("bedrock down")))

    result = pr.handle_transcript("papa", "2026-12-19", RED_PHRASE, "m1")

    assert result["status"] == "replied"
    assert result["level"] == "red"
    assert "backstop_red_words" in result["flags"]

    names = [item[0] for item in events]
    assert "notify" in names and "put_checkin" in names
    # red alert goes out BEFORE the check-in row is written
    assert names.index("notify") < names.index("put_checkin")

    family_id, level, text, kwargs = notified[0]
    assert (family_id, level) == ("fam1", "red")
    assert text.startswith("Alert: Papa mentioned") and "112 or 108" in text
    assert kwargs["buttons"] is True

    row = next(item[1] for item in events if item[0] == "put_checkin")
    assert row["status"] == "replied"
    assert row["level"] == "red"
    assert "backstop_red_words" in row["flags"]
    assert row["date"] == "2026-12-19"
    assert row["extraction"]["transcript_quality"] == "unclear"
    assert row["weather"]["summary"] == "" and row["weather"]["temp_c"] is None

    # parent gets the fixed red line (never model output)
    assert sent == [(111, i18n.render_red_parent(PARENT))]


def test_green_reply_writes_row_and_no_alert(monkeypatch):
    events, sent, notified = _patch_store(
        monkeypatch, existing={"weather": {"temp_c": 9.0, "summary": "cold, fog"}, "sent_at": "x"}
    )
    monkeypatch.setattr(pr, "analyze", lambda parent, date, text, history: Extraction.empty("clear"))

    result = pr.handle_transcript("papa", "2026-12-19", "sab theek hai, dawai le li", "m2")

    assert result["status"] == "replied"
    assert result["level"] == "green"
    assert notified == []
    assert sent == []
    row = next(item[1] for item in events if item[0] == "put_checkin")
    assert row["weather"]["summary"] == "cold, fog"
    assert row["sent_at"] == "x"


def test_empty_transcript_sends_unclear_once_and_writes_nothing(monkeypatch):
    events, sent, notified = _patch_store(monkeypatch)

    result = pr.handle_transcript("papa", "2026-12-19", "   ", "m3")

    assert result["status"] == "unclear"
    assert result["unclear_sent"] is True
    assert sent == [(111, i18n.render_unclear())]
    assert [name for name, *_ in events] == []
    assert notified == []


def test_voice_haan_sets_consent_and_writes_nothing(monkeypatch):
    parent = {**PARENT, "consent_at": None}
    events, sent, notified = _patch_store(monkeypatch, parent=parent)

    result = pr.handle_transcript("papa", "2026-12-19", "Haan.", "m4", chat_id=111)

    assert result["status"] == "consent"
    assert sent == [(111, i18n.render_consent_ack(parent))]
    assert events == [("update_parent", "papa", {"consent_at": events[0][2]["consent_at"]})]
    assert notified == []
    assert not any(name == "put_checkin" for name, *_ in events)


def test_reply_without_consent_is_not_processed(monkeypatch):
    parent = {**PARENT, "consent_at": None}
    events, sent, notified = _patch_store(monkeypatch, parent=parent)

    result = pr.handle_transcript("papa", "2026-12-19", "thoda chakkar tha", "m5")

    assert result["status"] == "no_consent"
    assert sent == [(111, i18n.render_consent_question(parent))]
    assert not any(name == "put_checkin" for name, *_ in events)
    assert notified == []


def test_voice_payload_downloads_transcribes_and_processes(monkeypatch):
    events, sent, notified = _patch_store(monkeypatch)
    monkeypatch.setattr(pr, "analyze", lambda parent, date, text, history: Extraction.empty("clear"))
    monkeypatch.setattr(pr.telegram, "get_file", lambda file_id: f"voice/{file_id}.oga")
    monkeypatch.setattr(pr.telegram, "download_file", lambda path: b"OGGDATA")
    transcribe_calls = []

    def fake_transcribe(audio, parent_id, date, message_id, media_format="ogg"):
        transcribe_calls.append((audio, parent_id, date, message_id, media_format))
        return "sab theek hai, dawai le li"

    monkeypatch.setattr(pr.transcribe, "transcribe_and_cleanup", fake_transcribe)

    event = {
        "Records": [
            {
                "messageId": "sqs-1",
                "body": json.dumps(
                    {
                        "parent_id": "papa",
                        "date": "2026-12-19",
                        "file_id": "file-9",
                        "message_id": 42,
                        "chat_id": 111,
                    }
                ),
            }
        ]
    }
    result = pr.lambda_handler(event, None)

    assert transcribe_calls == [(b"OGGDATA", "papa", "2026-12-19", 42, "ogg")]
    assert result["batchItemFailures"] == []
    processed = result["processed"][0]
    assert processed["status"] == "replied"
    assert processed["level"] == "green"
    row = next(item[1] for item in events if item[0] == "put_checkin")
    assert row["status"] == "replied"


def test_empty_transcribed_voice_asks_unclear_and_does_not_write(monkeypatch):
    events, sent, notified = _patch_store(monkeypatch)
    monkeypatch.setattr(pr.telegram, "get_file", lambda file_id: "p")
    monkeypatch.setattr(pr.telegram, "download_file", lambda path: b"")
    monkeypatch.setattr(pr.transcribe, "transcribe_and_cleanup", lambda *a, **k: "")

    result = pr.lambda_handler(
        {
            "Records": [
                {
                    "messageId": "sqs-2",
                    "body": json.dumps(
                        {
                            "parent_id": "papa",
                            "date": "2026-12-19",
                            "file_id": "file-10",
                            "message_id": 43,
                            "chat_id": 111,
                        }
                    ),
                }
            ]
        },
        None,
    )
    assert result["processed"][0]["status"] == "unclear"
    assert sent == [(111, i18n.render_unclear())]
    assert not any(name == "put_checkin" for name, *_ in events)


def test_sqs_partial_failure_returns_batch_item_failures(monkeypatch):
    _patch_store(monkeypatch)
    calls = {"n": 0}

    def fake_process(payload):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transcribe blew up")
        return {"parent_id": "papa", "status": "replied"}

    monkeypatch.setattr(pr, "process_payload", fake_process)
    event = {
        "Records": [
            {"messageId": "bad-1", "body": json.dumps({"parent_id": "papa"})},
            {"messageId": "ok-2", "body": json.dumps({"parent_id": "papa"})},
        ]
    }
    result = pr.lambda_handler(event, None)
    assert result["batchItemFailures"] == [{"itemIdentifier": "bad-1"}]
    assert result["processed"] == [{"parent_id": "papa", "status": "replied"}]


def test_direct_invocation_with_text_transcript(monkeypatch):
    _patch_store(monkeypatch)
    monkeypatch.setattr(pr, "analyze", lambda parent, date, text, history: Extraction.empty("clear"))
    result = pr.lambda_handler(
        {"parent_id": "papa", "date": "2026-12-19", "transcript": "sab theek hai", "message_id": "sim"},
        None,
    )
    assert result["processed"][0]["status"] == "replied"
