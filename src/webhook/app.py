"""webhook Lambda — OWNED BY PERSON A (parent-voice loop).

Not implemented on this branch. Build plan section 9:
verify X-Telegram-Bot-Api-Secret-Token, dedupe update_id via db.claim_update,
route /start /band /shuru /checkin, voice -> SQS reply-queue, text -> SQS with
the text as transcript, send the parent "Sun liya, dhanyavaad."
(i18n.render_ack) and return 200 immediately.
"""


def lambda_handler(event, context):  # pragma: no cover - placeholder
    raise NotImplementedError("webhook is Person A's Lambda; see module docstring")
