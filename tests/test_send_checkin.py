"""Person A: send_checkin (weather -> voice -> checkins row)."""

from src.common import i18n
from src.send_checkin import app as sc

WEATHER = {"temp_c": 9.0, "temp_min_c": 6.0, "summary": "cold, fog", "fog": True, "rain": False}
PARENT = {
    "parent_id": "papa",
    "family_id": "fam1",
    "display_name": "Papa",
    "name": "Papa",
    "language": "hi-IN",
    "city": "Delhi",
    "lat": 28.61,
    "lon": 77.21,
    "tg_chat_id": 111,
    "consent_at": "2026-12-01T00:00:00+00:00",
    "paused": False,
    "meds": ["BP tablet"],
}


def _patch(monkeypatch, parent=PARENT, existing=None, weather=WEATHER, voice_error=None, weather_error=None):
    state = {"voice": [], "rows": [], "weather_calls": [], "updates": []}
    monkeypatch.setattr(sc.db, "get_parent", lambda pid: parent if parent and parent.get("parent_id") == pid else None)
    monkeypatch.setattr(sc.db, "all_parents", lambda: [parent] if parent else [])
    monkeypatch.setattr(sc.db, "get_checkin", lambda pid, date: existing)
    monkeypatch.setattr(sc.db, "put_checkin", lambda row: state["rows"].append(row))
    monkeypatch.setattr(sc.db, "update_checkin", lambda pid, date, u: state["updates"].append((pid, date, u)))

    def get_weather(lat, lon):
        state["weather_calls"].append((lat, lon))
        if weather_error:
            raise weather_error
        return weather

    monkeypatch.setattr(sc.weather_mod, "get_weather", get_weather)

    def speak(chat_id, text, **kwargs):
        state["voice"].append((chat_id, text, kwargs))
        if voice_error:
            raise voice_error
        return "ogg"

    monkeypatch.setattr(sc.voice, "send_spoken", speak)
    return state


def test_happy_path_sends_voice_and_writes_sent_row(monkeypatch):
    state = _patch(monkeypatch)
    result = sc.send_checkin_for_parent(PARENT, date="2026-12-19")

    assert result["sent"] is True
    assert result["wrote_row"] is True
    assert result["channel"] == "ogg"
    assert result["date"] == "2026-12-19"

    chat_id, text, kwargs = state["voice"][0]
    assert chat_id == 111
    assert text == i18n.render_checkin(PARENT, WEATHER, "2026-12-19")
    assert kwargs["language_code"] == "hi-IN"
    assert kwargs["fallback_text"] == text
    assert state["weather_calls"] == [(28.61, 77.21)]

    row = state["rows"][0]
    assert row["parent_id"] == "papa"
    assert row["date"] == "2026-12-19"
    assert row["status"] == "sent"
    assert row["sent_at"]
    assert row["weather"]["summary"] == "cold, fog"
    assert row["weather"]["temp_c"] == 9.0
    assert row["level"] == "green"
    assert row["flags"] == []
    assert row["nudges_sent"] == []


def test_paused_parent_is_skipped(monkeypatch):
    parent = {**PARENT, "paused": True}
    state = _patch(monkeypatch, parent=parent)
    result = sc.send_checkin_for_parent(parent, date="2026-12-19")
    assert result == {"parent_id": "papa", "sent": False, "reason": "paused"}
    assert state["voice"] == []
    assert state["rows"] == []


def test_no_consent_is_skipped(monkeypatch):
    parent = {**PARENT, "consent_at": None}
    state = _patch(monkeypatch, parent=parent)
    result = sc.send_checkin_for_parent(parent, date="2026-12-19")
    assert result["sent"] is False and result["reason"] == "no_consent"
    assert state["voice"] == []
    assert state["rows"] == []


def test_missing_chat_id_is_skipped(monkeypatch):
    parent = {**PARENT, "tg_chat_id": None}
    state = _patch(monkeypatch, parent=parent)
    result = sc.send_checkin_for_parent(parent, date="2026-12-19")
    assert result["sent"] is False and result["reason"] == "no_chat"
    assert state["voice"] == []
    assert state["rows"] == []


def test_weather_failure_still_sends_checkin(monkeypatch):
    state = _patch(monkeypatch, weather_error=RuntimeError("open-meteo down"))
    result = sc.send_checkin_for_parent(PARENT, date="2026-12-19")
    assert result["sent"] is True
    assert state["voice"][0][1] == i18n.render_checkin(PARENT, {}, "2026-12-19")
    row = state["rows"][0]
    assert row["weather"]["summary"] == ""
    assert row["weather"]["temp_c"] is None


def test_voice_failure_does_not_write_row(monkeypatch):
    state = _patch(monkeypatch, voice_error=RuntimeError("telegram down"))
    result = sc.send_checkin_for_parent(PARENT, date="2026-12-19")
    assert result["sent"] is False and result["reason"] == "send_failed"
    assert state["rows"] == []


def test_text_fallback_still_counts_as_sent(monkeypatch):
    state = _patch(monkeypatch)
    monkeypatch.setattr(sc.voice, "send_spoken", lambda chat_id, text, **kw: "text")
    result = sc.send_checkin_for_parent(PARENT, date="2026-12-19")
    assert result["sent"] is True and result["channel"] == "text"
    assert len(state["rows"]) == 1


def test_existing_replied_row_is_not_overwritten(monkeypatch):
    existing = {"parent_id": "papa", "date": "2026-12-19", "status": "replied", "level": "red"}
    state = _patch(monkeypatch, existing=existing)
    result = sc.send_checkin_for_parent(PARENT, date="2026-12-19")
    assert result["sent"] is True
    assert result["wrote_row"] is False
    assert state["rows"] == []
    assert len(state["voice"]) == 1


def test_existing_sent_row_is_refreshed_with_new_cycle(monkeypatch):
    existing = {
        "parent_id": "papa",
        "date": "2026-12-19",
        "status": "sent",
        "nudges_sent": [{"step": "nudge", "at": "old"}],
        "flags": ["old"],
    }
    state = _patch(monkeypatch, existing=existing)
    result = sc.send_checkin_for_parent(PARENT, date="2026-12-19")
    assert result["wrote_row"] is True
    row = state["rows"][0]
    assert row["status"] == "sent"
    assert row["nudges_sent"] == []
    assert row["flags"] == []


def test_dry_run_does_not_send_or_write(monkeypatch):
    state = _patch(monkeypatch)
    result = sc.send_checkin_for_parent(PARENT, date="2026-12-19", dry_run=True)
    assert result["dry_run"] is True
    assert result["sent"] is False
    assert result["weather"]["summary"] == "cold, fog"
    assert i18n.render_checkin(PARENT, WEATHER, "2026-12-19") == result["text"]
    assert state["voice"] == []
    assert state["rows"] == []


def test_lambda_handler_with_parent_id(monkeypatch):
    state = _patch(monkeypatch)
    result = sc.lambda_handler({"parent_id": "papa", "date": "2026-12-19"}, None)
    assert result["results"][0]["sent"] is True
    assert len(state["rows"]) == 1


def test_lambda_handler_unknown_parent(monkeypatch):
    _patch(monkeypatch)
    result = sc.lambda_handler({"parent_id": "missing"}, None)
    assert result["results"] == [{"parent_id": "missing", "sent": False, "reason": "parent_not_found"}]


def test_lambda_handler_without_parent_id_sweeps_all_parents(monkeypatch):
    state = _patch(monkeypatch)
    result = sc.lambda_handler({}, None)
    assert len(result["results"]) == 1
    assert state["voice"][0][0] == 111


def test_lambda_handler_isolates_one_parent_failure(monkeypatch):
    other = {**PARENT, "parent_id": "mummy", "display_name": "Mummy", "tg_chat_id": 222}
    state = _patch(monkeypatch)
    monkeypatch.setattr(sc.db, "all_parents", lambda: [PARENT, other])

    def flaky_weather(lat, lon):
        state["weather_calls"].append((lat, lon))
        if len(state["weather_calls"]) == 1:
            raise RuntimeError("weather down")
        return WEATHER

    monkeypatch.setattr(sc.weather_mod, "get_weather", flaky_weather)
    calls = {"n": 0}
    original = sc.send_checkin_for_parent

    def flaky(parent, date=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("unexpected")
        return original(parent, date=date)

    monkeypatch.setattr(sc, "send_checkin_for_parent", flaky)
    result = sc.lambda_handler({}, None)
    assert result["results"][0] == {"parent_id": "papa", "sent": False, "reason": "error"}
    assert result["results"][1]["sent"] is True
    assert len(state["rows"]) == 1
