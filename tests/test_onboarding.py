"""Person A: consent/onboarding helpers and IST date handling."""

from datetime import datetime, timezone

from src.common import onboarding, timeutil

PARENT = {
    "parent_id": "papa",
    "family_id": "fam1",
    "display_name": "Papa",
    "tg_chat_id": 111,
    "invite_code": "abc123",
    "checkin_time": "07:30",
    "tz": "Asia/Kolkata",
}


def test_ist_date_flips_after_utc_evening():
    # 19:00 UTC on 19 Dec is 00:30 IST on 20 Dec
    moment = datetime(2026, 12, 19, 19, 0, tzinfo=timezone.utc)
    assert timeutil.today_ist(moment) == "2026-12-20"
    assert timeutil.date_from_timestamp(moment.timestamp()) == "2026-12-20"


def test_parse_iso_handles_z_and_naive_and_garbage():
    parsed = timeutil.parse_iso("2026-12-19T02:00:00Z")
    assert parsed == datetime(2026, 12, 19, 2, 0, tzinfo=timezone.utc)
    naive = timeutil.parse_iso("2026-12-19T02:00:00")
    assert naive == datetime(2026, 12, 19, 2, 0, tzinfo=timezone.utc)
    assert timeutil.parse_iso("not-a-date") is None
    assert timeutil.parse_iso(None) is None


def test_affirmative_words_and_negations():
    for text in ("haan", "Haan!", "haan ji", "ji haan", "yes", "theek hai", "ok"):
        assert onboarding.is_affirmative(text) is True, text
    for text in ("nahi", "haan nahi", "no", "", "mujhe chakkar aa raha hai"):
        assert onboarding.is_affirmative(text) is False, text
    # A long symptom sentence that happens to start with "haan" is not consent.
    assert onboarding.is_affirmative("haan mujhe seene mein dard hai aur saans phool rahi hai") is False


def test_find_parent_by_code_and_chat(monkeypatch):
    monkeypatch.setattr(onboarding.db, "all_parents", lambda: [PARENT])
    assert onboarding.find_parent_by_code("abc123")["parent_id"] == "papa"
    assert onboarding.find_parent_by_code("nope") is None
    assert onboarding.find_parent_by_chat(111)["parent_id"] == "papa"
    assert onboarding.find_parent_by_chat("111")["parent_id"] == "papa"
    assert onboarding.find_parent_by_chat(999) is None


def test_link_parent_chat_and_consent(monkeypatch):
    updates = []
    monkeypatch.setattr(onboarding.db, "update_parent", lambda pid, values: updates.append((pid, values)))
    linked = onboarding.link_parent_chat(PARENT, 555)
    assert linked["tg_chat_id"] == 555
    assert updates == [("papa", {"tg_chat_id": 555})]
    at = onboarding.mark_consent(PARENT, at="2026-12-19T02:00:00+00:00")
    assert at == "2026-12-19T02:00:00+00:00"
    assert updates[-1] == ("papa", {"consent_at": "2026-12-19T02:00:00+00:00"})


def test_link_contact_reuses_placeholder_child(monkeypatch):
    existing = {
        "family_id": "fam1",
        "contact_id": "child_1",
        "role": "child",
        "name": "Divya",
        "tg_chat_id": None,
        "notify_levels": ["green", "amber", "red"],
        "opted_in": True,
        "dash_token": "tok",
    }
    saved = []
    monkeypatch.setattr(onboarding.db, "list_contacts", lambda _f: [existing])
    monkeypatch.setattr(onboarding.db, "put_contact", lambda contact: saved.append(contact))
    contact = onboarding.link_contact("fam1", "child", 222, name="Divya")
    assert contact["contact_id"] == "child_1"
    assert contact["tg_chat_id"] == 222
    assert contact["dash_token"] == "tok"
    assert saved == [contact]


def test_link_contact_creates_new_neighbour_with_red_only(monkeypatch):
    saved = []
    monkeypatch.setattr(onboarding.db, "list_contacts", lambda _f: [])
    monkeypatch.setattr(onboarding.db, "put_contact", lambda contact: saved.append(contact))
    contact = onboarding.link_contact("fam1", "neighbour", 333, name="Ramesh")
    assert contact["contact_id"] == "neighbour_333"
    assert contact["notify_levels"] == ["red"]
    assert contact["opted_in"] is True
    assert saved == [contact]
