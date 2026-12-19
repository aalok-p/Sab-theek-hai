"""dashboard_api token check and payload shape, offline with fakes."""

import json
from unittest.mock import patch

from src.dashboard_api import app as dash


def _contacts():
    return [
        {"role": "child", "dash_token": "good-token", "tg_chat_id": 1, "notify_levels": ["red"]},
    ]


def _call(params, monkeypatch):
    monkeypatch.delenv("STH_OFFLINE", raising=False)
    monkeypatch.delenv("DASHBOARD_TOKEN", raising=False)
    event = {"requestContext": {"http": {"method": "GET"}}, "queryStringParameters": params}
    return dash.lambda_handler(event, None)


def test_wrong_token_is_403(monkeypatch):
    with patch.object(dash.db, "list_contacts", lambda _f: _contacts()):
        result = _call({"family": "fam1", "k": "wrong"}, monkeypatch)
    assert result["statusCode"] == 403
    assert json.loads(result["body"]) == {"error": "forbidden"}


def test_missing_token_is_403(monkeypatch):
    with patch.object(dash.db, "list_contacts", lambda _f: _contacts()):
        result = _call({"family": "fam1"}, monkeypatch)
    assert result["statusCode"] == 403


def test_correct_token_returns_the_week_and_cors(monkeypatch):
    rows = [
        {
            "parent_id": "papa",
            "date": "2026-12-19",
            "status": "replied",
            "level": "amber",
            "flags": ["amber_meds_2_of_7"],
            "weather": {"temp_c": 9.0, "summary": "cold, fog"},
            "extraction": {
                "mood": "neutral",
                "meds_taken": "no",
                "symptoms": [{"kind": "dizziness", "stated_directly": False}],
                "one_line_summary": "Said he was fine, hinted dizziness.",
            },
            "evidence": ["Said he was fine, hinted dizziness."],
        }
    ]
    with patch.object(dash.db, "list_contacts", lambda _f: _contacts()), \
         patch.object(dash.db, "parents_for_family",
                      lambda _f: [{"parent_id": "papa", "display_name": "Papa", "city": "Belagavi"}]), \
         patch.object(dash.db, "recent_checkins", lambda _p, _n: rows), \
         patch.object(dash.db, "recent_alerts", lambda _f, _n: []):
        result = _call({"family": "fam1", "k": "good-token"}, monkeypatch)

    assert result["statusCode"] == 200
    assert result["headers"]["Cache-Control"] == "max-age=15"
    assert "Access-Control-Allow-Origin" in result["headers"]
    body = json.loads(result["body"])
    assert body["parent"] == {"name": "Papa", "city": "Belagavi"}
    assert body["today"]["level"] == "amber"
    assert body["days"][0]["symptoms"] == [{"kind": "dizziness", "stated_directly": False}]
    assert body["days"][0]["meds_taken"] == "no"


def test_offline_env_serves_mock(monkeypatch):
    monkeypatch.setenv("STH_OFFLINE", "1")
    result = dash.lambda_handler(
        {"requestContext": {"http": {"method": "GET"}}, "queryStringParameters": {}}, None
    )
    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert len(body["days"]) == 7


def test_options_is_200(monkeypatch):
    result = dash.lambda_handler({"requestContext": {"http": {"method": "OPTIONS"}}}, None)
    assert result["statusCode"] == 200
