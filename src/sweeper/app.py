"""sweeper Lambda — OWNED BY PERSON A (no-reply ladder).

Not implemented on this branch. Build plan section 11: EventBridge every 30
minutes (every minute with DEMO_SPEED=60), nudge at +2:30, child message at
+4:30, neighbour at +7:00, ack stops the ladder, each step appended to
nudges_sent so it is idempotent.

Person B's side of the contract already exists:
    src.common.i18n.render_nudge / render_child_no_reply / render_neighbour
    src.common.notify.notify(family_id, level, text, parent=parent)
    src.common.db.update_checkin(parent_id, date, {"nudges_sent": [...]})
"""


def lambda_handler(event, context):  # pragma: no cover - placeholder
    raise NotImplementedError("sweeper is Person A's Lambda; see module docstring")
