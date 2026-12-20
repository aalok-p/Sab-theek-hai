import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ChevronRight,
  CloudFog,
  CloudSun,
  FileHeart,
  Frown,
  HeartPulse,
  Meh,
  Mic,
  Phone,
  Pill,
  RefreshCw,
  Send,
  Smile,
  Snowflake,
  Square,
  Volume2,
} from "lucide-react";
import { fetchWeatherForCity } from "../api.js";
import {
  formatClock,
  formatDate,
  levelLabel,
  medsLabel,
  moodLabel,
  normalizeReminders,
  reminderSummary,
  reportForDays,
  statusTone,
  symptomLabel,
  todayFromData,
  weatherFromDay,
} from "../lib/family.js";
import AlertsSection from "./AlertsSection.jsx";
import { DayDetailModal, FlagsList, WeekTimeline } from "./WeekTimeline.jsx";
import { Card, StatusBadge } from "./ui.jsx";

function MoodIcon({ mood, className = "h-5 w-5" }) {
  if (mood === "good") return <Smile className={className} aria-hidden="true" />;
  if (["low", "anxious", "irritable"].includes(mood)) return <Frown className={className} aria-hidden="true" />;
  return <Meh className={className} aria-hidden="true" />;
}

function WeatherIcon({ safe, className = "h-5 w-5" }) {
  if (safe) return <CloudSun className={className} aria-hidden="true" />;
  return <Snowflake className={className} aria-hidden="true" />;
}

const SPEECH_LANGUAGES = {
  English: "en-IN",
  Hindi: "hi-IN",
  Hinglish: "hi-IN",
  Marathi: "mr-IN",
};

function VoiceAssistant({ reportText, onToast, language = "English" }) {
  const [status, setStatus] = useState("idle");
  const [shown, setShown] = useState(false);

  useEffect(() => {
    return () => {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    };
  }, []);

  const stop = () => {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setStatus("idle");
  };

  const play = () => {
    setShown(true);
    setStatus("speaking");
    if (!("speechSynthesis" in window)) {
      setStatus("unsupported");
      onToast?.("Voice playback is not supported in this browser.");
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(reportText);
      utterance.rate = 0.95;
      utterance.lang = SPEECH_LANGUAGES[language] || "en-IN";
      utterance.onend = () => setStatus("idle");
      utterance.onerror = () => setStatus("idle");
      window.speechSynthesis.speak(utterance);
    } catch {
      setStatus("unsupported");
      onToast?.("Could not start voice playback.");
    }
  };

  return (
    <Card className="border-dashed border-primary">
      <div className="flex items-center gap-md">
        <div className="relative flex h-14 w-14 shrink-0 items-center justify-center rounded-full border-2 border-primary bg-primary-container text-on-primary-container">
          <HeartPulse className="h-6 w-6" aria-hidden="true" />
          {status === "speaking" ? (
            <span className="absolute inset-[-4px] animate-ping rounded-full border border-primary/30" />
          ) : null}
        </div>
        <div className="flex flex-1 flex-col gap-xs">
          <div className="flex items-center justify-between gap-sm">
            <span className="font-title text-title-md text-on-surface-card">Voice assistant</span>
            <span className="rounded-full bg-primary-container px-2.5 py-1 font-label text-label-sm text-on-primary-container">
              {status === "speaking" ? "Speaking" : "Ready"}
            </span>
          </div>
          <p className="font-body text-body-md text-muted">Hear today’s report read aloud in a calm voice.</p>
        </div>
      </div>

      {shown ? (
        <div className="mt-md flex flex-col gap-xs rounded-control bg-primary-container p-md text-on-primary-container">
          <div className="flex items-center justify-between gap-sm">
            <span className="font-label text-label-sm">
              {status === "speaking" ? "Speaking today’s report…" : "Today’s report"}
            </span>
            {status === "speaking" ? (
              <button type="button" onClick={stop} className="inline-flex items-center gap-1 font-label text-label-sm underline">
                <Square className="h-3.5 w-3.5" aria-hidden="true" />
                Stop
              </button>
            ) : null}
          </div>
          <p className="font-body text-body-md">{reportText}</p>
        </div>
      ) : null}

      <button
        type="button"
        onClick={status === "speaking" ? stop : play}
        className="mt-md inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control bg-primary px-md py-2 font-label text-label-lg text-on-primary transition-opacity hover:opacity-95"
      >
        {status === "speaking" ? <Square className="h-4 w-4" aria-hidden="true" /> : <Volume2 className="h-5 w-5" aria-hidden="true" />}
        {status === "speaking" ? "Stop reading" : shown ? "Play again" : "Play today’s report aloud"}
      </button>
    </Card>
  );
}

function GlanceTile({ icon: Icon, label, value, tone = "default" }) {
  return (
    <div className="flex items-center gap-md rounded-card border border-outline bg-surface-card p-md">
      <div
        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-control ${
          tone === "amber"
            ? "bg-amber-container text-on-amber-container"
            : tone === "subtle"
              ? "bg-surface-subtle text-on-surface-subtle"
              : "bg-primary-container text-on-primary-container"
        }`}
      >
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>
      <div className="flex min-w-0 flex-col">
        <span className="font-label text-label-sm text-muted">{label}</span>
        <span className="truncate font-label text-label-lg text-on-surface-card">{value}</span>
      </div>
    </div>
  );
}

export default function TodayView({
  data,
  source,
  members = [],
  welcomeName = "Divyanshi",
  language = "English",
  ackMap = {},
  onAck,
  onReport,
  onToast,
  telegramConnected = false,
  onConnectTelegram,
}) {
  const days = data?.days || [];
  const today = todayFromData(data);
  const primary = members.find((member) => member.primary) || members[0] || {
    call: data?.parent?.name || "Papa",
    name: data?.parent?.name || "Papa",
    phone: "",
    time: "07:30",
  };
  const call = primary.call || primary.name || "Papa";
  const primaryCity = primary.city || data?.parent?.city || "Belagavi";
  const level = today.level || "green";
  const tone = statusTone(level);
  const weather = useMemo(() => weatherFromDay(days[0]), [days]);
  const [liveWeather, setLiveWeather] = useState(weather);
  const [refreshing, setRefreshing] = useState(false);
  const [selectedDay, setSelectedDay] = useState(null);
  const weatherTouched = useRef(false);

  useEffect(() => {
    if (!weatherTouched.current) setLiveWeather(weather);
  }, [weather]);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(async () => {
      setRefreshing(true);
      try {
        const next = await fetchWeatherForCity(primaryCity);
        if (cancelled) return;
        weatherTouched.current = true;
        setLiveWeather(next);
      } catch {
        if (!cancelled) setLiveWeather(weather);
      } finally {
        if (!cancelled) setRefreshing(false);
      }
    }, 300);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [primaryCity, weather]);

  const refreshWeather = async () => {
    setRefreshing(true);
    try {
      const next = await fetchWeatherForCity(primaryCity);
      weatherTouched.current = true;
      setLiveWeather(next);
      onToast?.("Weather refreshed.");
    } catch {
      weatherTouched.current = true;
      setLiveWeather((current) => ({ ...current, ...weather, summary: weather.summary || "cold morning" }));
      onToast?.("Could not reach the weather service. Showing the check-in weather.");
    } finally {
      setRefreshing(false);
    }
  };

  const report = useMemo(() => reportForDays(days, primary), [days, primary]);
  const hasToday = Boolean(today.date);
  const heroTitle =
    level === "red"
      ? `${call} needs attention now`
      : level === "amber"
        ? `Something changed with ${call} today`
        : hasToday
          ? `${call} is okay today`
          : `No check-in from ${call} yet`;
  const heroBody =
    today.summary ||
    (hasToday
      ? "The check-in arrived, but there is no written summary yet."
      : `The next check-in is scheduled around ${reminderSummary(primary)}.`);
  const HeroIcon = level === "green" ? CheckCircle2 : AlertTriangle;
  const symptomsText =
    (today.symptoms || []).length > 0
      ? (today.symptoms || []).map((item) => symptomLabel(item.kind)).join(", ")
      : "None";
  const tempText = `${liveWeather.temp}°C · ${liveWeather.safe ? "Pleasant" : "Chilly"}`;

  const voiceReport = hasToday
    ? `${heroTitle}. ${heroBody} Mood is ${moodLabel(today.mood).toLowerCase()}. Medicine: ${medsLabel(today.meds_taken).toLowerCase()}. Symptoms: ${symptomsText.toLowerCase()}. Weather is ${liveWeather.temp} degrees Celsius, ${liveWeather.summary.toLowerCase()}, ${liveWeather.safe ? "safe to go outside" : "better to stay warm indoors until the sun is up"}.`
    : `${heroTitle}. ${heroBody}`;

  const otherMembers = members.filter((member) => !member.primary);

  return (
    <div className="flex animate-fade-up flex-col gap-lg">
      {source === "mock" ? (
        <p className="rounded-control border border-amber-container bg-amber-container px-md py-sm font-label text-label-sm text-on-amber-container">
          Preview data is showing. Your family’s live check-ins will replace it when connected.
        </p>
      ) : null}
      {source === "live" && Number(data?.seeded_days) > 0 ? (
        <p className="rounded-control border border-amber-container bg-amber-container px-md py-sm font-label text-label-sm text-on-amber-container">
          Earlier days are seeded for illustration; today’s check-in is live.
        </p>
      ) : null}
      {source === "live" && !telegramConnected && onConnectTelegram ? (
        <Card className="flex flex-col gap-sm border-primary">
          <div className="flex items-start gap-sm">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-control bg-primary-container text-on-primary-container">
              <Send className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="flex flex-col gap-xs">
              <h2 className="font-title text-title-md text-on-surface-card">Connect Telegram</h2>
              <p className="font-body text-body-md text-muted">
                Link your Telegram to receive check-ins, alerts, and a message when a parent joins.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onConnectTelegram}
            className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control bg-primary px-md py-2 font-label text-label-lg text-on-primary transition-opacity hover:opacity-95"
          >
            <Send className="h-5 w-5" aria-hidden="true" />
            Connect Telegram
          </button>
        </Card>
      ) : null}

      <Card className="flex flex-col gap-md">
        <div className="flex items-start justify-between gap-md">
          <div className="flex flex-col gap-xs">
            <span className="font-label text-label-sm text-muted">
              {call}
              {today.date ? ` · ${formatDate(today.date, { weekday: "short" })}` : ""}
            </span>
            <h1 className="text-balance font-headline text-headline-lg text-on-surface-card">{heroTitle}</h1>
          </div>
          <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${tone.iconBox}`}>
            <HeroIcon className="h-[22px] w-[22px]" aria-hidden="true" />
          </div>
        </div>

        <p className="text-pretty font-body text-body-lg text-on-surface-card">{heroBody}</p>

        {level !== "green" ? (
          <div
            className={`flex items-start gap-sm rounded-control p-md ${
              level === "red"
                ? "bg-red-container text-on-red-container"
                : "bg-amber-container text-on-amber-container"
            }`}
          >
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <p className="font-label text-label-md">
              {level === "red"
                ? "Please call now. If you cannot reach them, call 112 or 108."
                : "Worth a calm call when you have a minute. No diagnosis is being made."}
            </p>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center gap-sm pt-xs">
          {primary.phone ? (
            <a
              href={`tel:${primary.phone.replace(/[^\d+]/g, "")}`}
              className={`inline-flex min-h-[44px] items-center justify-center gap-2 rounded-control px-lg py-2 font-label text-label-lg transition-opacity hover:opacity-95 ${tone.button}`}
            >
              <Phone className="h-4 w-4" aria-hidden="true" />
              Call {call}
            </a>
          ) : (
            <button
              type="button"
              onClick={() => onToast?.(`Add ${call}’s phone number in Members to enable one-tap calling.`)}
              className={`inline-flex min-h-[44px] items-center justify-center gap-2 rounded-control px-lg py-2 font-label text-label-lg transition-opacity hover:opacity-95 ${tone.button}`}
            >
              <Phone className="h-4 w-4" aria-hidden="true" />
              Call {call}
            </button>
          )}
          <button
            type="button"
            onClick={onReport}
            className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-control border border-outline bg-surface px-lg py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
          >
            <BarChart3 className="h-4 w-4" aria-hidden="true" />
            Weekly report
          </button>
        </div>
      </Card>

      <button
        type="button"
        onClick={onReport}
        className="flex items-center gap-md rounded-card border border-outline bg-primary-container p-lg text-left text-on-primary-container shadow-soft transition-transform hover:-translate-y-0.5"
      >
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-control bg-surface-card/70">
          <FileHeart className="h-5 w-5" aria-hidden="true" />
        </span>
        <span className="flex flex-1 flex-col">
          <span className="font-title text-title-md">Weekly doctor report</span>
          <span className="font-label text-label-sm">
            {report.total
              ? `${report.patterns.length} pattern${report.patterns.length === 1 ? "" : "s"} to review · ${levelLabel(report.highest)}`
              : "A calm summary for the next doctor conversation"}
          </span>
        </span>
        <ChevronRight className="h-5 w-5 shrink-0" aria-hidden="true" />
      </button>

      <VoiceAssistant reportText={voiceReport} onToast={onToast} language={language} />

      <section className="flex flex-col gap-sm" aria-labelledby="glance-title">
        <h2 id="glance-title" className="font-title text-title-md text-on-surface">
          Today at a glance
        </h2>
        <div className="grid grid-cols-2 gap-sm">
          <GlanceTile icon={MoodIcon} label="Mood" value={moodLabel(today.mood)} />
          <GlanceTile icon={Pill} label="Medicine" value={medsLabel(today.meds_taken)} />
          <GlanceTile icon={HeartPulse} label="Symptoms" value={symptomsText} tone="subtle" />
          <GlanceTile icon={liveWeather.safe ? CloudSun : Snowflake} label="Weather" value={tempText} tone={liveWeather.safe ? "default" : "amber"} />
        </div>
      </section>

      <Card className="flex flex-col gap-md">
        <div className="flex items-start justify-between gap-sm">
          <div className="flex flex-col gap-xs">
            <span className="font-label text-label-sm text-muted">
              Weather check · {liveWeather.city || primaryCity}
            </span>
            <span className="text-balance font-title text-title-md tabular-nums text-on-surface-card">
              {liveWeather.temp}°C · Feels like {liveWeather.feels}°C
            </span>
          </div>
          <span
            className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 font-label text-label-sm ${
              liveWeather.safe
                ? "bg-primary-container text-on-primary-container"
                : "bg-amber-container text-on-amber-container"
            }`}
          >
            {liveWeather.safe ? <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> : <Snowflake className="h-4 w-4" aria-hidden="true" />}
            {liveWeather.safe ? "Safe to go out" : "Wait until 10:30 AM"}
          </span>
        </div>

        <p className="text-pretty font-body text-body-md text-on-surface-card">
          {liveWeather.safe
            ? `Mild weather (wind ${liveWeather.wind} km/h). A short outdoor walk is comfortable with a light sweater.`
            : `Chilly air and wind around ${liveWeather.wind} km/h. A warm shawl and waiting for the sun is the gentler choice.`}
        </p>

        <button
          type="button"
          onClick={refreshWeather}
          disabled={refreshing}
          className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle disabled:opacity-60"
        >
          <RefreshCw className={`h-[18px] w-[18px] ${refreshing ? "animate-spin" : ""}`} aria-hidden="true" />
          {refreshing ? "Refreshing…" : "Refresh weather"}
        </button>
      </Card>

      {otherMembers.length ? (
        <section className="flex flex-col gap-sm" aria-labelledby="others-title">
          <h2 id="others-title" className="font-title text-title-md text-on-surface">
            Also in the family
          </h2>
          {otherMembers.map((member) => {
            const memberDays = data?.member_days?.[member.id] || [];
            const latest = memberDays.find((day) => day.date === today.date) || memberDays[0];
            const latestLevel = latest?.level || "green";
            return (
              <div
                key={member.id}
                className="flex flex-col gap-sm rounded-card border border-outline bg-surface-card p-lg"
              >
                <div className="flex items-center justify-between gap-md">
                  <div className="flex min-w-0 flex-col gap-xs">
                    <span className="font-title text-title-md text-on-surface-card">{member.call || member.name}</span>
                    {normalizeReminders(member).map((reminder) => (
                      <span
                        key={reminder.id}
                        className="font-body text-body-md tabular-nums text-muted"
                      >
                        {reminder.label ? `${reminder.label} · ` : ""}
                        {formatClock(reminder.time)} · {reminder.days}
                      </span>
                    ))}
                  </div>
                  <StatusBadge
                    level={latestLevel}
                    label={latest ? levelLabel(latestLevel) : "Upcoming"}
                    className="shrink-0"
                  />
                </div>
                {latest?.summary ? (
                  <p className="font-body text-body-md text-on-surface-card">
                    {latest.date === today.date ? "Today: " : `${formatDate(latest.date)}: `}
                    {latest.summary}
                  </p>
                ) : (
                  <p className="font-body text-body-md text-muted">No check-in from {member.call || member.name} yet.</p>
                )}
              </div>
            );
          })}
        </section>
      ) : null}

      <WeekTimeline days={days} onSelect={setSelectedDay} />
      <FlagsList days={days} />

      <AlertsSection
        alerts={data?.alerts || []}
        familyName={welcomeName}
        ackMap={ackMap}
        onAck={onAck}
      />

      <DayDetailModal day={selectedDay} onClose={() => setSelectedDay(null)} />

      <p className="pb-sm text-center font-label text-label-sm text-muted">
        Sab Theek Hai is a family communication tool, not a medical device.
      </p>
    </div>
  );
}
