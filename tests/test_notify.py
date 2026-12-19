"""notify(): buttons, ack, resend_unacked — all offline with fakes."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.common import notify


def _contacts():
    return [
        {
            "role": "child",
            "tg_chat_id": 111,
            "notify_levels": ["green", "amber", "red"],
            "opted_in": True,
        },
        {
            "role": "neighbour",
            "tg_chat_id": 222,
            "notify_levels": ["red"],
            "opted_in": True,
        },
    ]


def test_alert_keyboard_has_got_it_and_dashboard(monkeypatch):
    monkeypatch.setenv("DASHBOARD_URL", "https://demo.amplifyapp.com")
    monkeypatch.setenv("DASHBOARD_TOKEN", "tok")
    keyboard = notify.alert_keyboard("a1", "fam1")
    rows = keyboard["inline_keyboard"]
    assert rows[0] == [{"text": "Got it", "callback_data": "ack:fam1:a1"}]
    assert rows[1][0]["text"] == "Open dashboard"
    assert rows[1][0]["url"] == "https://demo.amplifyapp.com/?family=fam1&k=tok"


def test_alert_keyboard_without_dashboard_url_has_only_got_it(monkeypatch):
    monkeypatch.delenv("DASHBOARD_URL", raising=False)
    rows = notify.alert_keyboard("a1", "fam1")["inline_keyboard"]
    assert len(rows) == 1


def test_parse_ack_round_trip():
    assert notify.parse_ack("ack:fam1:abc-123") == ("fam1", "abc-123")
    assert notify.parse_ack("checkin:papa") is None
    assert notify.parse_ack("ack:onlyone") is None
    assert notify.parse_ack("") is None
    assert notify.parse_ack(None) is None


def test_notify_red_sends_telegram_with_got_it_button_and_stores_alert(monkeypatch):
    monkeypatch.delenv("ALERT_TOPIC_ARN", raising=False)
    sent = []
    stored = []

    def fake_send(chat_id, text, reply_markup=None, disable_notification=False):
        sent.append((chat_id, text, reply_markup))

    with patch.object(notify.db, "list_contacts", lambda _f: _contacts()), \
         patch.object(notify.db, "put_alert", lambda alert: stored.append(alert)), \
         patch.object(notify.telegram, "send_message", fake_send):
        channels = notify.notify(
            "fam1",
            "red",
            "Alert: Papa mentioned chest pain today. Please call now.",
            parent={"parent_id": "papa", "display_name": "Papa"},
            alert_id="a1",
        )

    assert sorted(channels) == ["telegram:child", "telegram:neighbour"]
    assert len(sent) == 2
    child_call = next(item for item in sent if item[0] == 111)
    buttons = [row[0] for row in child_call[2]["inline_keyboard"]]
    assert buttons[0]["text"] == "Got it"
    assert buttons[0]["callback_data"] == "ack:fam1:a1"

    assert len(stored) == 1
    alert = stored[0]
    assert alert["alert_id"] == "a1"
    assert alert["level"] == "red"
    assert alert["parent_id"] == "papa"
    assert sorted(alert["channels_sent"]) == ["telegram:child", "telegram:neighbour"]


def test_notify_amber_does_not_reach_neighbour(monkeypatch):
    monkeypatch.delenv("ALERT_TOPIC_ARN", raising=False)
    sent = []
    with patch.object(notify.db, "list_contacts", lambda _f: _contacts()), \
         patch.object(notify.db, "put_alert", lambda alert: None), \
         patch.object(notify.telegram, "send_message",
                      lambda chat_id, text, **kw: sent.append(chat_id)):
        channels = notify.notify("fam1", "amber", "No reply yet. Maybe call.", alert_id="a2")

    assert channels == ["telegram:child"]
    assert sent == [111]


def test_ack_marks_the_alert_once():
    calls = []
    alerts = [
        {
            "family_id": "fam1",
            "alert_id": "a1",
            "sk": "2026-12-19T08:00:00+05:30#a1",
            "ts": "2026-12-19T08:00:00+05:30",
            "level": "red",
        }
    ]
    with patch.object(notify.db, "recent_alerts", lambda _f, _n: alerts), \
         patch.object(notify.db, "ack_alert",
                      lambda family_id, sk, by, at: calls.append((family_id, sk, by, at))):
        assert notify.ack("fam1", "a1", by="Divya", at="2026-12-19T08:05:00+00:00") is True

    assert calls == [("fam1", "2026-12-19T08:00:00+05:30#a1", "Divya", "2026-12-19T08:05:00+00:00")]

    # a double tap on an already-acked alert is a no-op
    calls.clear()
    alerts[0]["acked_by"] = "Divya"
    with patch.object(notify.db, "recent_alerts", lambda _f, _n: alerts), \
         patch.object(notify.db, "ack_alert",
                      lambda *args: calls.append(args)):
        assert notify.ack("fam1", "a1", by="Divya") is True
    assert calls == []


def test_ack_unknown_alert_returns_false():
    with patch.object(notify.db, "recent_alerts", lambda _f, _n: []):
        assert notify.ack("fam1", "missing") is False


def test_resend_unacked_only_old_unacked_once():
    now = datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc)
    old = (now - timedelta(minutes=20)).isoformat()
    recent = (now - timedelta(minutes=5)).isoformat()
    alerts = [
        {"family_id": "fam1", "alert_id": "old-unacked", "sk": "sk1", "ts": old, "level": "red"},
        {"family_id": "fam1", "alert_id": "recent-unacked", "sk": "sk2", "ts": recent, "level": "red"},
        {"family_id": "fam1", "alert_id": "old-acked", "sk": "sk3", "ts": old, "level": "red", "acked_by": "Divya"},
        {"family_id": "fam1", "alert_id": "already-resent", "sk": "sk4", "ts": old, "level": "red", "resent_at": old},
    ]
    sent = []
    updated = []

    with patch.object(notify.db, "recent_alerts", lambda _f, _n: alerts), \
         patch.object(notify.db, "list_contacts", lambda _f: _contacts()), \
         patch.object(notify.telegram, "send_message",
                      lambda chat_id, text, reply_markup=None, **kw: sent.append((chat_id, text, reply_markup))), \
         patch.object(notify.db, "update_alert", lambda family_id, sk, updates: updated.append((family_id, sk, updates))):
        resent = notify.resend_unacked("fam1", minutes=15, now=now)

    assert resent == ["old-unacked"]
    assert len(sent) == 2  # child + neighbour, both red
    assert "Still no answer." in sent[0][1]
    assert sent[0][2]["inline_keyboard"][0][0]["callback_data"] == "ack:fam1:old-unacked"
    assert updated[0][0] == "fam1"
    assert updated[0][1] == "sk1"
    assert updated[0][2]["resent_count"] == 1
    assert "resent_at" in updated[0][2]


def test_resend_dry_run_sends_nothing():
    now = datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc)
    old = (now - timedelta(minutes=20)).isoformat()
    alerts = [{"family_id": "fam1", "alert_id": "a1", "sk": "sk1", "ts": old, "level": "red"}]
    with patch.object(notify.db, "recent_alerts", lambda _f, _n: alerts), \
         patch.object(notify.telegram, "send_message", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sent"))):
        assert notify.resend_unacked("fam1", minutes=15, now=now, dry_run=True) == ["a1"]
