# Person A handoff — wiring Person B's modules

> **Status on branch `person-a`: implemented.** `src/webhook/app.py`,
> `src/send_checkin/app.py`, `src/sweeper/app.py`, the extended
> `src/process_reply/app.py`, `src/common/{onboarding,voice,transcribe,timeutil}.py`,
> `template.yaml`, `samconfig.toml` and the Person A tests are in the repo.
> This document is kept as the integration reference from Person B to Person A.

Everything Person B owns is merged in this repo. The three parent-side Lambdas
(`send_checkin`, `webhook`, `sweeper`) and the orchestrating reply path use
these contracts; all keys and DynamoDB access stay behind `src/common/db.py`.

## 1. `process_reply` — `analyze()` is ready

Already wired in `src/process_reply/app.py`; nothing for you to change if you
use that file as-is. Contract:

```python
from agent.agent import analyze

extraction = analyze(parent, date, transcript, history)
# parent:    dict with display_name, language (e.g. "hi-IN")
# date:      "YYYY-MM-DD"
# transcript: str, in memory only — never log or store it
# history:   list of previous Extraction dicts, oldest first, up to 7
# returns:   Extraction (Pydantic)
```

`analyze()` uses Strands + Bedrock (`MODEL_ID`, or SSM
`/sth/bedrock_model_id`) and falls back to a deterministic heuristic if the
model call fails. The Lambda role needs `bedrock:InvokeModel` /
`bedrock:InvokeModelWithResponseStream` on the chosen inference profile.
`history` rows must have `extraction` and `date` keys; `recent_checkins` rows
already do.

`process_reply` also reads `DASHBOARD_URL`, `DASHBOARD_TOKEN` (for the **Open
dashboard** button) and `ALERT_TOPIC_ARN` (SNS email mirror). Set them on the
`process_reply` Lambda.

## 2. `webhook` — the ack line for "Got it"

`notify.alert_keyboard()` sends `callback_data="ack:<family_id>:<alert_id>"`.
In the webhook's `callback_query` branch:

```python
from src.common import notify

callback = update.get("callback_query")
if callback:
    data = callback.get("data", "")
    parsed = notify.parse_ack(data)          # None for any non-ack button
    if parsed:
        family_id, alert_id = parsed
        by = (callback.get("from") or {}).get("first_name") or "child"
        notify.ack(family_id, alert_id, by=by)
        # always answer the callback so Telegram stops the spinner
        telegram.answer_callback_query(callback["id"], "Got it. Alert acknowledged.")
    return {"statusCode": 200, "body": "ok"}
```

`notify.ack()` finds the alert among the family's recent rows, writes
`acked_by` / `acked_at`, and is idempotent on a double tap. `ack_alert` in
`db.py` is the low-level update.

## 3. `sweeper` — re-send unacknowledged red alerts once

Run this on the existing 30-minute sweeper cadence (every minute with
`DEMO_SPEED=60`), per family:

```python
from src.common import notify

resent = notify.resend_unacked(family_id, minutes=15)
# dry run for local checks:
# notify.resend_unacked(family_id, minutes=15, dry_run=True)
```

It only touches **red** alerts older than `minutes` that are not acked and have
no `resent_at`; it re-sends with the same **Got it** button and marks
`resent_at` / `resent_count` on the alert row, so calling it repeatedly is
safe. Contacts without `"red"` in `notify_levels` (or opted out) are skipped.

## 4. SAM snippet — `DashboardFunction` (Step 6d)

Person A owns `template.yaml`; this is the piece to add. Rename the table
logical IDs to match yours.

```yaml
  DashboardFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: .
      Handler: src.dashboard_api.app.lambda_handler
      Runtime: python3.12
      Architectures: [arm64]
      Timeout: 10
      MemorySize: 256
      Environment:
        Variables:
          TABLE_PARENTS: !Ref ParentsTable
          TABLE_CHECKINS: !Ref CheckinsTable
          TABLE_ALERTS: !Ref AlertsTable
          TABLE_CONTACTS: !Ref ContactsTable
          DEMO_FAMILY_ID: fam1
          DASHBOARD_TOKEN: !Ref DashboardToken   # optional shared demo token
          CORS_ORIGIN: !Ref AmplifyOrigin        # https://main.<app-id>.amplifyapp.com
      Policies:
        - DynamoDBReadPolicy: { TableName: !Ref ParentsTable }
        - DynamoDBReadPolicy: { TableName: !Ref CheckinsTable }
        - DynamoDBReadPolicy: { TableName: !Ref AlertsTable }
        - DynamoDBReadPolicy: { TableName: !Ref ContactsTable }
      Events:
        DashboardGet:
          Type: HttpApi
          Properties:
            ApiId: !Ref HttpApi
            Path: /dashboard
            Method: GET
        DashboardOptions:
          Type: HttpApi
          Properties:
            ApiId: !Ref HttpApi
            Path: /dashboard
            Method: OPTIONS
```

Notes:

- Read-only on four tables; no write policy, no SQS, no Bedrock.
- `DASHBOARD_TOKEN` is optional. Per-family random tokens live in
  `family_contacts.dash_token`; `?family=fam1&k=<token>` is checked against
  them. A wrong or missing token returns **403**.
- Response is `{parent, today, days[7], alerts[10], seeded_days}` with
  `Cache-Control: max-age=15`; `CORS_ORIGIN` is echoed in
  `Access-Control-Allow-Origin`.
- If your HTTP API already has a `$default` route, add the two events on it
  instead of a named stage; either way the path must be `/dashboard`.
- The handler is also served as an offline mock with `STH_OFFLINE=1` (no AWS
  needed) for local previews.

## 5. Amplify + CORS values to fill in

1. Amplify Console → connect `itsdivyaXhi/Sab-theek-hai`, branch `main`, app
   root `web/`, build `npm ci && npm run build`, output `dist`.
2. Add environment variable `VITE_API_URL` = the HTTP API invoke URL (no
   trailing slash). Without it the page serves the seeded mock week.
3. Set `CORS_ORIGIN` on `DashboardFunction` to the Amplify domain, e.g.
   `https://main.<app-id>.amplifyapp.com` (no trailing slash).
4. Set `DASHBOARD_URL` on `process_reply` (and any other Lambda that calls
   `notify()`) to the same Amplify URL, and `DASHBOARD_TOKEN` to the shared
   demo token if used. This is what makes **Open dashboard** work from the
   Telegram alert.

## 6. Seed after deploy

```bash
python scripts/seed_parent.py --parent-id papa --name Papa --city Belagavi \
  --invite-code <code> --child-chat <child chat id> --dash-token <token> \
  --create-schedule --schedule-role-arn <SchedulerRoleArn> \
  --send-checkin-arn <SendCheckinFunctionArn> --schedule-group sth
aws scheduler get-schedule --name sth-checkin-papa --group-name sth
python scripts/seed_demo_week.py          # Mon 14 – Fri 18 Dec 2026, seeded: true
```

The per-parent schedule uses `cron(30 7 * * ? *)` in `Asia/Kolkata` (every
day, including Sunday) and target input `{"parent_id": "<id>"}`. The SAM stack
also ships `CheckinSchedule` for `DefaultParentId`, `SummarySchedule` at 20:00
IST and `SweeperSchedule` (every 30 min, or every minute with `DemoSpeed=60`).
`seed_demo_week.py --dry-run --write-mock` writes `web/src/mock/dashboard.json`
offline without touching AWS. The dashboard labels seeded days; today's row
remains live.

Voice note for live deployment: Sarvam returns MP3 by default, and `src/common/voice.py`
prefers ffmpeg OGG/Opus for a Telegram voice bubble. Set the Sarvam API key in
SSM at `/sth/sarvam_api_key` (or pass `SARVAM_API_KEY` locally). ffmpeg is not in
`layers/agent`; add an arm64 ffmpeg layer at `/opt/bin/ffmpeg` (set
`FFmpegBin`) or expect the MP3/audio attachment fallback. See README
"Setup and deploy → 2".
