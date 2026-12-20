"""Onboarding and consent helpers (Person A).

Invite code -> parent, Telegram chat -> parent, and child/neighbour linking.
Only a handful of parents exist (under 20), so scans are fine and keep this
module free of extra DynamoDB key assumptions.
"""

from __future__ import annotations

import re

from src.common import db, timeutil

_YES = {
    "haan",
    "han",
    "ha",
    "haa",
    "haanji",
    "yes",
    "yesji",
    "yeah",
    "ji",
    "ji haan",
    "haan ji",
    "haan haan",
    "theek hai",
    "thik hai",
    "ok",
    "okay",
}
_NO = {"nahi", "nahin", "no", "na", "mat", "not"}


def _clean(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", str(text or "").lower())
    return " ".join(cleaned.split())


def is_affirmative(text: str) -> bool:
    """True for a short 'haan' / 'ji haan' / 'yes', never for 'haan nahi'."""
    cleaned = _clean(text)
    if not cleaned:
        return False
    words = cleaned.split()
    if any(word in _NO for word in words):
        return False
    if cleaned in _YES:
        return True
    # "haan main theek hoon" style replies during onboarding, but keep it short
    # so a long symptom sentence containing "haan" is never read as consent.
    return words[0] in {"haan", "han", "ha", "yes"} and len(words) <= 4


def find_parent_by_code(code: str) -> dict | None:
    wanted = str(code or "").strip()
    if not wanted:
        return None
    for parent in db.all_parents():
        if str(parent.get("invite_code") or "") == wanted:
            return parent
    return None


def find_parent_by_chat(chat_id: object) -> dict | None:
    wanted = str(chat_id)
    for parent in db.all_parents():
        if parent.get("tg_chat_id") is not None and str(parent.get("tg_chat_id")) == wanted:
            return parent
    return None


def find_contact_by_chat(chat_id: object) -> dict | None:
    wanted = str(chat_id)
    for contact in db.all_contacts():
        if contact.get("tg_chat_id") is not None and str(contact.get("tg_chat_id")) == wanted:
            return contact
    return None


def link_parent_chat(parent: dict, chat_id: object) -> dict:
    """Store the parent's Telegram chat id after they press Start."""
    db.update_parent(parent["parent_id"], {"tg_chat_id": chat_id})
    updated = dict(parent)
    updated["tg_chat_id"] = chat_id
    return updated


def mark_consent(parent: dict, at: str | None = None) -> str:
    consent_at = at or timeutil.iso_utc()
    db.update_parent(parent["parent_id"], {"consent_at": consent_at})
    return consent_at


def link_contact(
    family_id: str, role: str, chat_id: object, name: str | None = None
) -> dict:
    """Create or update a child/neighbour contact for ``/start child_<code>``."""
    contacts = db.list_contacts(family_id)
    existing = next(
        (
            contact
            for contact in contacts
            if contact.get("role") == role
            and contact.get("tg_chat_id") is not None
            and str(contact.get("tg_chat_id")) == str(chat_id)
        ),
        None,
    )
    if existing is None:
        # Reuse the placeholder contact the seed script made without a chat id.
        existing = next(
            (
                contact
                for contact in contacts
                if contact.get("role") == role and not contact.get("tg_chat_id")
            ),
            None,
        )

    contact_id = (existing or {}).get("contact_id") or f"{role}_{chat_id}"
    default_levels = ["red"] if role == "neighbour" else ["green", "amber", "red"]
    contact = {
        **(existing or {}),
        "family_id": family_id,
        "contact_id": contact_id,
        "role": role,
        "name": (existing or {}).get("name") or name or role.title(),
        "tg_chat_id": chat_id,
        "notify_levels": (existing or {}).get("notify_levels") or default_levels,
        "opted_in": True,
    }
    if role == "child" and not contact.get("dash_token"):
        contact["dash_token"] = (existing or {}).get("dash_token")
    db.put_contact(contact)
    return contact
