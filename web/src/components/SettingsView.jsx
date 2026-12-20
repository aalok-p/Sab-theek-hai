import { useState } from "react";
import {
  BarChart3,
  Check,
  Copy,
  LogOut,
  Palette,
  PauseCircle,
  PlayCircle,
  RotateCcw,
  Send,
  ShieldCheck,
  Smartphone,
  Users,
} from "lucide-react";
import { THEMES } from "../lib/family.js";
import { Card, Field, inputClass } from "./ui.jsx";

export default function SettingsView({
  settings,
  familyName,
  onUpdate,
  onSendTest,
  onCopyLink,
  onCopyParentLink,
  telegramConnected = false,
  onConnectTelegram,
  onParentView,
  onOpenReport,
  onLock,
  onReset,
  onToast,
}) {
  const [confirmReset, setConfirmReset] = useState(false);

  return (
    <div className="flex animate-fade-up flex-col gap-lg">
      <div className="flex flex-col gap-xs">
        <h1 className="font-headline text-headline-lg text-on-surface">Settings</h1>
        <p className="font-body text-body-md text-muted">
          Appearance, language, check-in controls, and privacy for {familyName}.
        </p>
      </div>

      <Card className="flex flex-col gap-md">
        <div className="flex items-center gap-sm">
          <span className="flex h-9 w-9 items-center justify-center rounded-control bg-primary-container text-on-primary-container">
            <Palette className="h-[18px] w-[18px]" aria-hidden="true" />
          </span>
          <h2 className="font-title text-title-md text-on-surface-card">Appearance &amp; language</h2>
        </div>

        <div className="flex flex-col gap-xs">
          <span className="font-label text-label-md text-on-surface">Color palette</span>
          <div className="grid grid-cols-2 gap-sm" role="group" aria-label="Color palette">
            {THEMES.map((theme) => {
              const active = settings.theme === theme.id;
              return (
                <button
                  key={theme.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onUpdate({ theme: theme.id })}
                  className={`flex min-h-[44px] items-center gap-sm rounded-control border px-md py-sm text-left font-label text-label-md transition-colors ${
                    active
                      ? "border-primary bg-primary-container text-on-primary-container"
                      : "border-outline bg-surface text-on-surface hover:bg-surface-subtle"
                  }`}
                >
                  <span
                    className="h-4 w-4 shrink-0 rounded-full border border-black/10"
                    style={{ backgroundColor: theme.swatch }}
                    aria-hidden="true"
                  />
                  <span className="flex-1">{theme.label}</span>
                  {active ? <Check className="h-4 w-4" aria-hidden="true" /> : null}
                </button>
              );
            })}
          </div>
        </div>

        <div className="border-t border-outline pt-md">
          <Field
            label="Dashboard &amp; voice language"
            hint={`Saved preference. Dashboard labels are currently English; read-aloud voice uses ${settings.childLanguage}.`}
          >
            <select
              className={inputClass}
              value={settings.childLanguage}
              onChange={(event) => onUpdate({ childLanguage: event.target.value })}
            >
              <option>English</option>
              <option>Hindi</option>
              <option>Hinglish</option>
              <option>Marathi</option>
            </select>
          </Field>
        </div>
      </Card>

      <Card className="flex flex-col gap-md">
        <div className="flex items-center gap-sm">
          <span className="flex h-9 w-9 items-center justify-center rounded-control bg-primary-container text-on-primary-container">
            {settings.paused ? (
              <PauseCircle className="h-[18px] w-[18px]" aria-hidden="true" />
            ) : (
              <PlayCircle className="h-[18px] w-[18px]" aria-hidden="true" />
            )}
          </span>
          <h2 className="font-title text-title-md text-on-surface-card">Check-in controls</h2>
        </div>

        <label className="flex min-h-[44px] cursor-pointer items-center justify-between gap-md">
          <div className="flex flex-col">
            <span className="font-body text-body-md text-on-surface-card">Pause all check-ins</span>
            <span className="font-label text-label-sm text-muted">
              {settings.paused
                ? "Morning messages and reminders are paused."
                : "Temporarily stop morning messages and reminder ladders."}
            </span>
          </div>
          <input
            type="checkbox"
            checked={Boolean(settings.paused)}
            onChange={(event) => onUpdate({ paused: event.target.checked })}
            className="h-5 w-5 rounded-sm border-outline accent-[var(--primary)] focus:ring-primary"
          />
        </label>

        <button
          type="button"
          onClick={onSendTest}
          disabled={settings.paused}
          className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-lg text-on-surface transition-colors hover:bg-surface-subtle disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Smartphone className="h-[18px] w-[18px]" aria-hidden="true" />
          {settings.paused ? "Resume check-ins to send a test" : "Send a test check-in"}
        </button>
      </Card>

      <Card className="flex flex-col gap-sm">
        <div className="flex items-center gap-sm">
          <span className="flex h-9 w-9 items-center justify-center rounded-control bg-primary-container text-on-primary-container">
            <ShieldCheck className="h-[18px] w-[18px]" aria-hidden="true" />
          </span>
          <h2 className="font-title text-title-md text-on-surface-card">Privacy</h2>
        </div>
        <p className="font-body text-body-md text-muted">
          We store short structured summaries and alert history. Raw audio recordings and full transcripts are
          deleted right after processing. This tool never diagnoses or gives medicine advice.
        </p>
      </Card>

      <Card className="flex flex-col gap-md">
        <div className="flex items-center gap-sm">
          <span className="flex h-9 w-9 items-center justify-center rounded-control bg-primary-container text-on-primary-container">
            <Users className="h-[18px] w-[18px]" aria-hidden="true" />
          </span>
          <h2 className="font-title text-title-md text-on-surface-card">Family access &amp; previews</h2>
        </div>

        <button
          type="button"
          onClick={onCopyLink}
          className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
        >
          <Copy className="h-[18px] w-[18px]" aria-hidden="true" />
          Copy family dashboard link
        </button>

        <button
          type="button"
          onClick={onCopyParentLink}
          className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
        >
          <Copy className="h-[18px] w-[18px]" aria-hidden="true" />
          Copy parent view link
        </button>

        <button
          type="button"
          onClick={onConnectTelegram}
          className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
        >
          <Send className="h-[18px] w-[18px]" aria-hidden="true" />
          {telegramConnected ? "Open Telegram (connected)" : "Connect Telegram"}
        </button>

        <button
          type="button"
          onClick={onOpenReport}
          className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
        >
          <BarChart3 className="h-[18px] w-[18px]" aria-hidden="true" />
          Open weekly report
        </button>

        <button
          type="button"
          onClick={onParentView}
          className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
        >
          <Smartphone className="h-[18px] w-[18px]" aria-hidden="true" />
          Preview parent view
        </button>
      </Card>

      <Card className="flex flex-col gap-md">
        <h2 className="font-title text-title-md text-on-surface-card">Demo &amp; session</h2>
        <button
          type="button"
          onClick={onLock}
          className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-on-surface transition-colors hover:bg-surface-subtle"
        >
          <LogOut className="h-[18px] w-[18px]" aria-hidden="true" />
          Lock dashboard &amp; return to unlock
        </button>

        {confirmReset ? (
          <div className="flex flex-col gap-sm rounded-control border border-red-container bg-red-container p-sm">
            <p className="font-label text-label-sm text-on-red-container">
              Reset local members, settings, notes, and replies back to the demo?
            </p>
            <div className="grid grid-cols-2 gap-sm">
              <button
                type="button"
                onClick={() => setConfirmReset(false)}
                className="min-h-[44px] rounded-control border border-outline bg-surface-card px-md font-label text-label-md text-on-surface"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  setConfirmReset(false);
                  onReset?.();
                }}
                className="min-h-[44px] rounded-control bg-red px-md font-label text-label-md text-on-red"
              >
                Reset demo
              </button>
            </div>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setConfirmReset(true)}
            className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-control border border-outline bg-surface px-md py-2 font-label text-label-md text-red transition-colors hover:bg-red-container"
          >
            <RotateCcw className="h-[18px] w-[18px]" aria-hidden="true" />
            Reset demo data
          </button>
        )}
      </Card>

      <p className="pb-sm text-center font-label text-label-sm text-muted">
        Family communication tool · Not a medical device
      </p>
    </div>
  );
}
