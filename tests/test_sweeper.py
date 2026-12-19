"""Person A: sweeper ladder, idempotency, Got it, second silent day, demo speed."""

import copy
from datetime import datetime, timedelta, timezone

from src.common import i18n, timeutil
from src.sweeper import app as sw

NOW = datetime(2026, 12, 19, 6, 0, tzinfo=timezone.utc)  # 11:30 IST, 19 Dec
TODAY = "2026-12-19"
YESTERDAY = "2026-12-18"

PARENT = {
    "parent_id": "papa",
    "family_id": "fam1",
    "display_name": "Papa",
    "name": "Papa",
    "tg_chat_id": 111,
    "consent_at": "2026-12-01T00:00:00+00:00",
    "paused": False,
}

CHILD = {
    "family_id": "fam1",
    "contact_id": "child_1",
    "role": "child",
    "name": "Divya",
    "tg_chat_id": 222,
    "notify_levels": ["green", "amber", "red"],
    "opted_in": True,
}

NEIGHBOUR = {
    "family_id": "fam1",
    "contact_id": "neighbour_1",
    "role": "neighbour",
    "name": "Ramesh",
    "tg_chat_id": 333,
    "notify_levels": ["red"],
    "opted_in": True,
}


class FakeStore:
    def __init__(self, rows=None, contacts=None, alerts=None, parents=None):
        self.rows = rows or {}
        self.contacts = [CHILD, NEIGHBOUR] if contacts is None else contacts
        self.alerts = alerts or []
        self.parents = [PARENT] if parents is None else parents
        self.updates = []
        self.notified = []
        self.sent = []
        self.resend_calls = []

    def install(self, monkeypatch):
        monkeypatch.setattr(sw.db, "get_checkin", lambda pid, date: self.rows.get((pid, date)))
        monkeypatch.setattr(sw.db, "update_checkin", self.update_checkin)
        monkeypatch.setattr(sw.db, "recent_alerts", lambda fam, limit=25: list(self.alerts))
        monkeypatch.setattr(sw.db, "list_contacts", lambda fam: list(self.contacts))
        monkeypatch.setattr(sw.db, "all_parents", lambda: list(self.parents))
        monkeypatch.setattr(sw.notify, "notify", self.notify)
        monkeypatch.setattr(sw.notify, "resend_unacked", self.resend_unacked)
        monkeypatch.setattr(sw.telegram, "send_message", self.send_message)

    def update_checkin(self, parent_id, date, updates):
        self.updates.append(copy.deepcopy((parent_id, date, updates)))
        row = self.rows.setdefault((parent_id, date), {"parent_id": parent_id, "date": date})
        row.update(copy.deepcopy(updates))

    def notify(self, family_id, level, text, **kwargs):
        self.notified.append({"family_id": family_id, "level": level, "text": text, **kwargs})
        return ["telegram:child"]

    def resend_unacked(self, family_id, **kwargs):
        self.resend_calls.append((family_id, kwargs))
        return ["resent"]

    def send_message(self, chat_id, text, **kwargs):
        self.sent.append((chat_id, text))


def _store(minutes_ago=0.0, *, sent_at=None, status="sent", yesterday=None, alerts=None, contacts=None):
    sent_at = sent_at or (NOW - timedelta(minutes=minutes_ago))
    rows = {("papa", TODAY): {"parent_id": "papa", "date": TODAY, "status": status, "sent_at": timeutil.iso_utc(sent_at), "nudges_sent": []}}
    if yesterday is not None:
        rows[("papa", YESTERDAY)] = yesterday
    return FakeStore(rows=rows, alerts=alerts, contacts=contacts)


def test_no_checkin_row_means_nothing_to_sweep(monkeypatch):
    store = FakeStore(rows={})
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert result["skipped"] == "no_checkin"
    assert result["actions"] == []
    assert store.sent == [] and store.notified == []


def test_paused_and_unconsented_parents_are_skipped(monkeypatch):
    store = _store(10)
    store.install(monkeypatch)
    paused = {**PARENT, "paused": True}
    assert sw.sweep_parent(paused, now=NOW, speed=1)["skipped"] == "paused"
    no_consent = {**PARENT, "consent_at": None}
    assert sw.sweep_parent(no_consent, now=NOW, speed=1)["skipped"] == "no_consent"
    assert store.sent == [] and store.notified == []


def test_replied_or_escalated_checkin_is_skipped(monkeypatch):
    for status in ("replied", "replied_unclear", "escalated", "no_reply"):
        store = _store(10, status=status)
        store.install(monkeypatch)
        result = sw.sweep_parent(PARENT, now=NOW, speed=1)
        if status == "no_reply":
            # no_reply is still a silent day and can continue the ladder
            assert result["actions"] == ["nudge", "child", "child_resend", "neighbour"]
        else:
            assert result["skipped"] == f"status:{status}"
            assert result["actions"] == []


def test_before_2_30_nothing_happens(monkeypatch):
    store = _store(2.4)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert result["actions"] == []
    assert store.sent == [] and store.notified == [] and store.updates == []


def test_at_2_30_parent_gets_nudge_and_step_is_persisted(monkeypatch):
    store = _store(2.5)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)

    assert result["actions"] == ["nudge"]
    assert store.sent == [(111, i18n.render_nudge(PARENT))]
    assert store.notified == []
    assert len(store.updates) == 1
    steps = store.rows[("papa", TODAY)]["nudges_sent"]
    assert [step["step"] for step in steps] == ["nudge"]
    assert steps[0]["at"]


def test_at_4_30_child_is_messaged_with_got_it_button_after_nudge(monkeypatch):
    store = _store(4.6)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)

    assert result["actions"] == ["nudge", "child"]
    assert store.sent == [(111, i18n.render_nudge(PARENT))]
    assert len(store.notified) == 1
    alert = store.notified[0]
    assert alert["family_id"] == "fam1"
    assert alert["level"] == "amber"
    assert alert["text"] == i18n.render_child_no_reply("Papa")
    assert alert["alert_id"] == "nr-papa-2026-12-19-child"
    assert alert["buttons"] is True
    assert alert["store_alert"] is True
    assert alert["email"] is False
    steps = [step["step"] for step in store.rows[("papa", TODAY)]["nudges_sent"]]
    assert steps == ["nudge", "child"]


def test_already_recorded_nudge_is_not_sent_again(monkeypatch):
    store = _store(5.0)
    store.rows[("papa", TODAY)]["nudges_sent"] = [{"step": "nudge", "at": "2026-12-19T10:57:30+00:00"}]
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert result["actions"] == ["child"]
    assert store.sent == []
    assert len(store.notified) == 1


def test_at_7_00_child_resend_then_neighbour_in_order(monkeypatch):
    store = _store(7.1)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)

    assert result["actions"] == ["nudge", "child", "child_resend", "neighbour"]
    # nudge parent, child resend via notify, neighbour direct message
    assert store.sent == [(111, i18n.render_nudge(PARENT)), (333, i18n.render_neighbour("Papa"))]
    assert [a["level"] for a in store.notified] == ["amber", "amber"]
    assert store.notified[0]["text"] == i18n.render_child_no_reply("Papa")
    assert store.notified[1]["text"] == i18n.render_child_resend("Papa")
    assert store.notified[1]["alert_id"] == "nr-papa-2026-12-19-child-resend"
    assert store.notified[1]["buttons"] is True
    steps = [step["step"] for step in store.rows[("papa", TODAY)]["nudges_sent"]]
    assert steps == ["nudge", "child", "neighbour"]


def test_second_run_at_same_time_is_idempotent(monkeypatch):
    store = _store(7.1)
    store.install(monkeypatch)
    first = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert first["actions"] == ["nudge", "child", "child_resend", "neighbour"]
    sent_before = list(store.sent)
    notified_before = list(store.notified)

    second = sw.sweep_parent(PARENT, now=NOW, speed=1)

    assert second["actions"] == []
    assert store.sent == sent_before
    assert store.notified == notified_before


def test_got_it_from_child_stops_ladder(monkeypatch):
    store = _store(5.0)
    store.install(monkeypatch)
    first = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert first["actions"] == ["nudge", "child"]
    sent_after_child = list(store.sent)
    notified_after_child = list(store.notified)

    # Child taps "Got it" on the amber alert one minute later.
    store.alerts = [
        {
            "family_id": "fam1",
            "alert_id": "nr-papa-2026-12-19-child",
            "acked_by": "Divya",
            "acked_at": timeutil.iso_utc(NOW + timedelta(minutes=1)),
        }
    ]
    result = sw.sweep_parent(PARENT, now=NOW + timedelta(minutes=3), speed=1)

    assert result["stopped_by_ack"] is True
    assert result["actions"] == []
    assert store.sent == sent_after_child
    assert store.notified == notified_after_child


def test_old_ack_before_checkin_sent_does_not_stop_ladder(monkeypatch):
    store = _store(5.0)
    store.alerts = [
        {
            "family_id": "fam1",
            "alert_id": "old",
            "acked_by": "Divya",
            "acked_at": timeutil.iso_utc(NOW - timedelta(hours=24)),
        }
    ]
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert result["actions"] == ["nudge", "child"]


def test_opted_out_neighbour_is_not_messaged(monkeypatch):
    opted_out = {**NEIGHBOUR, "opted_in": False}
    store = _store(7.1, contacts=[CHILD, opted_out])
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert result["actions"] == ["nudge", "child", "child_resend"]
    assert (333, i18n.render_neighbour("Papa")) not in store.sent


def test_second_silent_day_sends_red_alert_and_escalates(monkeypatch):
    yesterday_row = {
        "parent_id": "papa",
        "date": YESTERDAY,
        "status": "sent",
        "sent_at": "2026-12-18T02:00:00+00:00",
        "nudges_sent": [{"step": "nudge", "at": "x"}],
    }
    store = _store(7.1, yesterday=yesterday_row)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)

    assert result["actions"][-1] == "red_second_day"
    red = [a for a in store.notified if a["level"] == "red"]
    assert len(red) == 1
    assert red[0]["text"] == i18n.render_second_day_red(PARENT)
    assert "two days" in red[0]["text"]
    assert red[0]["alert_id"] == "nr-papa-2026-12-19-day2"
    assert red[0]["store_alert"] is True
    assert red[0]["buttons"] is True
    assert store.rows[("papa", TODAY)]["status"] == "escalated"
    steps = [step["step"] for step in store.rows[("papa", TODAY)]["nudges_sent"]]
    assert steps == ["nudge", "child", "neighbour", "red_second_day"]

    # already escalated -> later runs do nothing
    again = sw.sweep_parent(PARENT, now=NOW + timedelta(minutes=30), speed=1)
    assert again["skipped"] == "status:escalated"


def test_yesterday_replied_does_not_trigger_second_day_red(monkeypatch):
    yesterday_row = {"parent_id": "papa", "date": YESTERDAY, "status": "replied", "sent_at": "x"}
    store = _store(7.1, yesterday=yesterday_row)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert "red_second_day" not in result["actions"]
    assert [a["level"] for a in store.notified] == ["amber", "amber"]
    assert store.rows[("papa", TODAY)]["status"] == "sent"


def test_no_yesterday_row_does_not_trigger_second_day_red(monkeypatch):
    store = _store(7.1, yesterday=None)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert "red_second_day" not in result["actions"]


def test_demo_speed_60_divides_intervals(monkeypatch):
    # 3 real seconds at DEMO_SPEED=60 == 3 effective minutes: nudge only.
    store = _store(sent_at=NOW - timedelta(seconds=3))
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=60)
    assert result["effective_minutes"] == 3.0
    assert result["actions"] == ["nudge"]

    # 5 real seconds == 5 effective minutes: nudge + child.
    store5 = _store(sent_at=NOW - timedelta(seconds=5))
    store5.install(monkeypatch)
    result5 = sw.sweep_parent(PARENT, now=NOW, speed=60)
    assert result5["effective_minutes"] == 5.0
    assert result5["actions"] == ["nudge", "child"]

    # 7.1 real seconds? keep it simple: 8 real seconds == 8 effective minutes.
    store8 = _store(sent_at=NOW - timedelta(seconds=8))
    store8.install(monkeypatch)
    assert sw.sweep_parent(PARENT, now=NOW, speed=60)["actions"] == [
        "nudge",
        "child",
        "child_resend",
        "neighbour",
    ]


def test_dry_run_reports_due_steps_without_side_effects(monkeypatch):
    store = _store(7.1)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1, dry_run=True)
    assert result["dry_run"] is True
    assert result["actions"] == ["nudge", "child", "child_resend", "neighbour"]
    assert store.sent == [] and store.notified == [] and store.updates == []


def test_dry_run_includes_second_day_red(monkeypatch):
    yesterday_row = {"parent_id": "papa", "date": YESTERDAY, "status": "no_reply"}
    store = _store(7.1, yesterday=yesterday_row)
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=1, dry_run=True)
    assert result["actions"][-1] == "red_second_day"
    assert store.rows[("papa", TODAY)]["status"] == "sent"


def test_missing_child_contact_does_not_record_child_step(monkeypatch):
    store = _store(5.0, contacts=[])
    monkeypatch.setattr(sw.notify, "notify", lambda *a, **k: [])
    store.install(monkeypatch)
    # re-install the empty notify after store.install overwrote it
    monkeypatch.setattr(sw.notify, "notify", lambda *a, **k: [])
    result = sw.sweep_parent(PARENT, now=NOW, speed=1)
    assert result["actions"] == ["nudge"]
    steps = [step["step"] for step in store.rows[("papa", TODAY)]["nudges_sent"]]
    assert steps == ["nudge"]


def test_demo_speed_60_sends_near_instant_parent_messages(monkeypatch):
    """The parent nudge goes out within seconds at demo speed."""

    class DemoTelegram:
        def __init__(self):
            self.sent = []

        def send_message(self, chat_id, text, **kwargs):
            self.sent.append((chat_id, text))

    tg = DemoTelegram()
    monkeypatch.setattr(sw.telegram, "send_message", tg.send_message)
    store = _store(sent_at=NOW - timedelta(seconds=3))
    store.install(monkeypatch)
    result = sw.sweep_parent(PARENT, now=NOW, speed=60)
    assert result["effective_minutes"] == 3.0
    assert store.sent == [(111, i18n.render_nudge(PARENT))]


def test_lambda_handler_sweeps_and_calls_resend_unacked_per_family(monkeypatch):
    monkeypatch.setenv("DEMO_SPEED", "60")
    store = _store(sent_at=NOW - timedelta(seconds=3))
    store.install(monkeypatch)

    result = sw.lambda_handler({"now": timeutil.iso_utc(NOW)}, None)

    assert result["swept"][0]["actions"] == ["nudge"]
    assert result["resent"] == {"fam1": ["resent"]}
    assert len(store.resend_calls) == 1
    family_id, kwargs = store.resend_calls[0]
    assert family_id == "fam1"
    assert kwargs["minutes"] == 0.25  # 15 min / 60
    assert kwargs["now"] == NOW
    assert kwargs["dry_run"] is False


def test_lambda_handler_resends_once_per_family_not_per_parent(monkeypatch):
    other = {**PARENT, "parent_id": "mummy", "display_name": "Mummy", "tg_chat_id": 444}
    store = _store(sent_at=NOW - timedelta(seconds=3), contacts=[])
    store.parents = [PARENT, other]
    store.install(monkeypatch)

    result = sw.lambda_handler({"now": timeutil.iso_utc(NOW), "dry_run": True}, None)

    assert len(result["swept"]) == 2
    assert len(store.resend_calls) == 1
    assert store.resend_calls[0][1]["dry_run"] is True
    assert store.sent == [] and store.notified == []
