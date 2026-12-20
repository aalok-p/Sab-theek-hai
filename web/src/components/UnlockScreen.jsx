import { useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  HeartHandshake,
  Link2Off,
  LockKeyhole,
  LockOpen,
  Mail,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Field, inputClass, primaryButtonClass, secondaryButtonClass } from "./ui.jsx";

export default function UnlockScreen({
  mode = "new",
  familyName = "The Sharma Family",
  city = "Belagavi",
  message = "",
  onDemo,
  onSetup,
  onExpired,
  onBack,
  onTelegram,
}) {
  const [contact, setContact] = useState("");
  const [sent, setSent] = useState(false);

  const sendMagicLink = (event) => {
    event.preventDefault();
    if (!contact.trim()) return;
    setSent(true);
  };

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-between gap-xl px-lg py-xl">
      <header className="flex flex-col items-center gap-sm pt-md text-center">
        <div className="flex h-12 w-12 items-center justify-center rounded-card bg-primary-container text-on-primary-container">
          <HeartHandshake className="h-6 w-6" aria-hidden="true" />
        </div>
        <div className="flex flex-col gap-xs">
          <h1 className="font-headline text-headline-lg text-on-surface">Sab Theek Hai</h1>
          <p className="font-body text-body-md text-muted">Calm daily check-ins for your family</p>
        </div>
        {mode === "new" ? (
          <div className="mt-sm inline-flex items-center gap-xs rounded-control bg-surface-subtle p-xs">
            <span className="rounded-sm bg-surface-card px-md py-xs font-label text-label-sm text-on-surface shadow-sm">
              Family unlock
            </span>
            <button
              type="button"
              onClick={onExpired}
              className="rounded-sm px-md py-xs font-label text-label-sm text-muted transition-colors hover:text-on-surface"
            >
              Link issue
            </button>
          </div>
        ) : null}
      </header>

      <main className="flex flex-1 flex-col justify-center gap-lg">
        {mode === "loading" ? (
          <section className="flex animate-fade-up flex-col gap-lg">
            <div className="flex items-center gap-sm self-center rounded-control bg-primary-container px-lg py-md text-on-primary-container">
              <Sparkles className="h-[18px] w-[18px]" aria-hidden="true" />
              <span className="font-label text-label-md">Welcome back, Divyanshi</span>
            </div>

            <article className="flex flex-col items-center gap-lg rounded-card border border-outline bg-surface-card p-xl text-center shadow-soft">
              <div className="flex h-14 w-14 items-center justify-center rounded-full bg-primary-container text-on-primary-container">
                <LockOpen className="h-7 w-7" aria-hidden="true" />
              </div>
              <div className="flex flex-col gap-xs">
                <h2 className="font-headline text-headline-md text-on-surface-card">Opening the dashboard…</h2>
                <p className="font-body text-body-md text-muted">
                  {familyName} · {city}
                </p>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-subtle">
                <div className="h-full w-2/3 animate-pulse rounded-full bg-primary" />
              </div>
              <p className="font-label text-label-md text-muted">No password needed with your private family link</p>
            </article>
          </section>
        ) : null}

        {mode === "expired" ? (
          <section className="flex animate-fade-up flex-col gap-lg">
            <article className="flex flex-col gap-lg rounded-card border border-outline bg-surface-card p-xl shadow-soft">
              <header className="flex flex-col items-center gap-sm text-center">
                <div className="flex h-14 w-14 items-center justify-center rounded-full bg-amber-container text-on-amber-container">
                  <Link2Off className="h-7 w-7" aria-hidden="true" />
                </div>
                <h2 className="font-headline text-headline-md text-on-surface-card">This family link is not active</h2>
                <p className="font-body text-body-md text-muted">
                  {message || "Ask for a fresh link, or open the Telegram bot to continue."}
                </p>
              </header>

              <footer className="flex flex-col gap-md">
                <button type="button" onClick={onDemo} className={primaryButtonClass}>
                  <HeartHandshake className="h-5 w-5" aria-hidden="true" />
                  Open demo dashboard
                </button>
                <button type="button" onClick={onSetup} className={secondaryButtonClass}>
                  Start a new family setup
                </button>
                <button
                  type="button"
                  onClick={onBack}
                  className="inline-flex min-h-[44px] items-center justify-center gap-2 font-label text-label-md text-muted transition-colors hover:text-on-surface"
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  Back to unlock
                </button>
              </footer>
            </article>
          </section>
        ) : null}

        {mode === "new" ? (
          <section className="flex animate-fade-up flex-col gap-lg">
            <article className="flex flex-col gap-lg rounded-card border border-outline bg-surface-card p-xl shadow-soft">
              <header className="flex flex-col gap-xs">
                <div className="mb-sm flex h-11 w-11 items-center justify-center rounded-control bg-primary-container text-on-primary-container">
                  <LockKeyhole className="h-5 w-5" aria-hidden="true" />
                </div>
                <h2 className="font-headline text-headline-md text-on-surface-card">Unlock your family space</h2>
                <p className="font-body text-body-md text-muted">
                  Sign in without a password. Your parent never needs to log in.
                </p>
              </header>

              {sent ? (
                <div className="flex flex-col gap-sm rounded-control bg-primary-container p-lg text-on-primary-container">
                  <div className="flex items-center gap-sm">
                    <Mail className="h-5 w-5" aria-hidden="true" />
                    <span className="font-label text-label-lg">Magic link sent</span>
                  </div>
                  <p className="font-body text-body-md">
                    In this demo, use the private family link below. In production, the link would arrive at{" "}
                    <strong>{contact}</strong>.
                  </p>
                  <button type="button" onClick={onDemo} className={primaryButtonClass}>
                    Open demo dashboard
                  </button>
                </div>
              ) : (
                <form className="flex flex-col gap-md" onSubmit={sendMagicLink}>
                  <button type="button" onClick={onTelegram || onDemo} className={primaryButtonClass}>
                    <Send className="h-5 w-5" aria-hidden="true" />
                    Continue with Telegram
                  </button>

                  <div className="flex items-center gap-md">
                    <div className="h-px flex-1 bg-outline" />
                    <span className="font-label text-label-sm text-muted">or get a magic link</span>
                    <div className="h-px flex-1 bg-outline" />
                  </div>

                  <Field label="Email or phone number">
                    <input
                      className={inputClass}
                      value={contact}
                      onChange={(event) => setContact(event.target.value)}
                      placeholder="divyanshi@example.com or +91 98..."
                      autoComplete="email"
                      inputMode="email"
                    />
                  </Field>

                  <button type="submit" disabled={!contact.trim()} className={secondaryButtonClass}>
                    <Mail className="h-5 w-5" aria-hidden="true" />
                    Send magic link
                  </button>
                </form>
              )}

              <div className="flex items-center gap-sm rounded-control border border-dashed border-outline bg-surface p-sm">
                <ShieldCheck className="h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
                <p className="font-label text-label-sm text-muted">
                  Private family links keep the dashboard personal. No passwords, no app for your parent.
                </p>
              </div>
            </article>

            <button type="button" onClick={onSetup} className={secondaryButtonClass}>
              <Sparkles className="h-5 w-5" aria-hidden="true" />
              Set up a new family
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </section>
        ) : null}
      </main>

      <footer className="flex flex-col gap-xs pb-sm text-center">
        <p className="font-label text-label-md text-muted">Family communication tool · Not a medical device</p>
      </footer>
    </div>
  );
}
