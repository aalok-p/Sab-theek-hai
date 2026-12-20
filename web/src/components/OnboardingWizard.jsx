import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Bot,
  CheckCircle2,
  Clock,
  HeartHandshake,
  MapPin,
  MessageCircleHeart,
  ShieldCheck,
  Sparkles,
  UserRound,
  UserRoundPlus,
} from "lucide-react";
import { formatClock, makeId, newReminder, normalizeMember, normalizeReminders, reminderSummary } from "../lib/family.js";
import RemindersEditor from "./RemindersEditor.jsx";
import { Card, Field, inputClass, primaryButtonClass, secondaryButtonClass } from "./ui.jsx";

const DRAFT_KEY = "sth.onboarding.draft.v1";

function loadDraft() {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed?.member1) return null;
    const member1 = normalizeMember(parsed.member1);
    const member2 = normalizeMember(parsed.member2 || { time: "08:15", days: "Mon – Sat" });
    return {
      ...parsed,
      member1: { ...member1, city: member1.city || "Belagavi" },
      member2: { ...member2, city: member2.city || "Belagavi" },
    };
  } catch {
    return null;
  }
}

function defaultForm(store) {
  const first = store.members?.[0];
  return {
    welcomeName: store.welcomeName || "Divyanshi",
    familyName: store.familyName || "The Singh Family",
    member1: {
      name: first?.name || "Ramesh Singh",
      call: first?.call || "Papa",
      city: first?.city || "Belagavi",
      phone: first?.phone || "+91 98230 12345",
      tg: first?.tg || "@papa_Singh",
      reminders: normalizeReminders(
        first || { time: "07:30", days: "Every day" }
      ),
      desc: first?.desc || "Mild knee stiffness in winter; takes morning BP tablet after breakfast.",
      parentAddon: first?.parentAddon || "Prefers Hindi voice notes after tea",
      childAddon: first?.childAddon || "Remind to drink warm water before walk",
    },
    showExtra: false,
    member2: {
      name: "Sunita Singh",
      call: "Mummy",
      city: "Belagavi",
      phone: "+91 98230 67890",
      tg: "@mummy_Singh",
      reminders: [newReminder({ label: "Morning check-in", time: "08:15", days: "Mon – Sat" })],
      desc: "Evening joint aches when cold; likes a short voice chat after breakfast.",
      parentAddon: "Likes short Hinglish prompts",
      childAddon: "Check if she went for her terrace walk",
    },
  };
}

export default function OnboardingWizard({ store, onBack, onComplete }) {
  const [step, setStep] = useState(1);
  const [form, setForm] = useState(() => loadDraft() || defaultForm(store));
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify(form));
    } catch {
      // Draft saving is a convenience; setup still works without it.
    }
  }, [form]);

  const patch = (key, value) => setForm((current) => ({ ...current, [key]: value }));
  const patchMember = (which, key, value) =>
    setForm((current) => ({ ...current, [which]: { ...current[which], [key]: value } }));

  const goTo = (next) => {
    setError("");
    setStep(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const continueFromFirst = () => {
    if (!form.welcomeName.trim()) {
      setError("Tell us your name so the welcomes feel personal.");
      return;
    }
    if (!form.member1.name.trim() || !form.member1.call.trim()) {
      setError("Add your parent’s name and what you call them.");
      return;
    }
    if (!form.member1.city.trim()) {
      setError("Add your parent’s current city or area so we can fetch their real-time weather.");
      return;
    }
    goTo(2);
  };

  const continueFromSecond = () => {
    if (form.showExtra && (!form.member2.name.trim() || !form.member2.call.trim())) {
      setError("Add a name and a preferred call name for the second member, or remove the extra form.");
      return;
    }
    if (form.showExtra && !form.member2.city.trim()) {
      setError("Add the second member’s current city or area for their real-time weather.");
      return;
    }
    goTo(3);
  };

  const finish = async () => {
    if (submitting) return;
    const members = [
      normalizeMember({
        ...form.member1,
        id: "primary",
        role: "parent",
        primary: true,
      }),
    ];
    const secondId = makeId("member");
    if (form.showExtra) {
      members.push(
        normalizeMember({
          ...form.member2,
          id: secondId,
          role: "parent",
          primary: false,
        })
      );
    }
    setSubmitting(true);
    setError("");
    try {
      await onComplete({
        welcomeName: form.welcomeName.trim() || "Divyanshi",
        familyName: form.familyName.trim() || `The ${form.member1.call || "Family"} Family`,
        members,
        primary: members[0],
      });
      try {
        localStorage.removeItem(DRAFT_KEY);
      } catch {
        // Ignore storage cleanup failures.
      }
    } catch (err) {
      setError(err?.message || "Could not save your family right now. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const stepLabels = ["", "Add members", "Other members", "Ready"];
  const addedMembers = [
    form.member1,
    ...(form.showExtra ? [form.member2] : []),
  ].filter((member) => member.name?.trim() || member.call?.trim());

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-md flex-col gap-lg px-lg py-lg">
      <header className="flex flex-col gap-md">
        <div className="flex items-center justify-between gap-sm">
          <button
            type="button"
            onClick={() => (step > 1 ? goTo(step - 1) : onBack())}
            aria-label="Go back"
            className="flex h-11 w-11 items-center justify-center rounded-control border border-outline bg-surface-card text-on-surface-card transition-colors hover:bg-surface-subtle"
          >
            <ArrowLeft className="h-5 w-5" aria-hidden="true" />
          </button>

          <span className="font-label text-label-md tabular-nums text-muted">
            Step {step} of 3 · {stepLabels[step]}
          </span>
          <div className="h-11 w-11" aria-hidden="true" />
        </div>

        <div className="grid grid-cols-3 gap-xs" role="progressbar" aria-valuemin="1" aria-valuemax="3" aria-valuenow={step}>
          {[1, 2, 3].map((item) => (
            <div
              key={item}
              className={`h-1.5 rounded-full transition-colors duration-state-change ${
                item <= step ? "bg-primary" : "bg-surface-subtle"
              }`}
            />
          ))}
        </div>
      </header>

      <main className="flex flex-1 flex-col gap-lg pb-lg">
        {error ? (
          <div role="alert" className="rounded-control border border-red-container bg-red-container p-md font-label text-label-md text-on-red-container">
            {error}
          </div>
        ) : null}

        {step === 1 ? (
          <section className="flex animate-fade-up flex-col gap-lg">
            <div className="flex flex-col gap-xs">
              <div className="mb-sm flex h-11 w-11 items-center justify-center rounded-control bg-primary-container text-on-primary-container">
                <HeartHandshake className="h-5 w-5" aria-hidden="true" />
              </div>
              <h1 className="font-headline text-headline-lg text-balance text-on-surface">Add Members</h1>
              <p className="font-body text-body-md text-pretty text-muted">
                Set up a family member’s details and their own check-in schedule. You can change everything later.
              </p>
            </div>

            <Card className="flex flex-col gap-md">
              <div className="grid grid-cols-2 gap-md">
                <Field label="Your name">
                  <input
                    className={inputClass}
                    value={form.welcomeName}
                    onChange={(event) => patch("welcomeName", event.target.value)}
                    placeholder="e.g., Divyanshi"
                    autoComplete="given-name"
                  />
                </Field>
                <Field label="Family name">
                  <input
                    className={inputClass}
                    value={form.familyName}
                    onChange={(event) => patch("familyName", event.target.value)}
                    placeholder="e.g., The Singh Family"
                  />
                </Field>
              </div>

              <div className="grid grid-cols-2 gap-md border-t border-outline pt-md">
                <Field label="Parent’s name">
                  <input
                    className={inputClass}
                    value={form.member1.name}
                    onChange={(event) => patchMember("member1", "name", event.target.value)}
                    placeholder="Ramesh Singh"
                    autoComplete="name"
                  />
                </Field>
                <Field label="What to call them">
                  <input
                    className={inputClass}
                    value={form.member1.call}
                    onChange={(event) => patchMember("member1", "call", event.target.value)}
                    placeholder="Papa"
                  />
                </Field>
              </div>

              <div className="grid grid-cols-2 gap-md">
                <Field label="Phone number">
                  <input
                    className={`${inputClass} tabular-nums`}
                    type="tel"
                    value={form.member1.phone}
                    onChange={(event) => patchMember("member1", "phone", event.target.value)}
                    placeholder="+91 98230 12345"
                    autoComplete="tel"
                  />
                </Field>
                <Field label="Telegram user ID">
                  <input
                    className={inputClass}
                    value={form.member1.tg}
                    onChange={(event) => patchMember("member1", "tg", event.target.value)}
                    placeholder="@papa_Singh"
                  />
                </Field>
              </div>

              <Field
                label="Parent’s current city / area"
                hint="Used to fetch their real-time weather report and weather-aware outdoor reminders."
              >
                <input
                  className={inputClass}
                  value={form.member1.city}
                  onChange={(event) => patchMember("member1", "city", event.target.value)}
                  placeholder="e.g., Belagavi, Karnataka"
                  autoComplete="address-level2"
                />
              </Field>

              <div className="border-t border-outline pt-md">
                <RemindersEditor
                  reminders={form.member1.reminders}
                  onChange={(reminders) => patchMember("member1", "reminders", reminders)}
                />
              </div>

              <Field label="What are they going through?" hint="Short context helps the check-in feel personal. It is never shown as a medical record.">
                <textarea
                  rows={2}
                  className={inputClass}
                  value={form.member1.desc}
                  onChange={(event) => patchMember("member1", "desc", event.target.value)}
                  placeholder="Describe any health context, routines, or medicines..."
                />
              </Field>

              <div className="flex items-start gap-sm rounded-control border border-dashed border-outline bg-surface p-md">
                <Bot className="mt-0.5 h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
                <div className="flex flex-col gap-xs">
                  <span className="font-label text-label-md text-on-surface">Telegram check-ins · weather-aware</span>
                  <span className="font-label text-label-sm text-muted">
                    One short voice check-in is sent on this schedule. Cold or foggy mornings also get a gentle outdoor-safety reminder.
                  </span>
                </div>
              </div>

              <div className="flex flex-col gap-sm border-t border-outline pt-md">
                <span className="font-label text-label-md text-on-surface">Optional add-on notes</span>
                <Field label="From parent’s side">
                  <input
                    className={inputClass}
                    value={form.member1.parentAddon}
                    onChange={(event) => patchMember("member1", "parentAddon", event.target.value)}
                    placeholder="e.g., Prefers Hindi voice notes after tea"
                  />
                </Field>
                <Field label="From your side">
                  <input
                    className={inputClass}
                    value={form.member1.childAddon}
                    onChange={(event) => patchMember("member1", "childAddon", event.target.value)}
                    placeholder="e.g., Remind to drink warm water before walk"
                  />
                </Field>
              </div>
            </Card>

            <div className="flex items-start gap-sm rounded-control bg-primary-container p-md text-on-primary-container">
              <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
              <p className="font-label text-label-sm">
                Your parent never logs in or installs an app. They only reply to Telegram voice check-ins.
              </p>
            </div>

            <button type="button" onClick={continueFromFirst} className={primaryButtonClass}>
              Save &amp; continue
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </section>
        ) : null}

        {step === 2 ? (
          <section className="flex animate-fade-up flex-col gap-lg">
            <div className="flex flex-col gap-xs">
              <h1 className="font-headline text-headline-lg text-balance text-on-surface">Add another family member?</h1>
              <p className="font-body text-body-md text-pretty text-muted">
                Optional. Each person gets their own customizable schedule and check-ins.
              </p>
            </div>

            <Card className="flex items-center justify-between gap-md">
              <div className="flex items-center gap-md">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary-container text-on-primary-container">
                  <UserRound className="h-5 w-5" aria-hidden="true" />
                </div>
                <div className="flex flex-col">
                  <span className="font-title text-title-md text-on-surface-card">
                    {form.member1.call} {form.member1.name ? `(${form.member1.name})` : ""}
                  </span>
                  <span className="font-label text-label-md tabular-nums text-muted">
                    {reminderSummary(form.member1)}
                  </span>
                  <span className="inline-flex items-center gap-1 font-label text-label-sm text-muted">
                    <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                    {form.member1.city}
                  </span>
                </div>
              </div>
              <span className="rounded-full bg-primary-container px-2.5 py-1 font-label text-label-sm text-on-primary-container">
                Added
              </span>
            </Card>

            {!form.showExtra ? (
              <button
                type="button"
                onClick={() => patch("showExtra", true)}
                className={secondaryButtonClass}
              >
                <UserRoundPlus className="h-5 w-5" aria-hidden="true" />
                Add another family member
              </button>
            ) : (
              <Card className="flex animate-fade-up flex-col gap-md">
                <div className="flex items-center justify-between">
                  <h2 className="font-title text-title-md text-on-surface-card">Second family member</h2>
                  <button
                    type="button"
                    onClick={() => patch("showExtra", false)}
                    className="min-h-[44px] font-label text-label-md text-muted transition-colors hover:text-on-surface"
                  >
                    Remove
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-md">
                  <Field label="Name">
                    <input
                      className={inputClass}
                      value={form.member2.name}
                      onChange={(event) => patchMember("member2", "name", event.target.value)}
                      placeholder="e.g., Sunita Singh"
                    />
                  </Field>
                  <Field label="What to call them">
                    <input
                      className={inputClass}
                      value={form.member2.call}
                      onChange={(event) => patchMember("member2", "call", event.target.value)}
                      placeholder="e.g., Mummy"
                    />
                  </Field>
                </div>

                <div className="grid grid-cols-2 gap-md">
                  <Field label="Phone number">
                    <input
                      className={`${inputClass} tabular-nums`}
                      type="tel"
                      value={form.member2.phone}
                      onChange={(event) => patchMember("member2", "phone", event.target.value)}
                      placeholder="+91 98..."
                    />
                  </Field>
                  <Field label="Telegram user ID">
                    <input
                      className={inputClass}
                      value={form.member2.tg}
                      onChange={(event) => patchMember("member2", "tg", event.target.value)}
                      placeholder="@mummy_Singh"
                    />
                  </Field>
                </div>

                <Field
                  label="Second member’s current city / area"
                  hint="Used to fetch their real-time weather report and weather-aware outdoor reminders."
                >
                  <input
                    className={inputClass}
                    value={form.member2.city}
                    onChange={(event) => patchMember("member2", "city", event.target.value)}
                    placeholder="e.g., Belagavi, Karnataka"
                    autoComplete="address-level2"
                  />
                </Field>

                <div className="border-t border-outline pt-md">
                  <RemindersEditor
                    reminders={form.member2.reminders}
                    onChange={(reminders) => patchMember("member2", "reminders", reminders)}
                  />
                </div>

                <Field label="What are they going through?">
                  <textarea
                    rows={2}
                    className={inputClass}
                    value={form.member2.desc}
                    onChange={(event) => patchMember("member2", "desc", event.target.value)}
                    placeholder="Describe their routine, comfort, or needs..."
                  />
                </Field>

                <div className="flex flex-col gap-sm border-t border-outline pt-md">
                  <Field label="Add-on from parent’s side">
                    <input
                      className={inputClass}
                      value={form.member2.parentAddon}
                      onChange={(event) => patchMember("member2", "parentAddon", event.target.value)}
                      placeholder="e.g., Likes short Hinglish prompts"
                    />
                  </Field>
                  <Field label="Add-on from your side">
                    <input
                      className={inputClass}
                      value={form.member2.childAddon}
                      onChange={(event) => patchMember("member2", "childAddon", event.target.value)}
                      placeholder="e.g., Check if she went for her walk"
                    />
                  </Field>
                </div>
              </Card>
            )}

            <div className="flex flex-col gap-sm">
              <button type="button" onClick={continueFromSecond} className={primaryButtonClass}>
                Continue
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => {
                  if (form.showExtra) patch("showExtra", false);
                  goTo(3);
                }}
                className="min-h-[44px] w-full font-label text-label-md text-muted transition-colors hover:text-on-surface"
              >
                Skip adding another member
              </button>
            </div>
          </section>
        ) : null}

        {step === 3 ? (
          <section className="flex animate-fade-up flex-col gap-lg">
            <Card className="flex flex-col items-center gap-lg p-xl text-center">
              <div className="flex h-16 w-16 items-center justify-center rounded-full bg-primary-container text-on-primary-container">
                <CheckCircle2 className="h-8 w-8" aria-hidden="true" />
              </div>
              <div className="flex flex-col gap-xs">
                <h1 className="font-headline text-headline-lg text-on-surface-card">All set for your family</h1>
                <p className="font-body text-body-md text-pretty text-muted">
                  Each member gets check-ins on their own schedule. You can edit or add members anytime from the dashboard.
                </p>
              </div>

              <div className="flex w-full flex-col gap-sm text-left">
                {addedMembers.map((member, index) => (
                  <div
                    key={`${member.name}-${index}`}
                    className="flex items-center justify-between gap-sm rounded-control border border-outline bg-surface p-md"
                  >
                    <div className="flex items-center gap-sm">
                      <span className="flex h-9 w-9 items-center justify-center rounded-full bg-primary-container text-on-primary-container">
                        <UserRound className="h-[18px] w-[18px]" aria-hidden="true" />
                      </span>
                      <div className="flex flex-col">
                        <span className="font-label text-label-lg text-on-surface">
                          {member.call || member.name}
                        </span>
                        <span className="font-label text-label-sm text-muted">{member.name}</span>
                        <span className="inline-flex items-center gap-1 font-label text-label-sm text-muted">
                          <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                          {member.city}
                        </span>
                      </div>
                    </div>
                    <div className="flex flex-col items-end gap-xs">
                      {normalizeReminders(member).map((reminder) => (
                        <span
                          key={reminder.id}
                          className="inline-flex items-center gap-1 font-label text-label-sm tabular-nums text-muted"
                        >
                          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                          {formatClock(reminder.time)} · {reminder.days}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex w-full items-start gap-sm rounded-control bg-primary-container p-md text-left text-on-primary-container">
                <MessageCircleHeart className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                <p className="font-label text-label-sm">
                  Next: your parent receives a Telegram invite. Once they say “Haan”, tomorrow’s check-in starts automatically.
                </p>
              </div>

              <button type="button" onClick={finish} disabled={submitting} className={`${primaryButtonClass} w-full disabled:opacity-60`}>
                <Sparkles className="h-5 w-5" aria-hidden="true" />
                {submitting ? "Saving your family…" : "Open home dashboard"}
              </button>
            </Card>
          </section>
        ) : null}
      </main>
    </div>
  );
}
