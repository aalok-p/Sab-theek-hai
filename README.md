# Sab Theek Hai

> **Parents say "sab theek hai." We hear what they do not say.**

A Telegram listener for elderly parents in India. Every morning a parent gets a
warm, weather-aware voice check-in in their own language. They reply with a
voice note. An agent built with **Strands Agents on Amazon Bedrock** pulls out
symptoms, mood, medicine status — and what was only *hinted* at. **Plain code**
compares today with the last seven days and decides green, amber or red. The
family gets a short summary, never a transcript. Red reaches their phone in
seconds; silence triggers a nudge, then the child, then a neighbour.

**This branch (`person-a`) contains the full stack: Person A's phone-facing
loop (Telegram webhook, Sarvam voice check-ins, Transcribe, SQS/S3 sweeper,
EventBridge schedules and the SAM stack) plus Person B's agent, rules, safety
filter, alerts, summaries, seed data, dashboard API and Amplify-ready
dashboard UI.**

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
6. No reply triggers a **nudge → child → neighbour** ladder via the sweeper;
   a "Got it" from the child stops the ladder, and a second silent day in a row
   sends a red alert.
7. The parent can pause with `/band`, resume with `/shuru`, and trigger a
   check-in now with `/checkin`. No consent ("haan", voice or text) means no
   check-ins.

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
| Sarvam AI (`bulbul:v3`) | Hindi voice check-in |
| API Gateway (HTTP API) | Telegram webhook and the dashboard endpoint |
| SQS (+ DLQ) | Lets the webhook answer Telegram instantly while transcription runs |
| S3 | Temporary audio, deleted after transcription, 1-day lifecycle backstop |
| Transcribe (`hi-IN`) | Speech to text |
| Bedrock + Strands Agents | Extraction into a fixed schema; evening summary |
| DynamoDB | `parents`, `family_contacts`, `checkins`, `alerts`, `updates_seen` |
| SNS (`sth-alerts`) | Email backup for red alerts and the daily summary |
| Amplify Hosting | The child's 7-day dashboard |
| SSM Parameter Store | Bot token, webhook secret, Sarvam API key, model ID |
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
      notify.py             # notify(family_id, level, text), ack, resend_unacked
      db.py                 # DynamoDB helpers and key names
      telegram.py, weather.py
      timeutil.py           # IST dates and ISO/UTC parsing
      onboarding.py         # invite code -> parent, chat linking, consent, "haan"
      voice.py              # Sarvam TTS synthesis, ffmpeg OGG/Opus, voice fallbacks
      transcribe.py         # S3 upload -> Transcribe poll -> delete audio/job
    send_checkin/app.py     # Scheduler / /checkin -> weather -> Sarvam -> sent row
    webhook/app.py          # secret, dedupe, commands, onboarding, SQS, Got it
    process_reply/app.py    # voice/transcript -> analyze -> rules -> notify -> row
    sweeper/app.py          # no-reply ladder, second-day red, resend_unacked
    daily_summary/app.py    # 8 PM IST family summary
    dashboard_api/app.py    # GET /dashboard?family=&k=
  scripts/
    run_evals.py            # 32 fixtures through analyze() + rules
    seed_parent.py          # create parent + contacts + per-parent 07:30 schedule
    seed_demo_week.py       # Mon 14 – Fri 18 Dec 2026, labelled seeded
    simulate_reply.py       # fixed transcript through the real path
    set_webhook.sh          # Telegram setWebhook with secret token
  tests/
    fixtures/transcripts.jsonl
    test_models.py          # Person B: 8 tests
    test_rules.py           # Person B: 22 tests, one per rule id + boundaries
    test_safety.py          # Person B: 28 tests (forbidden + safe strings)
    test_templates.py       # Person B: 14 tests
    test_agent.py           # Person B: 11 tests (offline agent contract)
    test_notify.py          # Person B: 9 tests (keyboards, ack, resend_unacked)
    test_dashboard.py       # Person B: 5 tests (token 403, payload, CORS, cache)
    test_webhook.py         # Person A: 24 tests (401, dedupe, commands, acks)
    test_onboarding.py      # Person A: 7 tests (consent, linking, IST dates)
    test_process_reply_flow.py  # Person A: 9 tests (voice path, order, unclear)
    test_voice.py           # Person A: Sarvam TTS, ffmpeg, fallbacks
    test_transcribe.py      # Person A: 8 tests (job name, cleanup, conflicts)
    test_send_checkin.py    # Person A: 14 tests (skip rules, sent row, weather)
    test_sweeper.py         # Person A: 22 tests (ladder, Got it, demo speed)
    test_template.py        # Person A: 20 tests (SAM structure, schedules, alarms)
    test_e2e_person_a.py    # Person A: 7 tests (plan scenarios 5-11 offline)
  web/                      # Vite + React dashboard
  layers/agent/requirements.txt
  template.yaml             # SAM stack: functions, tables, SQS/S3, schedules, alarms
  samconfig.toml            # stack sab-theek-hai, ap-south-1, DemoSpeed=60
  docs/architecture.png
  docs/handoff-person-a.md  # Person B -> Person A wiring contract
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

## Parent phone loop (Person A)

**Morning check-in.** EventBridge Scheduler fires `send_checkin` at 07:30
Asia/Kolkata for each parent (the built-in schedule covers every day,
including Sunday). It skips paused or unconsented parents, fetches Open-Meteo
weather, builds the Hindi script, speaks it with Sarvam (`bulbul:v3`, speaker
`ritu`), converts to
OGG/Opus with ffmpeg so Telegram shows a voice bubble, and writes the
`checkins` row with `status="sent"`, weather and `sent_at`.

**Webhook.** `POST /telegram` checks `X-Telegram-Bot-Api-Secret-Token`
(401 when wrong or missing), claims `update_id` in `updates_seen` (replays
are ignored), replies with the instant `"Sun liya, dhanyavaad."`, and routes:

- voice note → reply SQS queue as `{parent_id, date, file_id, message_id}`
- text → reply SQS queue as a transcript
- `/start <code>` → links the parent's chat, sends the welcome voice and the
  consent question
- `/start child_<code>` / `/start neighbour_<code>` → links that contact
- `/band` → pauses check-ins and tells the child; `/shuru` → resumes
- `/checkin` → invokes `send_checkin` now for this parent
- `callback_query` `ack:<family_id>:<alert_id>` → `notify.ack()` and answers
  the callback

If routing fails after claiming, the claim is released and Telegram gets a
500 so it retries. First-time `"haan"` (text or transcribed voice) sets
`consent_at`; until then no check-in is ever sent.

**Reply pipeline.** `process_reply` consumes SQS (`visibilityTimeout: 150`,
DLQ after 1 retry, `ReportBatchItemFailures`). For a voice note it downloads
the OGG from Telegram, uploads to S3, runs Transcribe with job name
`sth-<parent>-<date>-<message_id>` (sanitised, max 190 chars), reads the
transcript, then deletes the audio object, the transcript JSON and the
Transcribe job in a `finally` block. Order after transcription:

1. empty transcript → send `"Thoda saaf bolkar dobara bhejiye"` once, write
   nothing;
2. `analyze()` in try/except (a model failure still runs the keyword backstop);
3. `rules.evaluate(...)` with weather and 7-day history;
4. if **red**: `notify()` **before** the DB write, then the parent's fixed red
   text (`"Maine aapke bete ko khabar kar di hai..."`);
5. write the `checkins` row (`replied`, extraction, evidence, level, flags),
   then any follow-up question.

**Sweeper.** Every 30 minutes (every minute with `DEMO_SPEED=60`):

| Elapsed after `sent_at` | Action | Step in `nudges_sent` |
|---|---|---|
| +2:30 | nudge the parent on Telegram | `nudge` |
| +4:30 | message the child, with a **Got it** button | `child` |
| +7:00 | message the child again | `neighbour` (step group) |
| +7:00 | message opted-in neighbours (red alerts only) | `neighbour` (step group) |
| +7:00 on second silent day in a row | red alert to family, today's row → `escalated` | `red_second_day` |

Each step is appended to `nudges_sent` so a rerun is idempotent. Any acked
alert for the family with `acked_at >= sent_at` (the child tapped **Got it**)
stops the ladder. `notify.resend_unacked(family_id, minutes=15/speed)` runs for
every family on every sweep. Intervals are divided by `DEMO_SPEED`; with `60`
the 2:30/4:30/7:00 rungs become 2.5/4.5/7 seconds in effective time.

**Infrastructure safety nets.** SQS DLQ depth alarm, one CloudWatch alarm for
errors on each of the six Lambdas, S3 audio and transcript lifecycle of 1 day,
SSE on all DynamoDB tables, private encrypted audio bucket, and a
`SchedulerRole` scoped to invoking only the three scheduled functions.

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

pytest                                  # 226 passed in ~0.3s, no AWS needed
python scripts/run_evals.py             # 32/32, offline heuristic, no AWS
# python scripts/run_evals.py --bedrock # real Strands / Bedrock agent
python scripts/seed_demo_week.py --dry-run
python scripts/seed_parent.py --dry-run --create-schedule \
  --schedule-role-arn arn:aws:iam::123:role/r \
  --send-checkin-arn arn:aws:lambda:ap-south-1:123:function:f
python scripts/simulate_reply.py --parent papa --text "thoda chakkar tha, kuch nahi" --dry-run
cd web && npm run build                  # Amplify-ready dashboard bundle
```

Pinned versions for the Lambda layer (`layers/agent/requirements.txt`):

```
strands-agents==1.70.0
pydantic==2.14.4
boto3==1.45.5
```

### Current results

`pytest` — **226 passed**:

- Person B: models 8, rules 22, safety 28, templates 14, agent contract 11,
  notify/ack/resend 9, dashboard API 5 = **97**.
- Person A: webhook 24, onboarding/consent/time 7, process_reply flow 9,
  voice/Sarvam 18, Transcribe cleanup 8, send_checkin 14, sweeper 22, template /
  samconfig / schedule seeding 20, and 7 offline end-to-end scenarios (5–11)
  = **129**.
- All 97 Person B tests are unchanged and still pass.

The seven offline end-to-end scenarios in `tests/test_e2e_person_a.py` wire
the real Person A modules and Person B's rules/notify to an in-memory store and
fake Telegram:

| Plan test | Scenario | File |
|---|---|---|
| 5 | no reply → nudge parent → child → child again + neighbour | `test_e2e_05_no_reply_ladder_goes_parent_child_then_neighbour_in_order` |
| 6 | Got it from the child stops the ladder | `test_e2e_06_got_it_from_child_stops_the_ladder` |
| 7 | duplicate webhook update processed once | `test_e2e_07_duplicate_webhook_processes_one_voice_reply` |
| 8 | bad or missing secret returns 401 | `test_e2e_08_bad_or_missing_secret_returns_401_and_does_nothing` |
| 9 | unclear audio asks once and writes nothing | `test_e2e_09_unclear_audio_asks_once_and_writes_nothing` |
| 10 | text reply is processed and stops the ladder | `test_e2e_10_text_reply_is_processed_and_stops_the_ladder` |
| 11 | `/band` pauses check-ins and ladder; `/shuru` resumes | `test_e2e_11_band_pauses_checkins_and_ladder_then_shuru_resumes` |

What these offline tests **cannot** verify: real Telegram delivery, Sarvam
voice quality, Transcribe accuracy on a real parent's Hinglish, Bedrock model
quality, EventBridge Scheduler firing, and IAM permissions. Those need a live
AWS + BotFather token; see "Setup and deploy".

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
| `/sth/sarvam_api_key` | SecureString, Sarvam API subscription key |
| `/sth/bedrock_model_id` | inference profile id from the Bedrock console |
| `/sth/telegram_token_dev` | optional dev bot token |

```bash
aws ssm put-parameter --name /sth/telegram_token  --type SecureString --value '<bot-token>'
aws ssm put-parameter --name /sth/telegram_secret --type SecureString --value "$(openssl rand -hex 24)"
aws ssm put-parameter --name /sth/sarvam_api_key  --type SecureString --value '<sarvam-api-subscription-key>'
aws ssm put-parameter --name /sth/bedrock_model_id --type String --value '<inference-profile-id>'
```

### 2. Build and deploy the SAM stack

```bash
sam build
sam deploy --guided        # first time; or `sam deploy` using samconfig.toml
```

`samconfig.toml` targets stack `sab-theek-hai` in `ap-south-1`, with
`CAPABILITY_IAM` and demo overrides `DemoSpeed=60 AmplifyOrigin=*`. Stack
outputs to copy:

| Output | Use |
|---|---|
| `ApiUrl` | `VITE_API_URL` on Amplify (no trailing slash); pass to `set_webhook.sh` |
| `WebhookUrl` | `https://<api>.execute-api.ap-south-1.amazonaws.com/telegram` |
| `DashboardEndpoint` | `/dashboard` JSON endpoint |
| `SendCheckinFunctionArn` | `--send-checkin-arn` when seeding the per-parent schedule |
| `SchedulerRoleArn` | `--schedule-role-arn` when seeding the per-parent schedule |
| `ScheduleGroupName` | `sth` |
| `ReplyQueueUrl`, `ReplyDLQUrl`, `AudioBucketName`, `AlertTopicArn`, `AgentLayerArn` | debugging / console |

`DemoSpeed=60` is the hackathon demo setting: the sweeper runs every minute
and ladder intervals are divided by 60. For real 30-minute sweeps and 2:30 /
4:30 / 7:00 rungs, deploy with `DemoSpeed=1`:

```bash
sam deploy --parameter-overrides DemoSpeed=1 AmplifyOrigin=<https://main.xxxx.amplifyapp.com>
```

**FFmpeg and voice bubbles (important).** Sarvam returns MP3 for the request in
`src/common/voice.py`. It converts it to OGG/Opus with ffmpeg (`-c:a libopus`)
so Telegram renders a real
voice bubble. ffmpeg is **not** bundled in `layers/agent` or in the standard
Lambda runtime. On a dev machine `/opt/homebrew/bin/ffmpeg` is present; in
Lambda, add a layer containing an arm64 ffmpeg binary at `/opt/bin/ffmpeg` to
the functions in `template.yaml` (or attach one via the console) and deploy
with `FFmpegBin=/opt/bin/ffmpeg`, or build a container image that includes
ffmpeg. Without it the code still works: it tries MP3
`sendVoice`, then `sendAudio` (an audio attachment, not a bubble), then the
check-in script as text. Treat missing ffmpeg as "voice note shows as a file",
not as a failed check-in.

### 3. Webhook, seed, schedule and onboarding

```bash
./scripts/set_webhook.sh <ApiUrl>       # reads token + secret from SSM
python scripts/seed_parent.py --parent-id papa --name Papa --city Belagavi \
  --invite-code <code> --child-chat <child chat id> --dash-token <token> \
  --create-schedule --schedule-role-arn <SchedulerRoleArn> \
  --send-checkin-arn <SendCheckinFunctionArn> --schedule-group sth
aws scheduler get-schedule --name sth-checkin-papa --group-name sth
python scripts/seed_demo_week.py          # Mon 14 – Fri 18 Dec 2026, seeded: true
```

`seed_parent.py` creates one EventBridge Scheduler schedule per parent in
group `sth` with cron `cron(30 7 * * ? *)` and timezone `Asia/Kolkata` (every
day, including Sunday). The stack also ships `CheckinSchedule` for
`DefaultParentId` (default `papa`), `SummarySchedule` at 20:00 IST, and
`SweeperSchedule` every 30 minutes (every minute when `DemoSpeed=60`).

Onboarding and tests on a real phone:

1. Parent opens `https://t.me/<bot>?start=<code>` → bot links their chat and
   sends the welcome voice + consent question. They reply **"haan"** (voice or
   text) → `consent_at` is set. Until then `send_checkin` and the sweeper skip
   them.
2. Parent sends `/checkin` to trigger a live voice check-in immediately; watch
   for the voice bubble and reply with a voice note. Their `Got it`-style
   actions are not needed; the child receives the alert.
3. Child opens `https://t.me/<bot>?start=child_<code>`, neighbour opens
   `https://t.me/<bot>?start=neighbour_<code>` to link contacts.
4. `/band` pauses check-ins and tells the child; `/shuru` resumes; `/checkin`
   sends now. Callback `ack:<family>:<alert_id>` is handled by the webhook and
   calls `notify.ack`.

### 4. Dashboard API and Amplify

- `dashboard_api` reads `DASHBOARD_TOKEN` (optional shared demo token) and
  `CORS_ORIGIN` (set to the Amplify domain). Each child contact also stores a
  random `dash_token`; `?family=fam1&k=<token>` is checked against it and a
  mismatch returns 403. Cache is 15 seconds.
- Amplify Console: connect the repo, app root `web/`, build
  `npm ci && npm run build`, output `dist`, environment variable `VITE_API_URL`
  = `ApiUrl`.
- Without `VITE_API_URL` the dashboard serves the mock week in
  `web/src/mock/dashboard.json`, so the UI works before the API exists.
- Local preview: `cd web && npm install && npm run dev`.

### Environment variables (set per function in `template.yaml`)

Common: `TG_TOKEN_PARAM` (`/sth/telegram_token`), `TG_SECRET_PARAM`
(`/sth/telegram_secret`, webhook only), `MODEL_ID_PARAM`
(`/sth/bedrock_model_id`, process_reply + daily_summary), `DEMO_FAMILY_ID=fam1`,
`DASHBOARD_URL`, `DASHBOARD_TOKEN`, `DEMO_SPEED` (`1` or `60`), `ALERT_TOPIC_ARN`.

Per function: `TABLE_PARENTS`, `TABLE_CONTACTS`, `TABLE_CHECKINS`,
`TABLE_ALERTS`, `TABLE_UPDATES`; `AUDIO_BUCKET` + `FFMPEG_BIN` +
`SARVAM_API_KEY_PARAM` + `SARVAM_MODEL` + `SARVAM_SPEAKER` (send_checkin and
webhook); `REPLY_QUEUE_URL` + `SEND_CHECKIN_FUNCTION`
(webhook); `TRANSCRIBE_LANGUAGE=hi-IN`, `TRANSCRIBE_TIMEOUT=120`,
`TRANSCRIBE_POLL_SECONDS=2` (process_reply); `CORS_ORIGIN` (dashboard).

Model id can also be passed directly as `MODEL_ID`. Set `STH_OFFLINE=1` to force
the offline heuristic (local demos and CI). Never commit the real Telegram token,
webhook secret, or dashboard token; they live in SSM / deploy parameters.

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
- The SAM template and Lambdas are verified offline (unit tests, structural
  template checks, in-memory end-to-end flows). They have **not** been deployed
  against live AWS/Telegram from this environment; IAM permissions, Scheduler
  firing, Sarvam/Transcribe output and real Telegram voice bubbles still need
  the live rehearsal.
- Voice bubbles in Lambda need an ffmpeg layer/binary (see "Setup and deploy");
  without it the parent gets an audio attachment or text fallback.
- This is a prototype and has not been clinically validated.

## What is next

- WhatsApp channel for wider reach; Kannada, Marathi, Tamil and Bengali voices.
- Per-parent medicine schedules with gentle time-of-day reminders.
- Doctor-ready weekly export that the parent approves before sharing.
- A clinical advisory review of the rule set before any real-world rollout.

## Team and licence

Built by Divyanshi ([@itsdivyaXhi](https://github.com/itsdivyaXhi)) and team.
Licensed under the [MIT License](LICENSE). Third-party services: Telegram Bot
API, Sarvam AI, and Open-Meteo.
