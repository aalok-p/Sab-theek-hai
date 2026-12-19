"""Person A: offline end-to-end scenarios 5-11 from the build plan.

Each test wires the real Person A modules (webhook, send_checkin, process_reply,
sweeper) plus Person B's rules/notify to an in-memory store and fake Telegram.
No AWS, Telegram or network access is used.

    5.  no reply -> nudge parent -> child -> child again + neighbour
    6.  Got it from the child stops the ladder
    7.  duplicate webhook update is processed once
    8.  bad/missing webhook secret is rejected with 401
    9.  unclear audio asks once and writes nothing
    10. text reply is processed and stops the ladder
    11. /band pauses check-ins and the ladder; /shuru resumes
"""

import copy
import json
from datetime import datetime, timedelta, timezone

from src.common import db, i18n, notify, telegram, timeutil, voice, weather
from src.common.models import Extraction
from src.process_reply import app as pr
from src.send_checkin import app as sc
from src.sweeper import app as sw
from src.webhook import app as webhook

SECRET = "e2e-secret"
WEATHER = {"temp_c": 9.0, "temp_min_c": 6.0, "summary": "cold, fog", "fog": True, "rain": False}


class Harness:
    def __init__(self, monkeypatch):
        monkeypatch.setenv("TG_SECRET", SECRET)
        monkeypatch.delenv("DEMO_SPEED", raising=False)
        monkeypatch.delenv("ALERT_TOPIC_ARN", raising=False)
        monkeypatch.delenv("DASHBOARD_URL", raising=False)
        monkeypatch.delenv("DASHBOARD_TOKEN", raising=False)

        self.real_now = datetime.now(timezone.utc)
        self.now = self.real_now - timedelta(minutes=30)
        self.date = timeutil.today_ist(self.now)

        self.parents = {
            "papa": {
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
                "invite_code": "abc123",
            }
        }
        self.contacts = {
            "fam1": [
                {
                    "family_id": "fam1",
                    "contact_id": "child_1",
                    "role": "child",
                    "name": "Divya",
                    "tg_chat_id": 222,
                    "notify_levels": ["green", "amber", "red"],
                    "opted_in": True,
                },
                {
                    "family_id": "fam1",
                    "contact_id": "neighbour_1",
                    "role": "neighbour",
                    "name": "Ramesh",
                    "tg_chat_id": 333,
                    "notify_levels": ["red"],
                    "opted_in": True,
                },
            ]
        }
        self.checkins = {}
        self.alerts = {}
        self.updates = set()
        self.messages = []
        self.callbacks = []
        self.emails = []
        self.queue = []
        self.voice_sent = []
        self.audio_transcripts = {}
        self.transcribe_calls = []

        self._install(monkeypatch)

    # -- in-memory db -------------------------------------------------------
    def _install(self, monkeypatch):
        def all_parents():
            return [copy.deepcopy(parent) for parent in self.parents.values()]

        def get_parent(parent_id):
            parent = self.parents.get(parent_id)
            return copy.deepcopy(parent) if parent else None

        def update_parent(parent_id, updates):
            self.parents[parent_id].update(copy.deepcopy(updates))

        def list_contacts(family_id):
            return [copy.deepcopy(c) for c in self.contacts.get(family_id, [])]

        def put_contact(contact):
            family = self.contacts.setdefault(contact["family_id"], [])
            for index, existing in enumerate(family):
                if existing["contact_id"] == contact["contact_id"]:
                    family[index] = copy.deepcopy(contact)
                    return
            family.append(copy.deepcopy(contact))

        def get_checkin(parent_id, date):
            row = self.checkins.get((parent_id, date))
            return copy.deepcopy(row) if row else None

        def put_checkin(row):
            self.checkins[(row["parent_id"], row["date"])] = copy.deepcopy(row)

        def update_checkin(parent_id, date, updates):
            row = self.checkins.setdefault(
                (parent_id, date), {"parent_id": parent_id, "date": date}
            )
            row.update(copy.deepcopy(updates))

        def recent_checkins(parent_id, limit=7):
            rows = [
                copy.deepcopy(row)
                for (pid, _date), row in self.checkins.items()
                if pid == parent_id
            ]
            rows.sort(key=lambda row: row["date"], reverse=True)
            return rows[:limit]

        def put_alert(alert):
            item = copy.deepcopy(alert)
            item.setdefault("sk", f"{item['ts']}#{item['alert_id']}")
            self.alerts[item["sk"]] = item

        def recent_alerts(family_id, limit=10):
            rows = [
                copy.deepcopy(alert)
                for alert in self.alerts.values()
                if alert.get("family_id") == family_id
            ]
            rows.sort(key=lambda alert: alert.get("sk", ""), reverse=True)
            return rows[:limit]

        def update_alert(family_id, sk, updates):
            self.alerts[sk].update(copy.deepcopy(updates))

        def ack_alert(family_id, sk, by, at):
            self.alerts[sk].update({"acked_by": by, "acked_at": at})

        def claim_update(update_id):
            key = str(update_id)
            if key in self.updates:
                return False
            self.updates.add(key)
            return True

        def release_update(update_id):
            self.updates.discard(str(update_id))

        for name, function in {
            "all_parents": all_parents,
            "get_parent": get_parent,
            "update_parent": update_parent,
            "list_contacts": list_contacts,
            "put_contact": put_contact,
            "get_checkin": get_checkin,
            "put_checkin": put_checkin,
            "update_checkin": update_checkin,
            "recent_checkins": recent_checkins,
            "put_alert": put_alert,
            "recent_alerts": recent_alerts,
            "update_alert": update_alert,
            "ack_alert": ack_alert,
            "claim_update": claim_update,
            "release_update": release_update,
        }.items():
            monkeypatch.setattr(db, name, function)

        # -- fake Telegram / Polly / Transcribe / SQS -----------------------
        def send_message(chat_id, text, **kwargs):
            self.messages.append(
                {"chat_id": chat_id, "text": text, "reply_markup": kwargs.get("reply_markup")}
            )
            return {}

        def answer_callback(callback_id, text=""):
            self.callbacks.append((callback_id, text))
            return {}

        def send_spoken(chat_id, text, **kwargs):
            self.voice_sent.append(
                {"chat_id": chat_id, "text": text, "fallback_text": kwargs.get("fallback_text")}
            )
            return "ogg"

        def transcribe_audio(audio, parent_id, date, message_id, media_format="ogg", **kwargs):
            self.transcribe_calls.append((audio, parent_id, date, message_id, media_format))
            return self.audio_transcripts.get(message_id, "")

        def send_email(text):
            self.emails.append(text)
            return True

        def enqueue(payload):
            self.queue.append(copy.deepcopy(payload))

        def invoke_send_checkin(parent_id):
            sc.send_checkin_for_parent(self.parents[parent_id], date=self.date)

        monkeypatch.setattr(telegram, "send_message", send_message)
        monkeypatch.setattr(telegram, "answer_callback", answer_callback)
        monkeypatch.setattr(telegram, "get_file", lambda file_id: f"voice/{file_id}.oga")
        monkeypatch.setattr(telegram, "download_file", lambda path: b"OGGDATA")
        monkeypatch.setattr(voice, "send_spoken", send_spoken)
        monkeypatch.setattr(weather, "get_weather", lambda lat, lon, timeout=8: dict(WEATHER))
        monkeypatch.setattr(
            pr, "analyze", lambda parent, date, text, history: Extraction.empty("clear")
        )
        monkeypatch.setattr(pr.transcribe, "transcribe_and_cleanup", transcribe_audio)
        monkeypatch.setattr(notify, "_send_email", send_email)
        monkeypatch.setattr(webhook, "_enqueue", enqueue)
        monkeypatch.setattr(webhook, "_invoke_send_checkin", invoke_send_checkin)

    # -- helpers ------------------------------------------------------------
    def msg_update(self, update_id, text=None, voice=False, message_id=10, chat_id=111):
        message = {
            "message_id": message_id,
            "date": int(self.now.timestamp()),
            "chat": {"id": chat_id, "type": "private"},
            "from": {"id": chat_id, "first_name": "Papa"},
        }
        if voice:
            message["voice"] = {"file_id": f"voice-{message_id}", "duration": 3}
        if text is not None:
            message["text"] = text
        return {"update_id": update_id, "message": message}

    def post(self, update, secret=SECRET):
        headers = {} if secret is None else {"x-telegram-bot-api-secret-token": secret}
        result = webhook.lambda_handler(
            {"headers": headers, "body": json.dumps(update)}, None
        )
        return result["statusCode"], json.loads(result["body"])

    def send_morning(self):
        result = sc.send_checkin_for_parent(self.parents["papa"], date=self.date)
        self.pin_sent_at()
        return result

    def pin_sent_at(self):
        self.checkins[("papa", self.date)]["sent_at"] = timeutil.iso_utc(self.now)

    def deliver_queue(self):
        records = [
            {"messageId": f"sqs-{index}", "body": json.dumps(payload)}
            for index, payload in enumerate(self.queue)
        ]
        self.queue.clear()
        return pr.lambda_handler({"Records": records}, None)

    def sweep(self, minutes, dry_run=False):
        result = sw.lambda_handler(
            {"now": timeutil.iso_utc(self.now + timedelta(minutes=minutes)), "dry_run": dry_run},
            None,
        )
        return result

    def row(self):
        return self.checkins[("papa", self.date)]

    def texts_to(self, chat_id):
        return [m["text"] for m in self.messages if m["chat_id"] == chat_id]


def test_e2e_05_no_reply_ladder_goes_parent_child_then_neighbour_in_order(monkeypatch):
    h = Harness(monkeypatch)
    parent = h.parents["papa"]

    morning = h.send_morning()
    assert morning["sent"] is True and morning["channel"] == "ogg"
    assert len(h.voice_sent) == 1 and h.voice_sent[0]["chat_id"] == 111
    assert h.row()["status"] == "sent"

    at_2_30 = h.sweep(2.5)["swept"][0]
    assert at_2_30["actions"] == ["nudge"]
    assert h.messages[-1]["chat_id"] == 111
    assert h.messages[-1]["text"] == i18n.render_nudge(parent)

    at_4_30 = h.sweep(4.5)["swept"][0]
    assert at_4_30["actions"] == ["child"]
    child_msgs = [m for m in h.messages if m["chat_id"] == 222]
    assert len(child_msgs) == 1
    assert child_msgs[0]["text"] == i18n.render_child_no_reply("Papa")
    keyboard = child_msgs[0]["reply_markup"]["inline_keyboard"]
    assert keyboard[0][0]["text"] == "Got it"
    assert keyboard[0][0]["callback_data"] == f"ack:fam1:nr-papa-{h.date}-child"
    assert h.texts_to(333) == []  # neighbour is not messaged before +7:00

    at_7_00 = h.sweep(7.0)["swept"][0]
    assert at_7_00["actions"] == ["child_resend", "neighbour"]
    child_texts = h.texts_to(222)
    neighbour_texts = h.texts_to(333)
    assert child_texts == [
        i18n.render_child_no_reply("Papa"),
        i18n.render_child_resend("Papa"),
    ]
    assert neighbour_texts == [i18n.render_neighbour("Papa")]
    # child resend arrives before neighbour
    child_index = next(i for i, m in enumerate(h.messages) if m["chat_id"] == 222 and m["text"] == i18n.render_child_resend("Papa"))
    neighbour_index = next(i for i, m in enumerate(h.messages) if m["chat_id"] == 333)
    assert child_index < neighbour_index
    steps = [step["step"] for step in h.row()["nudges_sent"]]
    assert steps == ["nudge", "child", "neighbour"]
    assert h.row()["status"] == "sent"  # first silent day: not escalated


def test_e2e_06_got_it_from_child_stops_the_ladder(monkeypatch):
    h = Harness(monkeypatch)
    h.send_morning()
    h.sweep(4.5)
    alert = next(
        a for a in h.alerts.values() if a["alert_id"] == f"nr-papa-{h.date}-child"
    )

    status, body = h.post(
        {
            "update_id": 700,
            "callback_query": {
                "id": "cb-1",
                "from": {"first_name": "Divya"},
                "data": f"ack:fam1:{alert['alert_id']}",
            },
        }
    )
    assert status == 200 and body == {"ok": True}
    assert h.alerts[alert["sk"]]["acked_by"] == "Divya"
    assert h.alerts[alert["sk"]]["acked_at"]
    assert h.callbacks[-1][0] == "cb-1" and "acknowledged" in h.callbacks[-1][1]

    messages_before = copy.deepcopy(h.messages)
    result = h.sweep(7.0)["swept"][0]
    assert result["stopped_by_ack"] is True
    assert result["actions"] == []
    assert h.messages == messages_before
    assert h.texts_to(333) == []


def test_e2e_07_duplicate_webhook_processes_one_voice_reply(monkeypatch):
    h = Harness(monkeypatch)
    h.send_morning()
    h.audio_transcripts[42] = "sab theek hai, dawai le li"
    update = h.msg_update(701, voice=True, message_id=42)

    first_status, _ = h.post(update)
    second_status, second_body = h.post(update)

    assert first_status == 200 and second_status == 200
    assert second_body == {"ok": True, "duplicate": True}
    assert len(h.queue) == 1
    assert h.texts_to(111).count(i18n.render_ack()) == 1

    delivered = h.deliver_queue()
    assert delivered["batchItemFailures"] == []
    assert h.transcribe_calls == [(b"OGGDATA", "papa", h.date, 42, "ogg")]
    assert h.row()["status"] == "replied"
    assert h.row()["level"] == "green"
    assert h.texts_to(222) == []  # green reply: no alert to the child
    assert h.checkins.keys() == {("papa", h.date)}

    # Replaying the webhook again still changes nothing.
    h.post(update)
    assert h.queue == []


def test_e2e_08_bad_or_missing_secret_returns_401_and_does_nothing(monkeypatch):
    h = Harness(monkeypatch)
    update = h.msg_update(800, voice=True, message_id=50)
    h.audio_transcripts[50] = "sab theek hai"

    assert h.post(update, secret="wrong")[0] == 401
    assert h.post(update, secret=None)[0] == 401

    assert h.queue == []
    assert h.updates == set()
    assert h.messages == []


def test_e2e_09_unclear_audio_asks_once_and_writes_nothing(monkeypatch):
    h = Harness(monkeypatch)
    h.send_morning()
    row_before = copy.deepcopy(h.row())
    h.audio_transcripts[43] = "   "
    update = h.msg_update(901, voice=True, message_id=43)

    assert h.post(update)[0] == 200
    assert len(h.queue) == 1
    # duplicate replay of the same Telegram update does not enqueue again
    assert h.post(update)[1] == {"ok": True, "duplicate": True}
    assert len(h.queue) == 1

    delivered = h.deliver_queue()
    assert delivered["processed"][0]["status"] == "unclear"
    assert h.texts_to(111).count(i18n.render_unclear()) == 1
    assert h.row() == row_before
    assert h.row()["status"] == "sent"


def test_e2e_10_text_reply_is_processed_and_stops_the_ladder(monkeypatch):
    h = Harness(monkeypatch)
    h.send_morning()
    update = h.msg_update(1001, text="sab theek hai, dawai le li", message_id=44)

    assert h.post(update)[0] == 200
    assert h.queue[0]["transcript"] == "sab theek hai, dawai le li"
    assert h.texts_to(111)[-1] == i18n.render_ack()

    delivered = h.deliver_queue()
    assert delivered["processed"][0]["status"] == "replied"
    assert h.row()["status"] == "replied"
    assert h.row()["level"] == "green"
    assert h.row()["extraction"] is not None

    messages_before = copy.deepcopy(h.messages)
    result = h.sweep(7.0)["swept"][0]
    assert result["skipped"] == "status:replied"
    assert result["actions"] == []
    assert h.messages == messages_before
    assert h.texts_to(222) == [] and h.texts_to(333) == []


def test_e2e_11_band_pauses_checkins_and_ladder_then_shuru_resumes(monkeypatch):
    h = Harness(monkeypatch)
    h.send_morning()

    assert h.post(h.msg_update(1101, text="/band", message_id=45))[0] == 200
    parent = h.parents["papa"]
    assert parent["paused"] is True
    assert i18n.render_pause_ack() in h.texts_to(111)
    assert i18n.render_child_paused(parent) in h.texts_to(222)
    assert h.alerts == {}  # pause is informational, no alert row

    messages_before = copy.deepcopy(h.messages)
    swept = h.sweep(7.0)["swept"][0]
    assert swept["skipped"] == "paused"
    assert swept["actions"] == []
    assert h.messages == messages_before
    assert h.texts_to(333) == []
    # manual / scheduled send while paused is skipped too
    skipped = sc.send_checkin_for_parent(parent, date=h.date)
    assert skipped == {"parent_id": "papa", "sent": False, "reason": "paused"}

    assert h.post(h.msg_update(1102, text="/shuru", message_id=46))[0] == 200
    assert h.parents["papa"]["paused"] is False
    assert i18n.render_resume_ack() in h.texts_to(111)
    assert i18n.render_child_resumed(parent) in h.texts_to(222)
