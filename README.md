# Sab Theek Hai

> **Parents say "sab theek hai." We hear what they do not say.**

A Telegram listener for elderly parents in India. Every morning a parent gets a
warm, weather-aware voice check-in in their own language. They reply with a
voice note. An agent built with **Strands Agents on Amazon Bedrock** pulls out
symptoms, mood, medicine status — and what was only *hinted* at. **Plain code**
compares today with the last seven days and decides green, amber or red. The
family gets a short summary, never a transcript. Red reaches their phone in
seconds; silence triggers a nudge, then the child, then a neighbour.

---

## The problem, in three sentences

Parents in India say "sab theek hai" so their children do not worry. Dizziness,
a missed BP tablet, a slip in the fog, an angithi burning in a closed room -
these show up in how they say it, or in what they leave out. Winter makes all
three more likely, and families usually find out weeks too late.

## What it does


1. **7:30 AM** - the parent receives a short voice message in Hindi, tuned to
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
   check-in now with `/checkin`. A linked child can send `/link` to get the
   private family dashboard link again. No consent ("haan", voice or text) means
   no check-ins.

## Boundaries - say this out loud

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
- Only the structured extraction and short paraphrases are stored. Audio and
  raw transcripts are never stored or logged.

## Architecture

![System architecture](docs/architecture.png)

## Frontend (Amplify Hosting)

The dashboard lives in `web/`. From the repository root:

```bash
npm run install:web
npm run build
```

The production build is written to `web/dist/`. Amplify Hosting uses the
checked-in `amplify.yml` build specification and publishes that directory. Set
`VITE_API_URL` and `VITE_TELEGRAM_BOT_URL` in the Amplify environment variables
(see `web/.env.example`).

`VITE_API_URL` must be the API **base URL only**, for example
`https://rprqjufql2.execute-api.ap-south-1.amazonaws.com` — not a URL ending in
`/dashboard`. The frontend appends `/dashboard`, `/family`, `/members`, and the
other API paths itself. Redeploy the Amplify frontend after changing it.

The API's CORS origin and alert dashboard link come from the SAM parameters
`AmplifyOrigin` and `DashboardUrl`. They are set in `samconfig.toml` to the live
site `https://sab-theek-hai.amplify.app`; redeploy the API after changing
either value:

```bash
sam build
sam deploy
```

The live family dashboard URL has the shape
`https://sab-theek-hai.amplify.app/?family=<family-id>&k=<dashboard-token>`.
New families receive their private link after setup, and a linked child can
send `/link` to the Telegram bot to receive it again. The dashboard shows a
**Connect Telegram** button until the child chat is linked; Settings also has
**Copy parent view link** for the parent-facing view. Magic-link email/SMS
delivery is not implemented.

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
  firing, Sarvam output and real Telegram voice bubbles still need
  the live rehearsal.
- Voice bubbles in Lambda need an ffmpeg layer/binary (see "Setup and deploy");
  without it the parent gets an audio attachment or text fallback.
- This is a prototype and has not been clinically validated.
## What is next

- WhatsApp channel for wider reach; Kannada, Marathi, Tamil and Bengali voices.
- Per-parent medicine schedules with gentle time-of-day reminders.
- Doctor-ready weekly export that the parent approves before sharing.
- A clinical advisory review of the rule set before any real-world rollout.