"""DynamoDB helpers.

Five small on-demand tables (build plan section 7):

parents        pk parent_id
family_contacts pk family_id, sk contact_id
checkins       pk parent_id, sk date
alerts         pk family_id, sk ts#alert_id
updates_seen   pk update_id, TTL 24h (Telegram dedupe)

Only this module knows the key names, so a rename stays in one place.
"""

from __future__ import annotations

import logging
import os
import time
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Attr, Key

from src.common import timeutil

logger = logging.getLogger(__name__)

_resource = None


def _dynamo():
    global _resource
    if _resource is None:
        _resource = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION"))
    return _resource


def _table(env_name: str):
    name = os.environ.get(env_name)
    if not name:
        raise RuntimeError(f"{env_name} is not set; refusing to use a default table name")
    return _dynamo().Table(name)


def checkins_table():
    return _table("TABLE_CHECKINS")


def parents_table():
    return _table("TABLE_PARENTS")


def contacts_table():
    return _table("TABLE_CONTACTS")


def alerts_table():
    return _table("TABLE_ALERTS")


def updates_table():
    return _table("TABLE_UPDATES")


def app_chat_table():
    return _table("TABLE_APP_CHAT")


def families_table():
    return _table("TABLE_FAMILIES")


def child_auth_table():
    return _table("TABLE_CHILD_AUTH")


# ---------------------------------------------------------------------------
# Decimal <-> plain conversion (DynamoDB does not accept floats)
# ---------------------------------------------------------------------------


def to_dynamo(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {
            key: to_dynamo(item)
            for key, item in value.items()
            if item is not None
        }
    if isinstance(value, list):
        return [to_dynamo(item) for item in value if item is not None]
    return value


def from_dynamo(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {key: from_dynamo(item) for key, item in value.items()}
    if isinstance(value, list):
        return [from_dynamo(item) for item in value]
    return value


def ttl_seconds(days: int = 30) -> int:
    return int(time.time()) + days * 86400


# ---------------------------------------------------------------------------
# parents
# ---------------------------------------------------------------------------


def get_parent(parent_id: str) -> dict | None:
    response = parents_table().get_item(Key={"parent_id": parent_id})
    item = response.get("Item")
    return from_dynamo(item) if item else None


def put_parent(parent: dict) -> None:
    parents_table().put_item(Item=to_dynamo(parent))


def update_parent(parent_id: str, updates: dict) -> None:
    updates = {key: value for key, value in updates.items() if value is not None}
    names = {}
    values = {}
    parts = []
    for index, (key, value) in enumerate(updates.items()):
        names[f"#f{index}"] = key
        values[f":v{index}"] = to_dynamo(value)
        parts.append(f"#f{index} = :v{index}")
    if not parts:
        return
    parents_table().update_item(
        Key={"parent_id": parent_id},
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def parents_for_family(family_id: str) -> list[dict]:
    items: list[dict] = []
    kwargs: dict[str, Any] = {
        "FilterExpression": Key("family_id").eq(family_id)
    }
    while True:
        response = parents_table().scan(**kwargs)
        items.extend(response.get("Items", []))
        last = response.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last
    return [from_dynamo(item) for item in items]


def all_parents() -> list[dict]:
    """For the 8 PM summary and the sweeper: under 20 items, a scan is fine."""
    items: list[dict] = []
    kwargs: dict[str, Any] = {}
    while True:
        response = parents_table().scan(**kwargs)
        items.extend(response.get("Items", []))
        last = response.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last
    return [from_dynamo(item) for item in items]


# ---------------------------------------------------------------------------
# family_contacts
# ---------------------------------------------------------------------------


def list_contacts(family_id: str) -> list[dict]:
    response = contacts_table().query(
        KeyConditionExpression=Key("family_id").eq(family_id)
    )
    return [from_dynamo(item) for item in response.get("Items", [])]


def all_contacts() -> list[dict]:
    """Find a linked child by Telegram chat; small deployments make a scan fine."""
    items: list[dict] = []
    kwargs: dict[str, Any] = {}
    while True:
        response = contacts_table().scan(**kwargs)
        items.extend(response.get("Items", []))
        last = response.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last
    return [from_dynamo(item) for item in items]


def get_contact(family_id: str, contact_id: str) -> dict | None:
    response = contacts_table().get_item(
        Key={"family_id": family_id, "contact_id": contact_id}
    )
    item = response.get("Item")
    return from_dynamo(item) if item else None


def put_contact(contact: dict) -> None:
    contacts_table().put_item(Item=to_dynamo(contact))


# ---------------------------------------------------------------------------
# checkins
# ---------------------------------------------------------------------------


def get_checkin(parent_id: str, date: str) -> dict | None:
    response = checkins_table().get_item(
        Key={"parent_id": parent_id, "date": date}
    )
    item = response.get("Item")
    return from_dynamo(item) if item else None


def recent_checkins(parent_id: str, limit: int = 7) -> list[dict]:
    """Newest first, exactly the access pattern the dashboard uses."""
    response = checkins_table().query(
        KeyConditionExpression=Key("parent_id").eq(parent_id),
        ScanIndexForward=False,
        Limit=limit,
    )
    return [from_dynamo(item) for item in response.get("Items", [])]


def put_checkin(checkin: dict) -> None:
    item = dict(checkin)
    item.setdefault("ttl", ttl_seconds(30))
    checkins_table().put_item(Item=to_dynamo(item))


def update_checkin(parent_id: str, date: str, updates: dict) -> None:
    updates = {key: value for key, value in updates.items() if value is not None}
    names = {}
    values = {}
    parts = []
    for index, (key, value) in enumerate(updates.items()):
        names[f"#f{index}"] = key
        values[f":v{index}"] = to_dynamo(value)
        parts.append(f"#f{index} = :v{index}")
    checkins_table().update_item(
        Key={"parent_id": parent_id, "date": date},
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


# ---------------------------------------------------------------------------
# alerts
# ---------------------------------------------------------------------------


def put_alert(alert: dict) -> None:
    item = dict(alert)
    item.setdefault("sk", f"{item['ts']}#{item['alert_id']}")
    item.setdefault("ttl", ttl_seconds(30))
    alerts_table().put_item(Item=to_dynamo(item))


def recent_alerts(family_id: str, limit: int = 10) -> list[dict]:
    response = alerts_table().query(
        KeyConditionExpression=Key("family_id").eq(family_id),
        ScanIndexForward=False,
        Limit=limit,
    )
    return [from_dynamo(item) for item in response.get("Items", [])]


def alert_by_id(family_id: str, alert_id: str) -> dict | None:
    kwargs: dict[str, Any] = {
        "FilterExpression": Attr("alert_id").eq(alert_id)
    }
    while True:
        response = alerts_table().query(
            KeyConditionExpression=Key("family_id").eq(family_id),
            **kwargs,
        )
        for item in response.get("Items", []):
            parsed = from_dynamo(item)
            if parsed.get("alert_id") == alert_id:
                return parsed
        last = response.get("LastEvaluatedKey")
        if not last:
            return None
        kwargs["ExclusiveStartKey"] = last


def update_alert(family_id: str, sk: str, updates: dict) -> None:
    names = {}
    values = {}
    parts = []
    for index, (key, value) in enumerate(updates.items()):
        names[f"#f{index}"] = key
        values[f":v{index}"] = to_dynamo(value)
        parts.append(f"#f{index} = :v{index}")
    alerts_table().update_item(
        Key={"family_id": family_id, "sk": sk},
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def ack_alert(family_id: str, sk: str, by: str, at: str) -> None:
    alerts_table().update_item(
        Key={"family_id": family_id, "sk": sk},
        UpdateExpression="SET acked_by = :by, acked_at = :at",
        ExpressionAttributeValues={":by": by, ":at": at},
    )


# ---------------------------------------------------------------------------
# updates_seen (Telegram dedupe)
# ---------------------------------------------------------------------------


def claim_update(update_id: int) -> bool:
    """True the first time Telegram sends an update, False on a retry."""
    try:
        updates_table().put_item(
            Item={"update_id": str(update_id), "ttl": ttl_seconds(1)},
            ConditionExpression="attribute_not_exists(update_id)",
        )
        return True
    except updates_table().meta.client.exceptions.ConditionalCheckFailedException:
        return False


def release_update(update_id: int) -> None:
    """Forget a claimed update after a downstream failure so Telegram can retry."""
    updates_table().delete_item(Key={"update_id": str(update_id)})

def get_family(family_id: str) -> dict | None:
    response = families_table().get_item(Key={"family_id": family_id})
    item = response.get("Item")
    return from_dynamo(item) if item else None


def put_family(family: dict) -> None:
    families_table().put_item(Item=to_dynamo(family))


def update_family(family_id: str, updates: dict) -> None:
    names = {}
    values = {}
    parts = []
    for index, (key, value) in enumerate(updates.items()):
        names[f"#f{index}"] = key
        values[f":v{index}"] = to_dynamo(value)
        parts.append(f"#f{index} = :v{index}")
    if not parts:
        return
    families_table().update_item(
        Key={"family_id": family_id},
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def get_child_auth(google_sub: str) -> dict | None:
    response = child_auth_table().get_item(Key={"google_sub": google_sub})
    item = response.get("Item")
    return from_dynamo(item) if item else None


def claim_child_auth(google_sub: str, family_id: str, email: str = "") -> bool:
    item = {
        "google_sub": google_sub,
        "family_id": family_id,
        "email": email,
        "created_at": timeutil.iso_utc(),
    }
    try:
        child_auth_table().put_item(
            Item=to_dynamo(item),
            ConditionExpression="attribute_not_exists(google_sub)",
        )
        return True
    except child_auth_table().meta.client.exceptions.ConditionalCheckFailedException:
        return False


def delete_child_auth(google_sub: str) -> None:
    child_auth_table().delete_item(Key={"google_sub": google_sub})


def delete_parent(parent_id: str) -> None:
    parents_table().delete_item(Key={"parent_id": parent_id})


def delete_contact(family_id: str, contact_id: str) -> None:
    contacts_table().delete_item(
        Key={"family_id": family_id, "contact_id": contact_id}
    )


# ---------------------------------------------------------------------------
# app chat messages
# ---------------------------------------------------------------------------


def put_chat_message(message: dict) -> None:
    item = dict(message)
    item.setdefault("ttl", ttl_seconds(60))
    app_chat_table().put_item(Item=to_dynamo(item))


def list_chat_messages(parent_id: str, audience: str | None = None, limit: int = 50) -> list[dict]:
    kwargs = {
        "KeyConditionExpression": Key("parent_id").eq(parent_id),
        "ScanIndexForward": False,
        "Limit": limit * 2 if audience else limit,
    }
    if audience:
        kwargs["FilterExpression"] = Attr("audience").eq(audience)
    response = app_chat_table().query(**kwargs)
    messages = [from_dynamo(item) for item in response.get("Items", [])]
    messages.reverse()
    return messages[-limit:]
