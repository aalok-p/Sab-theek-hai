# Sab Theek Hai

> **Parents say "sab theek hai." We hear what they do not say.**

A Telegram listener for elderly parents in India. Every morning a parent gets a
warm, weather-aware voice check-in in their own language. They reply with a
voice note. An agent built with **Strands Agents on Amazon Bedrock** pulls out
symptoms, mood, medicine status — and what was only *hinted* at. **Plain code**
compares today with the last seven days and decides green, amber or red. The
family gets a short summary, never a transcript. Red reaches their phone in
seconds; silence triggers a nudge, then the child, then a neighbour.

**This branch (`person-b`) contains the agent, rules, safety filter, alerts,
summaries, seed data, dashboard API and the Amplify-ready dashboard UI.**

---

## The problem, in three sentences

Parents in India say "sab theek hai" so their children do not worry. Dizziness,
a missed BP tablet, a slip in the fog, an angithi burning in a closed room —
these show up in how they say it, or in what they leave out. Winter makes all
three more likely, and families usually find out weeks too late.

## What it does

1. **7:30 AM** — the parent receives a short voice message in Hindi, tuned to
   today's weather and their medicines. No app to install beyond Telegram.
2. The parent replies with a **voice note**. No typing, no forms.
3. The reply is transcribed and the agent extracts a fixed schema: symptoms,
   hints, mood, medicine status, environment risks.
4. A **rules engine (plain code, unit-tested)** compares today with the last
   seven days and decides **green, amber or red**.
5. The child receives a **short family summary, never a transcript**. Red means
   an immediate alert with a "Got it" button.
6. No reply triggers a **nudge → child → neighbour** ladder via the sweeper.

## Boundaries — say this out loud

> Sab Theek Hai is a **family communication tool, not a medical device**. It
> does not diagnose or advise. It notices changes and tells the people who love
> them.

- It **never diagnoses**, never names a condition, never suggests or changes a
  medicine or a dose.
- It logs, notices patterns, and escalates to family or a doctor.
- On red flags the parent is told to call **112 or 108**. That is escalation,
  not medical advice.
- The parent consents in their own voice or text before any check-in is sent,
  can stop with "band karo" / `/band`, and the family is told when they do.
- Only the structured extraction and short paraphrases are stored. Audio is
  deleted after transcription; transcripts are never stored or logged.

## Architecture

![System architecture](docs/architecture.png)

The diagram source is [`docs/architecture.svg`](docs/architecture.svg).
The flow reads as a snake: the morning check-in goes left to right, the reply
comes back right to left, the reply is understood left to right, and the family
side runs right to left. A red result from `rules.py` skips every queue and goes
straight to `notify()`.

| Service | Role |
|---|---|
| EventBridge Scheduler | One morning schedule per parent, 8 PM summary, no-reply sweeper |
| Lambda (Python 3.12, arm64) | `send_checkin`, `webhook`, `process_reply`, `sweeper`, `daily_summary`, `dashboard_api` |
| Polly | Hindi voice check-in |
| API Gateway (HTTP API) | Telegram webhook and the dashboard endpoint |
| SQS (+ DLQ) | Lets the webhook answer Telegram instantly while transcription runs |
| S3 | Temporary audio, deleted after transcription, 1-day lifecycle backstop |
| Transcribe (`hi-IN`) | Speech to text |
| Bedrock + Strands Agents | Extraction into a fixed schema; evening summary |
| DynamoDB | `parents`, `family_contacts`, `checkins`, `alerts`, `updates_seen` |
| SNS (`sth-alerts`) | Email backup for red alerts and the daily summary |
| Amplify Hosting | The child's 7-day dashboard |
| SSM Parameter Store | Bot token, webhook secret, model ID |
| CloudWatch | Logs; alarms on DLQ depth and Lambda errors |

## Repository map

```
Sab-theek-hai/
  agent/                    # moved from src/agent per the build plan
    agent.py                # analyze(), write_summary(), offline heuristic
    prompts.py              # system prompt, few-shot examples, summary prompt
  src/
    common/
      models.py             # Pydantic: Extraction, Symptom, CheckIn, Flag, Evaluation
      rules.py              # green / amber / red, pure functions + keyword backstop
      safety.py             # output filter: no diagnosis, no dosing
      i18n.py               # every user-facing template
      notify.py             # notify(family_id, level, text)
      db.py                 # DynamoDB helpers and key names
      telegram.py, weather.py
    process_reply/app.py    # from transcript on: analyze -> rules -> DB -> alert
    daily_summary/app.py    # 8 PM IST family summary
    dashboard_api/app.py    # GET /dashboard?family=&k=
    send_checkin/, webhook/, sweeper/   # Person A's Lambdas (stubs here)
  scripts/
    run_evals.py            # 32 fixtures through analyze() + rules
    seed_parent.py          # create parent + contacts
    seed_demo_week.py       # Mon 14 – Fri 18 Dec 2026, labelled seeded
    simulate_reply.py       # fixed transcript through the real path
    set_webhook.sh          # Telegram setWebhook with secret token
  tests/
    fixtures/transcripts.jsonl
    test_models.py          # 8 tests
    test_rules.py           # 22 tests, one per rule id + boundaries
    test_safety.py          # 15 forbidden + 10 safe strings + 3 more
    test_templates.py       # every template, fog/no fog, cold/warm
    test_agent.py           # offline agent contract
    test_notify.py          # keyboards, ack, resend_unacked
    test_dashboard.py       # token 403, payload, CORS, cache, mock
  web/                      # Vite + React dashboard
  layers/agent/requirements.txt
  docs/architecture.png
  docs/handoff-person-a.md  # ack line, resend_unacked, DashboardFunction SAM
```

## How the agent listens for the unsaid

The agent fills one schema and decides nothing about alerts.

- `stated_directly: false` on a symptom when the parent also said "thoda sa",
  "kuch nahi", "chalta hai", "koi baat nahi", "bas aise hi".
- `downplaying: true` when the parent says they are fine in the same breath as
  mentioning a symptom or a change. `amber_downplay_3` fires when that happens
  on three of seven days.
- `environment_risks` captures closed-room heating, fog outdoors, slippery
  floors even when no symptom is reported.
- `evidence` and `one_line_summary` are neutral English paraphrases, capped at
  140 and 120 characters. The raw transcript never reaches the family.

### Rules (`src/common/rules.py`)

| Rule id | Condition | Level |
|---|---|---|
| `red_chest_breath` | chest pain or breathlessness today | red |
| `red_fall_hurt` | fall, or slip with moderate/severe hint | red |
| `red_speech_face` | speech/face change or confusion | red |
| `red_faint` | "behosh"/"gir gaye" together with dizziness | red |
| `red_co_risk` | closed-room heating + headache/dizziness/weakness | red |
| `red_co_env` → `amber_co_env` | closed-room heating alone | amber |
| `amber_dizzy_2_of_7` | dizziness on 2+ of the last 7 days | amber |
| `amber_meds_2_of_7` | medicine no/partial on 2+ of the last 7 days | amber |
| `amber_dizzy_and_meds` | dizziness and a missed medicine within 3 days | amber (priority) |
| `amber_downplay_3` | downplaying on 3 of 7 days | amber |
| `amber_mood_3` | low/anxious mood 3 days in a row | amber |
| `amber_activity` | stopped a regular walk after a slip or fog | amber |
| `backstop_red_words` | red keyword heard in raw transcript | red |
| green | none of the above | green |

The highest level wins. A **keyword backstop** runs in code on the raw
transcript (chest, seene mein dard, saans, breathing, behosh, gir gaye,
ghabrahat, speech/face), including English and Hindi spellings, and ignores
negated mentions ("seene mein dard nahi hai"). A model miss on a red word
cannot go quiet.

### Safety (`src/common/safety.py`)

Every model-written string sent to a family member passes the filter first. It
blocks doses, tablet counts, medicine instructions, condition names, hedged
diagnoses, drug names and "you should". On a trip, the fixed summary built from
rule ids is sent instead. 15 forbidden strings are blocked and 10 safe strings
pass in `tests/test_safety.py`.

## Data model

| Table | Partition key | Sort key | Notes |
|---|---|---|---|
| `parents` | `parent_id` | — | display name, chat id, language, city/lat/lon, meds, invite code, consent, paused |
| `family_contacts` | `family_id` | `contact_id` | role (child/neighbour), tg_chat_id, email, notify_levels, opted_in, dash_token |
| `checkins` | `parent_id` | `date` (`YYYY-MM-DD`) | status, weather, extraction, evidence, level, flags, nudges_sent, ttl (30 days) |
| `alerts` | `family_id` | `ts#alert_id` | level, parent_id, text, channels_sent, acked_by, acked_at |
| `updates_seen` | `update_id` | — | Telegram retry dedupe, TTL 24 hours |

Table names are read from `TABLE_PARENTS`, `TABLE_CHECKINS`, `TABLE_ALERTS`,
`TABLE_CONTACTS`, `TABLE_UPDATES` (defaults: `parents`, `checkins`, `alerts`,
`family_contacts`, `updates_seen`).

## Testing

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install boto3 pydantic strands-agents pytest

pytest                                  # 97 passed in ~0.2s, no AWS needed
python scripts/run_evals.py             # offline heuristic, no AWS
# python scripts/run_evals.py --bedrock # real Strands / Bedrock agent
python scripts/seed_demo_week.py --dry-run
python scripts/simulate_reply.py --parent papa --text "thoda chakkar tha, kuch nahi" --dry-run
```

Pinned versions for the Lambda layer (`layers/agent/requirements.txt`):

```
strands-agents==1.70.0
pydantic==2.14.4
boto3==1.45.5
```

### Current results

`pytest` — **97 passed** (models 8, rules 22, safety 28, templates 14,
agent contract 11, notify/ack/resend 9, dashboard API 5).

`python scripts/run_evals.py` (offline heuristic extractor) — **32/32**:

| Fixture type | Pass | Bar |
|---|---|---|
| Clearly fine | 4/4 | 4 of 4 green |
| Hinted / downplayed symptom | 6/6 | symptom found, downplaying true |
| Slip, fall, activity change | 4/4 | at least amber; real falls red |
| Missed or finished medicine | 3/3 | medicine name found |
| Closed-room heating, with/without symptom | 3/3 | red and amber cases correct |
| Red words | 6/6 | 6 of 6 red, no misses |
| Unclear or empty audio | 3/3 | all unclear, nothing invented |
| Negation traps | 3/3 | no symptom recorded |

The eval harness reads `tests/fixtures/transcripts.jsonl`. Every red-flag
fixture must end red or the script exits non-zero. Run with `--bedrock` once
model access is approved to measure the real model's accuracy; the offline
heuristic is a fallback, not a claim about the model.

## Setup and deploy

### 1. SSM parameters (Person A)

| Parameter | Example |
|---|---|
| `/sth/telegram_token` | SecureString, BotFather token |
| `/sth/telegram_secret` | SecureString, random webhook secret |
| `/sth/bedrock_model_id` | inference profile id from the Bedrock console |
| `/sth/telegram_token_dev` | optional dev bot token |

### 2. Dashboard API and Amplify

- `dashboard_api` reads `DASHBOARD_TOKEN` (optional shared demo token) and
  `CORS_ORIGIN` (set to the Amplify domain). Each child contact also stores a
  random `dash_token`; `?family=fam1&k=<token>` is checked against it and a
  mismatch returns 403. Cache is 15 seconds.
- Amplify Console: connect the repo, app root `web/`, build
  `npm ci && npm run build`, output `dist`, environment variable `VITE_API_URL`.
- Without `VITE_API_URL` the dashboard serves the mock week in
  `web/src/mock/dashboard.json`, so the UI works before the API exists.
- Local preview: `cd web && npm install && npm run dev`.

### 3. Deploy and onboard

`template.yaml`, `samconfig.toml`, the HTTP API, SQS queue, tables, S3 bucket,
SNS topic, EventBridge schedules and the three parent-side Lambdas are
**Person A's** and are not in this branch yet. Once they are merged to `main`:

```bash
sam build && sam deploy
./scripts/set_webhook.sh <api-url>
python scripts/seed_parent.py --parent-id papa --name Papa --city Belagavi \
  --invite-code <code> --child-chat <child chat id> --dash-token <token>
python scripts/seed_demo_week.py
```

Then the parent presses `https://t.me/<bot>?start=<code>`, and the child sends
`/start child_<code>` to the same bot to link alerts.

### Environment variables (set in the template)

`TABLE_PARENTS`, `TABLE_CHECKINS`, `TABLE_ALERTS`, `TABLE_CONTACTS`,
`TABLE_UPDATES`, `AUDIO_BUCKET`, `ALERT_TOPIC_ARN`, `MODEL_ID_PARAM`,
`TG_TOKEN_PARAM`, `TG_SECRET_PARAM`, `DASHBOARD_URL`, `DASHBOARD_TOKEN`,
`CORS_ORIGIN`, `DEMO_SPEED`, `DEFAULT_TZ=Asia/Kolkata`.

Model id can also be passed directly as `MODEL_ID`. Set `STH_OFFLINE=1` to force
the offline heuristic (local demos and CI).

## Seeded demo week — honesty note

`seed_demo_week.py` writes **Mon 14 – Fri 18 December 2026** for `papa`, each
row marked `seeded: true`:

- Mon 14 — fine, cheerful, medicine taken
- Tue 15 — missed the BP tablet
- Wed 16 — mild dizziness, hinted not stated
- Thu 17 — fog, slipped, skipped the morning walk
- Fri 18 — quiet, low mood, missed/partial tablet, hinted dizziness again

Sat 19 and Sun 20 are real. In the video and on the dashboard, say: *"Earlier
days are seeded for illustration; today's check-in is live."* The dashboard
shows a notice whenever `seeded_days > 0`.

## Known limits

- Speech recognition on Hinglish and dialects is imperfect. Unclear audio is
  flagged as unclear, not guessed.
- The offline heuristic extractor is a deterministic fallback for CI and local
  demos. It is not a language model and does not generalise; Bedrock is the
  real extractor.
- A parent who is silent or deliberately evasive can still hide things. This
  reduces blind spots; it does not remove them.
- This is a prototype and has not been clinically validated.

## What is next

- WhatsApp channel for wider reach; Kannada, Marathi, Tamil and Bengali voices.
- Per-parent medicine schedules with gentle time-of-day reminders.
- Doctor-ready weekly export that the parent approves before sharing.
- A clinical advisory review of the rule set before any real-world rollout.

## Team and licence

Built by Divyanshi ([@itsdivyaXhi](https://github.com/itsdivyaXhi)) and team.
Licensed under the [MIT License](LICENSE). Third-party services: Telegram Bot
API and Open-Meteo.
