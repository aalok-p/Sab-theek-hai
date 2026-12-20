import { useMemo } from "react";
import { AlertTriangle, CheckCircle2, CloudFog, Pill, Smile, Thermometer, XCircle } from "lucide-react";
import { formatDate, medsLabel, moodLabel, symptomLabel, weekdayShort } from "../lib/family.js";
import { Modal, StatusBadge } from "./ui.jsx";

const FLAG_LINES = {
  red_chest_breath: "Chest pain or breathlessness mentioned",
  red_fall_hurt: "A fall, or a hard slip",
  red_speech_face: "Speech, face or confusion change mentioned",
  red_faint: "Fainting mentioned together with dizziness",
  red_co_risk: "Closed-room heating together with a symptom",
  backstop_red_words: "A red-flag word was heard",
  amber_co_env: "Heating in a closed room",
  amber_dizzy_2_of_7: "Dizziness on 2 or more days this week",
  amber_meds_2_of_7: "Medicine missed on 2 or more days this week",
  amber_dizzy_and_meds: "Dizziness and a missed medicine within 3 days — worth a call",
  amber_downplay_3: "Said they were fine while mentioning a change on 3 days",
  amber_mood_3: "Low or anxious mood for 3 days in a row",
  amber_activity: "Stopped a regular walk after a slip or fog",
};

const SEVERITY = { red: 0, amber: 1, green: 2 };

function collectFlags(days) {
  const seen = new Map();
  for (const day of days || []) {
    const level = day.level || "green";
    for (const ruleId of day.flags || []) {
      const existing = seen.get(ruleId);
      if (!existing || SEVERITY[level] < SEVERITY[existing.level]) {
        seen.set(ruleId, { ruleId, level, date: day.date });
      }
    }
  }
  return [...seen.values()].sort((a, b) => SEVERITY[a.level] - SEVERITY[b.level]);
}

export function WeekTimeline({ days = [], onSelect }) {
  const ordered = useMemo(() => [...days].reverse(), [days]);
  const today = days[0]?.date;

  return (
    <section aria-labelledby="week-title" className="flex flex-col gap-sm">
      <div className="flex items-baseline justify-between gap-sm">
        <h2 id="week-title" className="font-title text-title-md text-on-surface">
          Last 7 days
        </h2>
        <span className="font-label text-label-sm text-muted">oldest → newest</span>
      </div>

      {ordered.length === 0 ? (
        <div className="rounded-card border border-outline bg-surface-card p-lg font-body text-body-md text-muted">
          No check-ins yet.
        </div>
      ) : (
        <div className="thin-scrollbar -mx-1 flex snap-x gap-sm overflow-x-auto px-1 pb-2" role="list">
          {ordered.map((day) => {
            const level = day.level || "green";
            const tone =
              level === "red"
                ? "border-red bg-red-container/30"
                : level === "amber"
                  ? "border-amber bg-amber-container/30"
                  : "border-primary bg-surface-card";
            const temp = day.weather?.temp_c;
            return (
              <button
                key={day.date}
                type="button"
                role="listitem"
                onClick={() => onSelect?.(day)}
                className={`flex min-h-[154px] w-[92px] shrink-0 snap-start flex-col gap-xs rounded-card border border-l-4 border-outline bg-surface-card p-sm text-left shadow-soft transition-transform hover:-translate-y-0.5 ${tone} ${
                  day.date === today ? "ring-2 ring-primary/25" : ""
                }`}
              >
                <div className="flex w-full items-baseline justify-between gap-xs">
                  <span className="font-label text-label-sm uppercase tracking-wide text-muted">
                    {weekdayShort(day.date)}
                  </span>
                  <span className="font-label text-label-md tabular-nums text-on-surface">
                    {formatDate(day.date, { month: undefined })}
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-1 text-on-surface">
                  <Smile className="h-4 w-4" aria-hidden="true" />
                  {day.meds_taken === "yes" ? <Pill className="h-4 w-4" aria-hidden="true" /> : null}
                  {Number(temp) < 12 ? <CloudFog className="h-4 w-4" aria-hidden="true" /> : null}
                </div>

                <div className="flex flex-wrap gap-1">
                  {(day.symptoms || []).length === 0 ? (
                    <span className="font-label text-label-sm text-muted">No symptoms</span>
                  ) : (
                    (day.symptoms || []).slice(0, 2).map((symptom, index) => (
                      <span
                        key={`${symptom.kind}-${index}`}
                        className="rounded-full border border-outline bg-surface px-1.5 py-0.5 font-label text-[10px] leading-4 text-on-surface"
                      >
                        {symptomLabel(symptom.kind)}
                      </span>
                    ))
                  )}
                </div>

                <div className="mt-auto flex flex-col gap-1">
                  {day.seeded ? (
                    <span className="w-fit rounded bg-amber-container px-1 py-0.5 font-label text-[10px] uppercase tracking-wide text-on-amber-container">
                      seeded
                    </span>
                  ) : null}
                  <span className="line-clamp-2 font-label text-[11px] leading-4 text-muted">
                    {day.summary || "No summary"}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}

export function FlagsList({ days = [] }) {
  const flags = collectFlags(days);
  return (
    <section aria-labelledby="flags-title" className="flex flex-col gap-sm">
      <h2 id="flags-title" className="font-title text-title-md text-on-surface">
        What stood out this week
      </h2>
      <div className="rounded-card border border-outline bg-surface-card px-lg py-sm shadow-soft">
        {flags.length === 0 ? (
          <p className="py-sm font-body text-body-md text-muted">No flags fired this week.</p>
        ) : (
          <ul className="flex flex-col">
            {flags.map((flag) => (
              <li key={flag.ruleId} className="flex items-start gap-2 border-b border-outline py-sm last:border-0">
                <span
                  className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                    flag.level === "red" ? "bg-red" : flag.level === "amber" ? "bg-amber" : "bg-primary"
                  }`}
                  aria-hidden="true"
                />
                <span className="font-body text-body-md text-on-surface">
                  {FLAG_LINES[flag.ruleId] || flag.ruleId}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

export function DayDetailModal({ day, onClose }) {
  if (!day) return null;
  const level = day.level || "green";
  return (
    <Modal open={Boolean(day)} title={formatDate(day.date, { weekday: "long" })} onClose={onClose}>
      <div className="flex flex-col gap-md">
        <div className="flex items-center justify-between gap-sm">
          <StatusBadge level={level} label={`${level[0].toUpperCase()}${level.slice(1)} day`} />
          {day.seeded ? (
            <span className="rounded bg-amber-container px-2 py-1 font-label text-label-sm text-on-amber-container">
              Seeded for illustration
            </span>
          ) : (
            <span className="rounded bg-primary-container px-2 py-1 font-label text-label-sm text-on-primary-container">
              Live check-in
            </span>
          )}
        </div>

        <p className="font-body text-body-lg text-on-surface-card">
          {day.summary || "No written summary for this day."}
        </p>

        <div className="grid grid-cols-2 gap-sm">
          <div className="rounded-control border border-outline bg-surface p-md">
            <span className="font-label text-label-sm text-muted">Mood</span>
            <p className="font-label text-label-lg text-on-surface">{moodLabel(day.mood)}</p>
          </div>
          <div className="rounded-control border border-outline bg-surface p-md">
            <span className="font-label text-label-sm text-muted">Medicine</span>
            <p className="font-label text-label-lg text-on-surface">{medsLabel(day.meds_taken)}</p>
          </div>
          <div className="rounded-control border border-outline bg-surface p-md">
            <span className="font-label text-label-sm text-muted">Weather</span>
            <p className="font-label text-label-lg tabular-nums text-on-surface">
              {day.weather?.temp_c !== undefined ? `${Math.round(Number(day.weather.temp_c))}°C` : "Not recorded"}
            </p>
          </div>
          <div className="rounded-control border border-outline bg-surface p-md">
            <span className="font-label text-label-sm text-muted">Symptoms</span>
            <p className="font-label text-label-lg text-on-surface">
              {(day.symptoms || []).length
                ? (day.symptoms || []).map((symptom) => symptomLabel(symptom.kind)).join(", ")
                : "None"}
            </p>
          </div>
        </div>

        {(day.flags || []).length ? (
          <div className="flex flex-col gap-xs">
            <span className="font-label text-label-md text-on-surface">Flags</span>
            <div className="flex flex-wrap gap-xs">
              {(day.flags || []).map((flag) => (
                <span key={flag} className="rounded-full border border-outline bg-surface px-2 py-1 font-label text-label-sm text-muted">
                  {FLAG_LINES[flag] || flag}
                </span>
              ))}
            </div>
          </div>
        ) : null}

        {(day.evidence || []).length ? (
          <div className="flex flex-col gap-xs rounded-control bg-surface-subtle p-md">
            <span className="font-label text-label-sm text-muted">Short, structured evidence</span>
            {(day.evidence || []).map((line, index) => (
              <p key={index} className="font-body text-body-md text-on-surface">
                {line}
              </p>
            ))}
          </div>
        ) : null}
      </div>
    </Modal>
  );
}

export function AlertIcon({ level }) {
  if (level === "red") return <XCircle className="h-5 w-5" aria-hidden="true" />;
  if (level === "amber") return <AlertTriangle className="h-5 w-5" aria-hidden="true" />;
  return <CheckCircle2 className="h-5 w-5" aria-hidden="true" />;
}

export function SmallIcon({ type }) {
  if (type === "weather") return <Thermometer className="h-4 w-4" aria-hidden="true" />;
  return null;
}
