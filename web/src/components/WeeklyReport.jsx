import { useMemo, useState } from "react";
import {
  ArrowLeft,
  BarChart3,
  Check,
  CheckCircle2,
  Copy,
  FileText,
  Plus,
  Snowflake,
  Stethoscope,
} from "lucide-react";
import { copyText } from "../api.js";
import {
  levelLabel,
  moodLabel,
  reportForDays,
  statusTone,
  weekdayShort,
  weekRangeLabel,
} from "../lib/family.js";
import { Card, EmptyState, StatusBadge, inputClass, primaryButtonClass } from "./ui.jsx";

function DayDot({ day }) {
  const level = day.level || "green";
  const cold = day.weather?.fog || Number(day.weather?.temp_c) < 12;
  const cls =
    level === "red"
      ? "bg-red-container text-on-red-container"
      : level === "amber"
        ? "bg-amber-container text-on-amber-container"
        : "bg-primary-container text-on-primary-container";
  return (
    <div className="flex flex-col items-center gap-xs" title={day.summary || day.date}>
      <span className="font-label text-label-sm text-muted">{weekdayShort(day.date).slice(0, 1)}</span>
      <span className={`flex h-9 w-9 items-center justify-center rounded-full ${cls}`}>
        {cold ? <Snowflake className="h-4 w-4" aria-hidden="true" /> : <Check className="h-4 w-4" aria-hidden="true" />}
      </span>
    </div>
  );
}

export default function WeeklyReport({
  members = [],
  data,
  questions = {},
  onAddQuestion,
  onBack,
  onToast,
}) {
  const [selectedId, setSelectedId] = useState(() => members.find((member) => member.primary)?.id || members[0]?.id);
  const [checked, setChecked] = useState({});
  const [newQuestion, setNewQuestion] = useState("");
  const [copied, setCopied] = useState(false);

  const selected = members.find((member) => member.id === selectedId) || members[0];
  const days = selected?.primary ? data?.days || [] : [];
  const report = useMemo(() => reportForDays(days, selected), [days, selected]);
  const savedQuestions = questions[selected?.id] || [];
  const questionList = [...report.defaultQuestions, ...savedQuestions];
  const tone = statusTone(report.highest);

  const addQuestion = () => {
    const value = newQuestion.trim();
    if (!value || !selected) return;
    onAddQuestion?.(selected.id, value);
    setNewQuestion("");
  };

  const summaryLines = useMemo(() => {
    const lines = [...report.summary];
    if (report.total > 0) {
      lines.push(`Patterns worth mentioning: ${report.patterns.join(" ")}`);
      lines.push(`Suggested next step: ${report.action}`);
    }
    return lines;
  }, [report]);

  const copySummary = async () => {
    const title = `Sab Theek Hai weekly summary for ${selected?.call || selected?.name || "family member"}`;
    const text = `${title}\n${weekRangeLabel(report)}\n\n- ${summaryLines.join("\n- ")}`;
    try {
      const ok = await copyText(text);
      setCopied(true);
      onToast?.(ok ? "Doctor summary copied." : "Copy is not available in this browser.");
      setTimeout(() => setCopied(false), 1800);
    } catch {
      onToast?.("Could not copy the summary.");
    }
  };

  if (!selected) {
    return (
      <div className="mx-auto flex min-h-screen w-full max-w-md flex-col gap-lg px-lg py-lg">
        <EmptyState
          icon={FileText}
          title="No family members yet"
          body="Add a parent first, then the weekly report will build itself from their check-ins."
          action={
            <button type="button" onClick={onBack} className={primaryButtonClass}>
              Back to dashboard
            </button>
          }
        />
      </div>
    );
  }

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-md flex-col gap-lg px-lg py-lg">
      <header className="flex items-center justify-between gap-sm">
        <div className="flex items-center gap-sm">
          <button
            type="button"
            onClick={onBack}
            aria-label="Back to Today dashboard"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-control border border-outline bg-surface-card text-on-surface transition-colors hover:bg-surface-subtle"
          >
            <ArrowLeft className="h-5 w-5" aria-hidden="true" />
          </button>
          <div className="flex flex-col">
            <span className="font-headline text-headline-md text-on-surface">Weekly report</span>
            <span className="font-label text-label-md tabular-nums text-muted">{weekRangeLabel(report)}</span>
          </div>
        </div>
        <StatusBadge level={report.highest} label={levelLabel(report.highest)} />
      </header>

      <main className="flex flex-1 animate-fade-up flex-col gap-lg pb-xl">
        {members.length > 1 ? (
          <div className="grid grid-cols-2 gap-sm" role="group" aria-label="Select family member">
            {members.map((member) => {
              const active = member.id === selected.id;
              return (
                <button
                  key={member.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setSelectedId(member.id)}
                  className={`min-h-[44px] rounded-control px-md py-sm font-label text-label-md transition-colors ${
                    active
                      ? "bg-primary text-on-primary"
                      : "border border-outline bg-surface-card text-on-surface hover:bg-surface-subtle"
                  }`}
                >
                  {member.call || member.name}
                </button>
              );
            })}
          </div>
        ) : null}

        {report.total === 0 ? (
          <div className="flex items-start gap-sm rounded-control border border-dashed border-outline bg-surface-card p-lg">
            <BarChart3 className="mt-0.5 h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
            <p className="font-body text-body-md text-muted">
              No check-ins have arrived for {selected.call || selected.name} yet. The report will build itself from
              their first 7 days.
            </p>
          </div>
        ) : (
          <>
            <Card className="flex flex-col gap-md">
              <div className="flex items-center justify-between gap-sm">
                <h1 className="font-title text-title-md text-on-surface-card">7-day check-in rhythm</h1>
                <span className="font-label text-label-sm tabular-nums text-primary">
                  {report.replied} of {report.total} days
                </span>
              </div>
              <div className="grid grid-cols-7 gap-xs text-center">
                {[...report.days].reverse().map((day) => (
                  <DayDot key={day.date} day={day} />
                ))}
              </div>
            </Card>

            <div className="grid grid-cols-2 gap-sm">
              <div className="flex flex-col gap-xs rounded-card border border-outline bg-surface-card p-md">
                <span className="font-label text-label-sm text-muted">Medicine</span>
                <span className="font-title text-title-md tabular-nums text-on-surface-card">
                  {report.medsYes} / {report.total} taken
                </span>
              </div>
              <div className="flex flex-col gap-xs rounded-card border border-outline bg-surface-card p-md">
                <span className="font-label text-label-sm text-muted">Mood</span>
                <span className="font-title text-title-md text-on-surface-card">
                  {report.moodGood >= Math.ceil(report.total / 2) ? "Mostly good" : "Mixed"}
                </span>
              </div>
              <div className="flex flex-col gap-xs rounded-card border border-outline bg-surface-card p-md">
                <span className="font-label text-label-sm text-muted">Dizziness</span>
                <span className="font-title text-title-md tabular-nums text-on-surface-card">
                  {report.dizzyDays} day{report.dizzyDays === 1 ? "" : "s"}
                </span>
              </div>
              <div className="flex flex-col gap-xs rounded-card border border-outline bg-surface-card p-md">
                <span className="font-label text-label-sm text-muted">Cold mornings</span>
                <span className="font-title text-title-md tabular-nums text-on-surface-card">
                  {report.coldDays} day{report.coldDays === 1 ? "" : "s"}
                </span>
              </div>
            </div>
          </>
        )}

        <Card className="flex flex-col gap-md">
          <div className="flex items-start justify-between gap-sm">
            <div className="flex flex-col gap-xs">
              <span className="font-label text-label-sm text-muted">Doctor conversation</span>
              <h2 className="font-headline text-headline-md text-on-surface-card">Visit summary</h2>
            </div>
            <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${tone.iconBox}`}>
              <Stethoscope className="h-5 w-5" aria-hidden="true" />
            </span>
          </div>

          <ul className="flex list-disc flex-col gap-sm pl-5 font-body text-body-md text-on-surface-card">
            {summaryLines.map((line, index) => (
              <li key={index}>{line}</li>
            ))}
          </ul>

          <div className={`rounded-control p-md font-label text-label-sm ${tone.badge}`}>
            {report.total
              ? `${selected.call || selected.name}: ${levelLabel(report.highest)} across ${report.total} check-in${report.total === 1 ? "" : "s"}. This is a conversation prompt, not a diagnosis.`
              : "Nothing to summarise yet. This is a conversation prompt, not a diagnosis."}
          </div>

          <button type="button" onClick={copySummary} className={`${primaryButtonClass} w-full`}>
            {copied ? <CheckCircle2 className="h-[18px] w-[18px]" aria-hidden="true" /> : <Copy className="h-[18px] w-[18px]" aria-hidden="true" />}
            {copied ? "Copied for doctor" : "Copy summary for doctor"}
          </button>
        </Card>

        <Card className="flex flex-col gap-md">
          <h2 className="font-title text-title-md text-on-surface-card">Questions for the doctor</h2>

          <div className="flex flex-col gap-sm">
            {questionList.map((question, index) => {
              const key = `${selected.id}-${index}`;
              return (
                <label key={key} className="flex min-h-[44px] cursor-pointer items-start gap-sm py-xs">
                  <input
                    type="checkbox"
                    checked={Boolean(checked[key])}
                    onChange={(event) => setChecked((current) => ({ ...current, [key]: event.target.checked }))}
                    className="mt-1 h-5 w-5 shrink-0 rounded-sm border-outline accent-[var(--primary)]"
                  />
                  <span
                    className={`font-body text-body-md ${
                      checked[key] ? "text-muted line-through" : "text-on-surface-card"
                    }`}
                  >
                    {question}
                  </span>
                </label>
              );
            })}
          </div>

          <div className="flex items-center gap-sm border-t border-outline pt-md">
            <input
              value={newQuestion}
              onChange={(event) => setNewQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") addQuestion();
              }}
              placeholder="Add a question for next visit..."
              className={`${inputClass} flex-1`}
            />
            <button
              type="button"
              onClick={addQuestion}
              disabled={!newQuestion.trim()}
              className="inline-flex min-h-[44px] items-center justify-center gap-1 rounded-control bg-primary-container px-md font-label text-label-md text-on-primary-container transition-opacity hover:opacity-90 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add
            </button>
          </div>
        </Card>

        <p className="text-center font-label text-label-sm text-muted">
          Generated from the last 7 check-ins. Suggested next step: {report.action}
        </p>
      </main>
    </div>
  );
}
