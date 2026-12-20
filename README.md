# Sab Theek Hai

> **Parents say "sab theek hai." We hear what they do not say.**

An Android app for elderly parents in India. Every morning a parent opens the
app and gets a warm, weather-aware message in their own language. They reply by
typing or sending a voice note. An agent built with **Strands Agents on Amazon
Bedrock** pulls out symptoms, mood, medicine status - and what was only
*hinted* at. **Plain code** compares today with the last seven days and decides
green, amber or red. The child sees a short summary, never a transcript or raw
audio. Red reaches the child dashboard immediately; the parent can call their
family from an emergency button.
---

## The problem, in three sentences

Parents in India say "sab theek hai" so their children do not worry. Dizziness,
a missed BP tablet, a slip in the fog, an angithi burning in a closed room -
these show up in how they say it, or in what they leave out. Winter makes all
three more likely, and families usually find out weeks too late.

## What it does

1. A child sets up a profile and adds each parent with their name, how the child
   calls them, city, health conditions, message language and reminder.
2. Each parent joins with their own invite code or invite link and gets a
   separate dashboard, chat and reminders. Multiple parents are supported.
3. When the parent opens the app each morning, the assistant greets them with
   today's weather and medicine focus in their chosen language (Hindi/Hinglish,
   English or Kannada).
4. The parent replies by text or voice note. The reply is transcribed and the
   agent extracts a fixed schema: symptoms, hints, mood, medicine status,
   environment risks.
5. A **rules engine (plain code, unit-tested)** compares today with the last
   seven days and decides **green, amber or red**.
6. The child sees a **short family summary, never a transcript**. Audio is
   processed transiently and not stored. Red updates and emergency alerts are
   highlighted on the child dashboard.
7. The parent emergency button stores an alert for the child and opens the
   device dialer for the child's phone. No SMS or push notifications in v1.
8. The child can chat or send voice notes about a selected parent to add
   reminders or ask how that parent is doing.## Boundaries - say this out loud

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

## Mobile app (Expo Android)

The app lives in `mobile/`. From the repository root:

```bash
npm --prefix mobile install
cp mobile/.env.example mobile/.env
npm start
```

Set `EXPO_PUBLIC_API_URL` in `mobile/.env` to the deployed HTTP API base URL
(see the `ApiUrl` stack output), for example
`https://your-api-id.execute-api.ap-south-1.amazonaws.com`. Leave it empty to
use the built-in local preview data.

Child accounts sign in with Google; parent accounts join with invite codes.
For real Google sign-in, set the Android OAuth client ID in
`EXPO_PUBLIC_GOOGLE_ANDROID_CLIENT_ID`, set the same ID (or a comma-separated
list) in the `GoogleClientIds` backend parameter, and use a development or
release build. Preview mode simulates child sign-in in Expo Go.

The app uses Expo SDK 58 and `expo-audio` for voice notes. It is Android-first.
The backend keeps the existing SAM stack and DynamoDB tables, adds an
`AppChatTable` for per-parent chat history, and exposes `/app/*` routes on the
existing HTTP API. The legacy web dashboard and Telegram webhook transport have
been retired; the old scheduled/Telegram Lambda functions remain in the stack
for compatibility but are not used by the app.

Deploy backend changes with:

```bash
sam build
sam deploy
```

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
  against live AWS from this environment; IAM permissions, Scheduler firing,
  Sarvam output and real device voice recording still need the live rehearsal.
- This is a prototype and has not been clinically validated.
## What is next

- More Indian language voices and accessibility polish for the Android app.
- Per-parent medicine schedules with gentle time-of-day reminders.
- Doctor-ready weekly export that the parent approves before sharing.
- A clinical advisory review of the rule set before any real-world rollout.