import { useEffect, useState } from "react";
import {
  ArrowLeft,
  Check,
  CheckCircle2,
  Clock,
  Heart,
  Home,
  Mic,
  Phone,
  Plus,
  RefreshCw,
  Send,
  Settings,
  Snowflake,
  Sun,
  Trash2,
  SlidersHorizontal,
  UserRoundPlus,
} from "lucide-react";
import { fetchWeatherForCity, telegramBotUrl } from "../api.js";
import {
  THEMES,
  formatClock,
  makeId,
  normalizeMember,
  normalizeReminders,
  reminderSummary,
  weatherFromDay,
} from "../lib/family.js";
import RemindersEditor from "./RemindersEditor.jsx";
import {
  Card,
  Field,
  Modal,
  StatusBadge,
  inputClass,
  primaryButtonClass,
  secondaryButtonClass,
} from "./ui.jsx";

const PARENT_TABS = [
  { id: "today", label: "Today", subtitle: "Parent dashboard · Namaste", icon: Home },
  { id: "setup", label: "My setup", subtitle: "My setup & add-ons", icon: SlidersHorizontal },
  { id: "settings", label: "Settings", subtitle: "Language & privacy", icon: Settings },
];

function weatherCopy(weather) {
  if (weather.safe) {
    return {
      title: `${weather.temp}°C · Pleasant winter sun`,
      meta: `Feels like ${weather.feels}°C · Wind ${weather.wind} km/h`,
      badge: "Safe to go out",
      en: "Pleasant winter weather outside. Safe for a short walk with a light sweater.",
      hi: "बाहर मौसम सुहावना है। हल्का स्वेटर पहनकर थोड़ी देर टहलना सुरक्षित है।",
    };
  }
  return {
    title: `${weather.temp}°C · Chilly winter air`,
    meta: `Feels like ${weather.feels}°C · Wind ${weather.wind} km/h`,
    badge: "Wait until 10:30 AM",
    en: "Chilly winter morning. Wear a warm shawl or wait until the sun is up before stepping out.",
    hi: "सुबह हल्की ठंड और कोहरा है। बाहर निकलने से पहले गर्म शॉल पहनें या 10:30 बजे धूप निकलने का इंतज़ार करें।",
  };
}

export default function ParentView({
  data,
  store,
  onUpdate,
  onSettingsUpdate,
  onSaveMember,
  onAddContact,
  onRemoveContact,
  onBack,
  onToast,
}) {
  const [tab, setTab] = useState("today");
  const [weather, setWeather] = useState(() => weatherFromDay(data?.days?.[0]));
  const [refreshing, setRefreshing] = useState(false);
  const [savingSetup, setSavingSetup] = useState(false);
  const [newNote, setNewNote] = useState("");
  const [contactOpen, setContactOpen] = useState(false);
  const [contactForm, setContactForm] = useState({ name: "", relation: "Family", contact: "" });

  const members = store.members || [];
  const primary = members.find((member) => member.primary) || members[0] || {
    id: "primary",
    name: data?.parent?.name || "Papa",
    call: data?.parent?.name || "Papa",
    city: data?.parent?.city || "Belagavi",
    time: "07:30",
    days: "Every day",
    desc: "",
  };
  const city = primary.city || data?.parent?.city || "Belagavi";
  const settings = store.settings || {};
  const contacts = store.contacts || [];
  const notes = store.notes || [];
  const reply = store.parentReply;
  const reminderDone = store.reminderDone || {};
  const reminders = normalizeReminders(primary);

  useEffect(() => {
    let cancelled = false;
    setWeather(weatherFromDay(data?.days?.[0]));
    const timer = setTimeout(async () => {
      setRefreshing(true);
      try {
        const next = await fetchWeatherForCity(city);
        if (!cancelled) setWeather(next);
      } catch {
        // Keep the last check-in weather when the live service is unavailable.
      } finally {
        if (!cancelled) setRefreshing(false);
      }
    }, 400);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [city, data]);

  const updatePrimary = (patch) => {
    onUpdate((current) => ({
      ...current,
      members: (current.members || []).map((member) =>
        member.id === primary.id ? normalizeMember({ ...member, ...patch }) : member
      ),
    }));
  };

  const toggleReminder = (reminderId) => {
    const next = !reminderDone[reminderId];
    onUpdate((current) => ({
      ...current,
      reminderDone: {
        ...(current.reminderDone || {}),
        [reminderId]: next,
      },
    }));
    onToast?.(next ? "Marked as taken." : "Marked as not taken.");
  };

  const refreshWeather = async () => {
    setRefreshing(true);
    try {
      const next = await fetchWeatherForCity(city);
      setWeather(next);
      onToast?.("Weather refreshed.");
    } catch {
      onToast?.("Could not reach the weather service. Showing the last known weather.");
    } finally {
      setRefreshing(false);
    }
  };

  const sendReply = (type) => {
    onUpdate({ parentReply: type });
    onToast?.(type === "good" ? "Preview reply saved: feeling good today." : "Preview reply saved: need a quick call.");
  };

  const openVoiceNote = () => {
    try {
      const url = telegramBotUrl();
      window.open(url, "_blank", "noopener,noreferrer");
    } catch {
      onToast?.("Open Telegram and send a voice note to your family bot.");
    }
  };

  const saveSetup = async () => {
    if (savingSetup) return;
    setSavingSetup(true);
    try {
      if (onSaveMember) {
        await onSaveMember(primary);
      } else {
        onToast?.("Setup saved locally.");
      }
    } catch {
      // saveMember already shows the error toast.
    } finally {
      setSavingSetup(false);
    }
  };

  const updateSettings = (patch) => {
    if (onSettingsUpdate) return onSettingsUpdate(patch);
    onUpdate((current) => ({ ...current, settings: { ...current.settings, ...patch } }));
    return Promise.resolve(true);
  };

  const addNote = () => {
    const value = newNote.trim();
    if (!value) return;
    onUpdate((current) => ({ ...current, notes: [...(current.notes || []), value] }));
    setNewNote("");
    onToast?.("Note added.");
  };

  const removeNote = (index) => {
    onUpdate((current) => ({
      ...current,
      notes: (current.notes || []).filter((_, itemIndex) => itemIndex !== index),
    }));
  };

  const saveContact = async () => {
    if (!contactForm.name.trim() || !contactForm.contact.trim()) {
      onToast?.("Add a name and a phone or Telegram ID.");
      return;
    }
    const nextContact = { ...contactForm, id: makeId("contact"), notify: "Red only" };
    if (onAddContact) {
      const ok = await onAddContact(nextContact);
      if (ok === false) return;
    } else {
      onUpdate((current) => ({
        ...current,
        contacts: [...(current.contacts || []), nextContact],
      }));
      onToast?.("Family member added.");
    }
    setContactForm({ name: "", relation: "Family", contact: "" });
    setContactOpen(false);
  };

  const removeContact = async (id) => {
    if (onRemoveContact) {
      await onRemoveContact(id);
      return;
    }
    onUpdate((current) => ({
      ...current,
      contacts: (current.contacts || []).filter((contact) => contact.id !== id),
    }));
  };

  const copy = weatherCopy(weather);
  const placeLabel = weather.city || city;
  const tabMeta = PARENT_TABS.find((item) => item.id === tab) || PARENT_TABS[0];

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-md flex-col pb-24">
      <header className="sticky top-0 z-20 flex items-center justify-between gap-sm border-b border-outline bg-surface px-lg py-md">
        <div className="flex min-w-0 items-center gap-sm">
          <button
            type="button"
            onClick={onBack}
            aria-label="Exit parent preview"
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-control border border-outline bg-surface-card text-on-surface transition-colors hover:bg-surface-subtle"
          >
            <ArrowLeft className="h-[18px] w-[18px]" aria-hidden="true" />
          </button>
          <div className="flex min-w-0 flex-col">
            <span className="font-headline text-headline-md text-on-surface">Sab Theek Hai</span>
            <span className="truncate font-label text-label-md text-muted">{tabMeta.subtitle}</span>
          </div>
        </div>

        <StatusBadge
          level={reply === "unwell" ? "amber" : reply === "good" ? "green" : settings.paused ? "amber" : "green"}
          label={
            reply === "unwell"
              ? "Requested call"
              : reply === "good"
                ? "Replied"
                : settings.paused
                  ? "Paused"
                  : reminderSummary(primary)
          }
          className="shrink-0"
        />
      </header>

      <main className="flex flex-1 animate-fade-up flex-col gap-lg px-lg pt-lg">
        {tab === "today" ? (
          <>
            <Card className="flex flex-col gap-md">
              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-md text-muted">
                  {weather.safe ? "Good morning" : "Good morning"} · {placeLabel}
                </span>
                <h1 className="text-balance font-headline text-headline-lg text-on-surface-card">
                  How are you feeling today?
                </h1>
                <p className="font-body text-hindi-body text-muted" style={{ fontFamily: "'Noto Sans Devanagari', sans-serif" }}>
                  आज आप कैसा महसूस कर रहे हैं?
                </p>
              </div>

              {reply ? (
                <div
                  role="status"
                  className={`flex items-center gap-sm rounded-control p-md ${
                    reply === "good"
                      ? "bg-primary-container text-on-primary-container"
                      : "bg-amber-container text-on-amber-container"
                  }`}
                >
                  {reply === "good" ? (
                    <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
                  ) : (
                    <Phone className="h-5 w-5 shrink-0" aria-hidden="true" />
                  )}
                  <span className="font-label text-label-md">
                    {reply === "good"
                      ? "Preview reply for Divyanshi: Feeling good today."
                      : "Preview reply for Divyanshi: Need a quick call."}
                  </span>
                </div>
              ) : null}

              <div className="grid grid-cols-2 gap-sm">
                <button type="button" onClick={() => sendReply("good")} className={primaryButtonClass}>
                  <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
                  I’m okay
                </button>
                <button
                  type="button"
                  onClick={() => sendReply("unwell")}
                  className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-control bg-amber-container px-md py-sm font-label text-label-lg text-on-amber-container transition-opacity hover:opacity-95"
                >
                  <Phone className="h-5 w-5" aria-hidden="true" />
                  Need help
                </button>
              </div>

              <button type="button" onClick={openVoiceNote} className={`${secondaryButtonClass} w-full`}>
                <Mic className="h-5 w-5" aria-hidden="true" />
                Send voice note on Telegram
              </button>
            </Card>

            <Card className="flex flex-col gap-md">
              <div className="flex items-start justify-between gap-sm">
                <div className="flex flex-col gap-xs">
                  <span className="font-label text-label-sm text-muted">Weather check · {placeLabel}</span>
                  <span className="font-title text-title-md tabular-nums text-on-surface-card">{copy.title}</span>
                  <span className="font-label text-label-sm tabular-nums text-muted">{copy.meta}</span>
                </div>
                <span
                  className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 font-label text-label-sm ${
                    weather.safe
                      ? "bg-primary-container text-on-primary-container"
                      : "bg-amber-container text-on-amber-container"
                  }`}
                >
                  {weather.safe ? <Sun className="h-4 w-4" aria-hidden="true" /> : <Snowflake className="h-4 w-4" aria-hidden="true" />}
                  {copy.badge}
                </span>
              </div>

              <div className="flex flex-col gap-xs">
                <p className="text-pretty font-body text-body-md text-on-surface-card">{copy.en}</p>
                <p className="text-pretty font-body text-hindi-body text-muted" style={{ fontFamily: "'Noto Sans Devanagari', sans-serif" }}>
                  {copy.hi}
                </p>
              </div>

              <button type="button" onClick={refreshWeather} disabled={refreshing} className={`${secondaryButtonClass} w-full`}>
                <RefreshCw className={`h-[18px] w-[18px] ${refreshing ? "animate-spin" : ""}`} aria-hidden="true" />
                {refreshing ? "Refreshing…" : "Refresh weather"}
              </button>
            </Card>

            <Card className="flex flex-col gap-md">
              <div className="flex items-center justify-between gap-sm">
                <div className="flex flex-col gap-xs">
                  <span className="font-label text-label-sm text-muted">Today’s reminders</span>
                  <h2 className="font-title text-title-md text-on-surface-card">Your check-in schedule</h2>
                </div>
                <span className="shrink-0 rounded-full bg-primary-container px-2.5 py-1 font-label text-label-sm text-on-primary-container">
                  {reminders.length} {reminders.length === 1 ? "reminder" : "reminders"}
                </span>
              </div>

              <div className="flex flex-col gap-sm">
                {reminders.map((reminder) => {
                  const done = Boolean(reminderDone[reminder.id]);
                  return (
                    <div
                      key={reminder.id}
                      className="flex items-center justify-between gap-sm rounded-control border border-outline bg-surface p-md"
                    >
                      <div className="flex min-w-0 flex-col gap-xs">
                        <span className="font-label text-label-md text-on-surface">
                          {reminder.label || "Daily check-in"}
                        </span>
                        <span className="inline-flex items-center gap-1 font-label text-label-sm tabular-nums text-muted">
                          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                          {formatClock(reminder.time)} · {reminder.days}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => toggleReminder(reminder.id)}
                        className={`inline-flex min-h-[44px] shrink-0 items-center justify-center gap-1.5 rounded-control border px-md py-sm font-label text-label-md transition-colors ${
                          done
                            ? "border-primary-container bg-primary-container text-on-primary-container"
                            : "border-outline bg-surface-card text-on-surface hover:bg-surface-subtle"
                        }`}
                      >
                        <Check className="h-[18px] w-[18px]" aria-hidden="true" />
                        {done ? "Taken" : "Mark taken"}
                      </button>
                    </div>
                  );
                })}
              </div>
            </Card>

            <div className="flex items-start gap-md rounded-card bg-primary-container p-lg text-on-primary-container">
              <Heart className="mt-0.5 h-[22px] w-[22px] shrink-0" aria-hidden="true" />
              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-sm">Note from Divyanshi</span>
                <p className="font-body text-body-md">{store.childNote || "Remember to drink warm water before your morning walk."}</p>
              </div>
            </div>
          </>
        ) : null}

        {tab === "setup" ? (
          <>
            <div className="flex flex-col gap-xs">
              <h1 className="font-headline text-headline-lg text-on-surface">My setup &amp; add-ons</h1>
              <p className="font-body text-body-md text-muted">Customize your own schedule, notes, and family contacts.</p>
            </div>

            <Card className="flex flex-col gap-md">
              <h2 className="font-title text-title-md text-on-surface-card">My daily schedule</h2>

              <Field
                label="Current city / area"
                hint="Used to fetch the real-time weather report and weather-aware outdoor reminders."
              >
                <input
                  className={inputClass}
                  value={primary.city || ""}
                  onChange={(event) => updatePrimary({ city: event.target.value })}
                  placeholder="e.g., Belagavi, Karnataka"
                  autoComplete="address-level2"
                />
              </Field>

              <RemindersEditor
                reminders={reminders}
                onChange={(nextReminders) => updatePrimary({ reminders: nextReminders })}
              />

              <Field label="What I’m going through">
                <textarea
                  rows={2}
                  value={primary.desc || ""}
                  onChange={(event) => updatePrimary({ desc: event.target.value })}
                  placeholder="Share a short note about your routine or comfort..."
                  className={inputClass}
                />
              </Field>

              <div className="flex items-center justify-between gap-sm rounded-control border border-dashed border-outline bg-surface p-sm">
                <div className="flex items-center gap-sm">
                  <Send className="h-[18px] w-[18px] shrink-0 text-primary" aria-hidden="true" />
                  <div className="flex flex-col">
                    <span className="font-label text-label-sm text-on-surface">Telegram check-ins · weather-aware</span>
                    <span className="font-label text-label-sm text-muted">A calm message for each reminder</span>
                  </div>
                </div>
                <span className="shrink-0 font-label text-label-sm text-muted">Active</span>
              </div>

              <button
                type="button"
                onClick={saveSetup}
                disabled={savingSetup}
                className={`${primaryButtonClass} w-full disabled:opacity-60`}
              >
                {savingSetup ? "Saving setup…" : "Save setup"}
              </button>
            </Card>

            <Card className="flex flex-col gap-md">
              <div className="flex items-center justify-between gap-sm">
                <h2 className="font-title text-title-md text-on-surface-card">My add-on notes</h2>
                <button
                  type="button"
                  onClick={addNote}
                  className="inline-flex min-h-[44px] items-center gap-1 rounded-control bg-primary px-md font-label text-label-sm text-on-primary transition-opacity hover:opacity-95"
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Add note
                </button>
              </div>

              <input
                value={newNote}
                onChange={(event) => setNewNote(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") addNote();
                }}
                placeholder="Add a reminder or preference..."
                className={inputClass}
              />

              {notes.length === 0 ? (
                <p className="font-body text-body-md text-muted">No notes yet. Add a small preference for your check-ins.</p>
              ) : (
                <ul className="flex flex-col gap-sm">
                  {notes.map((note, index) => (
                    <li
                      key={`${note}-${index}`}
                      className="flex items-center justify-between gap-sm rounded-control border border-outline bg-surface px-md py-sm"
                    >
                      <span className="font-body text-body-md text-on-surface">{note}</span>
                      <button
                        type="button"
                        onClick={() => removeNote(index)}
                        aria-label="Delete note"
                        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-sm text-muted transition-colors hover:text-red"
                      >
                        <Trash2 className="h-[18px] w-[18px]" aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card className="flex flex-col gap-md">
              <div className="flex items-center justify-between gap-sm">
                <h2 className="font-title text-title-md text-on-surface-card">People connected</h2>
                <button type="button" onClick={() => setContactOpen(true)} className={secondaryButtonClass}>
                  <UserRoundPlus className="h-4 w-4" aria-hidden="true" />
                  Add member
                </button>
              </div>

              {contacts.length === 0 ? (
                <p className="font-body text-body-md text-muted">No family contacts added yet.</p>
              ) : (
                <ul className="flex flex-col gap-sm">
                  {contacts.map((contact) => (
                    <li
                      key={contact.id}
                      className="flex items-center justify-between gap-sm rounded-control border border-outline bg-surface px-md py-sm"
                    >
                      <div className="flex flex-col">
                        <span className="font-label text-label-md text-on-surface">
                          {contact.name}
                          {contact.relation ? ` (${contact.relation})` : ""}
                        </span>
                        <span className="font-label text-label-sm tabular-nums text-muted">
                          {contact.contact || "Telegram connected"}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => removeContact(contact.id)}
                        aria-label="Remove contact"
                        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-sm text-muted transition-colors hover:text-red"
                      >
                        <Trash2 className="h-[18px] w-[18px]" aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </>
        ) : null}

        {tab === "settings" ? (
          <>
            <div className="flex flex-col gap-xs">
              <h1 className="font-headline text-headline-lg text-on-surface">Settings</h1>
              <p className="font-body text-body-md text-muted">Colors, language, and check-in preferences.</p>
            </div>

            <Card className="flex flex-col gap-md">
              <span className="font-label text-label-md text-on-surface">Color palette</span>
              <div className="grid grid-cols-2 gap-sm" role="group" aria-label="Color palette">
                {THEMES.map((theme) => {
                  const active = settings.theme === theme.id;
                  return (
                    <button
                      key={theme.id}
                      type="button"
                      aria-pressed={active}
                      onClick={() => updateSettings({ theme: theme.id })}
                      className={`flex min-h-[44px] items-center gap-sm rounded-control border px-md py-sm text-left font-label text-label-md transition-colors ${
                        active
                          ? "border-primary bg-primary-container text-on-primary-container"
                          : "border-outline bg-surface text-on-surface hover:bg-surface-subtle"
                      }`}
                    >
                      <span className="h-4 w-4 shrink-0 rounded-full border border-black/10" style={{ backgroundColor: theme.swatch }} aria-hidden="true" />
                      {theme.label}
                    </button>
                  );
                })}
              </div>

              <div className="border-t border-outline pt-md">
                <Field label="Check-in language" hint={`Morning check-ins in ${settings.parentLanguage || "Hindi"}.`}>
                  <select
                    value={settings.parentLanguage || "Hindi"}
                    onChange={(event) => updateSettings({ parentLanguage: event.target.value })}
                    className={inputClass}
                  >
                    <option>Hindi</option>
                    <option>Hinglish</option>
                    <option>English</option>
                  </select>
                </Field>
              </div>

              <label className="flex min-h-[44px] cursor-pointer items-center justify-between gap-md border-t border-outline pt-md">
                <div className="flex flex-col">
                  <span className="font-body text-body-md text-on-surface-card">Pause morning check-ins</span>
                  <span className="font-label text-label-sm text-muted">You can resume anytime.</span>
                </div>
                <input
                  type="checkbox"
                  checked={Boolean(settings.paused)}
                  onChange={(event) => updateSettings({ paused: event.target.checked })}
                  className="h-5 w-5 rounded-sm border-outline accent-[var(--primary)]"
                />
              </label>
            </Card>

            <Card className="flex flex-col gap-xs">
              <h2 className="font-title text-title-md text-on-surface-card">Your privacy</h2>
              <p className="font-body text-body-md text-muted">
                Your voice notes are never shared as raw audio. Only a short, calm summary is sent to your family.
              </p>
            </Card>
          </>
        ) : null}
      </main>

      <nav
        aria-label="Parent dashboard sections"
        className="fixed inset-x-0 bottom-0 z-30 mx-auto grid max-w-md grid-cols-3 border-t border-outline bg-surface-card px-sm py-xs"
        style={{ paddingBottom: "max(4px, env(safe-area-inset-bottom))" }}
      >
        {PARENT_TABS.map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                setTab(item.id);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              className={`flex min-h-[48px] flex-col items-center justify-center gap-0.5 font-label text-label-sm transition-colors ${
                active ? "text-primary" : "text-muted hover:text-on-surface"
              }`}
            >
              <Icon className="h-[22px] w-[22px]" aria-hidden="true" />
              {item.label}
            </button>
          );
        })}
      </nav>

      <Modal open={contactOpen} title="Add family member" onClose={() => setContactOpen(false)}>
        <div className="flex flex-col gap-md">
          <Field label="Name">
            <input
              className={inputClass}
              value={contactForm.name}
              onChange={(event) => setContactForm((form) => ({ ...form, name: event.target.value }))}
              placeholder="e.g., Rohan"
            />
          </Field>
          <Field label="Relation">
            <input
              className={inputClass}
              value={contactForm.relation}
              onChange={(event) => setContactForm((form) => ({ ...form, relation: event.target.value }))}
              placeholder="Son, daughter, neighbour..."
            />
          </Field>
          <Field label="Phone or Telegram ID">
            <input
              className={inputClass}
              value={contactForm.contact}
              onChange={(event) => setContactForm((form) => ({ ...form, contact: event.target.value }))}
              placeholder="+91 98... or @username"
            />
          </Field>
          <button type="button" onClick={saveContact} className={`${primaryButtonClass} w-full`}>
            Add member
          </button>
        </div>
      </Modal>
    </div>
  );
}
