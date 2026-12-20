export const STORE_KEY = "sth.family.v2";
export const TOKEN_KEY = "sth.dashtoken.v1";

export const THEMES = [
  { id: "teal", label: "Calm Teal", swatch: "#1D6A63" },
  { id: "ocean", label: "Ocean Blue", swatch: "#1E56A0" },
  { id: "sage", label: "Soft Sage", swatch: "#2F6B48" },
  { id: "plum", label: "Warm Plum", swatch: "#6D3B6E" },
];

export const DAY_OPTIONS = ["Every day", "Mon – Sat", "Weekdays only", "Custom days"];

export const DEFAULT_CONTACTS = [
  { id: "child_1", name: "Divyanshi", relation: "Daughter", contact: "Telegram connected", notify: "Red + Amber" },
  { id: "neighbour_1", name: "Mrs. Kulkarni", relation: "Neighbour", contact: "+91 98230 55443", notify: "Red only" },
];

export const DEFAULT_NOTES = [
  "Prefers Hindi voice notes after morning tea.",
  "Remind me about evening knee exercises.",
];

export function makeId(prefix = "id") {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return `${prefix}_${crypto.randomUUID().slice(0, 8)}`;
  }
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
}

export function newReminder(overrides = {}) {
  return {
    id: makeId("rem"),
    label: "",
    time: "07:30",
    days: "Every day",
    ...overrides,
  };
}

/** Return a member's reminders, migrating old single `time`/`days` members. */
export function normalizeReminders(input) {
  const source = Array.isArray(input)
    ? input
    : Array.isArray(input?.reminders) && input.reminders.length > 0
      ? input.reminders
      : null;

  if (source) {
    return source.map((reminder, index) => ({
      id: reminder.id || `rem_${index + 1}`,
      label: reminder.label || "",
      time: reminder.time || "07:30",
      days: reminder.days || "Every day",
    }));
  }

  return [
    {
      id: "rem_primary",
      label: "",
      time: input?.time || "07:30",
      days: input?.days || "Every day",
    },
  ];
}

/** Keep the legacy `time`/`days` fields aligned with the first reminder. */
export function normalizeMember(member) {
  if (!member || typeof member !== "object") return member;
  const reminders = normalizeReminders(member);
  return {
    ...member,
    reminders,
    time: reminders[0]?.time || "07:30",
    days: reminders[0]?.days || "Every day",
  };
}

export function formatClock(time) {
  const [hour, minute] = String(time || "07:30").split(":");
  const date = new Date();
  date.setHours(Number(hour) || 0, Number(minute) || 0, 0, 0);
  return date
    .toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" })
    .replace(/\b(am|pm)\b/i, (value) => value.toUpperCase());
}

export function reminderSummary(member) {
  const reminders = normalizeReminders(member);
  if (reminders.length === 1) {
    return `${formatClock(reminders[0].time)} · ${reminders[0].days}`;
  }
  return `${formatClock(reminders[0].time)} +${reminders.length - 1} more`;
}

export function settingsFromApi(raw) {
  if (!raw) return null;
  return {
    theme: raw.theme ?? "teal",
    childLanguage: raw.child_language ?? raw.childLanguage ?? "English",
    parentLanguage: raw.parent_language ?? raw.parentLanguage ?? "Hindi",
    paused: Boolean(raw.paused),
    checkinTime: raw.checkin_time ?? raw.checkinTime ?? "07:30",
    scheduleDays: raw.schedule_days ?? raw.scheduleDays ?? "Every day",
  };
}

export function settingsToApi(patch) {
  const out = {};
  if ("theme" in patch) out.theme = patch.theme;
  if ("childLanguage" in patch) out.child_language = patch.childLanguage;
  if ("parentLanguage" in patch) out.parent_language = patch.parentLanguage;
  if ("paused" in patch) out.paused = Boolean(patch.paused);
  if ("checkinTime" in patch) out.checkin_time = patch.checkinTime;
  if ("scheduleDays" in patch) out.schedule_days = patch.scheduleDays;
  return out;
}

export function contactsFromApi(contacts = []) {
  return (Array.isArray(contacts) ? contacts : []).map((contact, index) => {
    const role = contact.role || "family";
    const fallbackRelation = role === "child" ? "Child" : role === "neighbour" ? "Neighbour" : "Family";
    const tg = contact.tg || contact.username || "";
    const tgChatId = contact.tg_chat_id ?? contact.tgChatId;
    const fallbackContact = tg || (tgChatId ? `Telegram ID ${tgChatId}` : contact.email || "");
    const notifyLevels = Array.isArray(contact.notify_levels) ? contact.notify_levels : [];
    return {
      ...contact,
      id: contact.id || contact.contact_id || `contact_${index + 1}`,
      role,
      name: contact.name || "Family member",
      relation: contact.relation || fallbackRelation,
      contact: contact.contact || fallbackContact,
      notify:
        contact.notify ||
        (notifyLevels.length ? notifyLevels.join(" + ") : "Red only"),
      tg_chat_id: tgChatId,
    };
  });
}

export function memberFromApi(member, index = 0, parent = {}) {
  if (!member || typeof member !== "object") return null;
  const id = member.id || member.parent_id || (index === 0 ? "primary" : `member_${index + 1}`);
  const reminders = normalizeReminders({
    reminders: member.reminders,
    time: member.time || "07:30",
    days: member.days || "Every day",
  });
  return normalizeMember({
    ...member,
    id,
    name: member.name || member.call || "Parent",
    call: member.call || member.name || "Parent",
    phone: member.phone || "",
    tg: member.tg || "",
    tgChatId: member.tg_chat_id ?? member.tgChatId ?? null,
    reminders,
    time: member.time || reminders[0]?.time || "07:30",
    days: member.days || reminders[0]?.days || "Every day",
    desc: member.desc || "",
    parentAddon: member.parentAddon || "",
    childAddon: member.childAddon || "",
    role: member.role || "parent",
    primary: Boolean(member.primary) || index === 0,
    city: member.city || parent.city || "",
    lat: member.lat ?? null,
    lon: member.lon ?? null,
    language: member.language || "",
    paused: Boolean(member.paused),
  });
}

export function defaultFamilyStore() {
  return {
    onboarded: false,
    started: false,
    familyId: "",
    dashToken: "",
    welcomeName: "Divyanshi",
    familyName: "The Singh Family",
    childNote: "Remember to drink warm water before your morning walk.",
    members: [],
    membersSeeded: false,
    settings: {
      theme: "teal",
      childLanguage: "English",
      parentLanguage: "Hindi",
      paused: false,
      checkinTime: "07:30",
      scheduleDays: "Every day",
    },
    notes: DEFAULT_NOTES,
    contacts: DEFAULT_CONTACTS,
    alertsAck: {},
    questions: {},
    parentReply: null,
    medTaken: false,
    reminderDone: {},
  };
}

export function loadFamilyStore() {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    const dashToken = (() => {
      try {
        return sessionStorage.getItem(TOKEN_KEY) || "";
      } catch {
        return "";
      }
    })();
    if (!raw) {
      const fresh = defaultFamilyStore();
      fresh.dashToken = dashToken;
      return fresh;
    }
    const parsed = JSON.parse(raw);
    const base = defaultFamilyStore();
    return {
      ...base,
      ...parsed,
      dashToken,
      settings: { ...base.settings, ...(parsed.settings || {}) },
      members: Array.isArray(parsed.members) ? parsed.members.map(normalizeMember) : base.members,
      contacts: Array.isArray(parsed.contacts) ? parsed.contacts : base.contacts,
      notes: Array.isArray(parsed.notes) ? parsed.notes : base.notes,
      alertsAck: parsed.alertsAck && typeof parsed.alertsAck === "object" ? parsed.alertsAck : {},
      questions: parsed.questions && typeof parsed.questions === "object" ? parsed.questions : {},
    };
  } catch {
    return defaultFamilyStore();
  }
}

export function saveFamilyStore(value) {
  const { dashToken, ...persisted } = value;
  try {
    localStorage.setItem(STORE_KEY, JSON.stringify(persisted));
  } catch {
    // The dashboard still works in memory when storage is unavailable.
  }
  try {
    if (dashToken) sessionStorage.setItem(TOKEN_KEY, dashToken);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    // The dashboard still works in memory when session storage is unavailable.
  }
}

export function applyTheme(theme) {
  const root = document.documentElement;
  if (!theme || theme === "teal") root.removeAttribute("data-theme");
  else root.setAttribute("data-theme", theme);
}

export function storedTheme() {
  try {
    return loadFamilyStore().settings.theme || "teal";
  } catch {
    return "teal";
  }
}

export function buildMembersFromDashboard(data, source) {
  const parent = data?.parent || {};
  if (Array.isArray(data?.members) && data.members.length > 0) {
    return data.members.map((member, index) => memberFromApi(member, index, parent));
  }

  const call = parent.name || "Papa";
  const primary = normalizeMember({
    id: "primary",
    name: parent.name || call,
    call,
    phone: "",
    tg: "",
    reminders: [newReminder({ label: "Morning check-in", time: "07:30", days: "Every day" })],
    time: "07:30",
    days: "Every day",
    desc: "",
    parentAddon: "",
    childAddon: "",
    role: "parent",
    primary: true,
    city: parent.city || "",
  });

  if (source !== "mock") return [primary];

  return [
    primary,
    normalizeMember({
      id: "mummy",
      name: "Sunita Singh",
      call: "Mummy",
      phone: "+91 98230 67890",
      tg: "@mummy_Singh",
      reminders: [newReminder({ label: "Morning check-in", time: "08:15", days: "Mon – Sat" })],
      time: "08:15",
      days: "Mon – Sat",
      desc: "Evening joint aches when cold; likes a short voice chat after breakfast.",
      parentAddon: "Likes short Hinglish prompts",
      childAddon: "Check if she went for her terrace walk",
      role: "parent",
      primary: false,
      city: parent.city || "",
    }),
  ];
}

export function formatDate(dateString, options = {}) {
  if (!dateString) return "";
  const date = new Date(`${String(dateString).slice(0, 10)}T12:00:00`);
  if (Number.isNaN(date.getTime())) return dateString;
  return date.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    ...options,
  });
}

export function weekdayShort(dateString) {
  if (!dateString) return "—";
  const date = new Date(`${String(dateString).slice(0, 10)}T12:00:00`);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-IN", { weekday: "short" }).slice(0, 2);
}

export function timeLabel(iso) {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
}

export function levelLabel(level) {
  if (level === "red") return "Needs attention";
  if (level === "amber") return "Something changed";
  return "All okay";
}

export function levelShort(level) {
  if (level === "red") return "Red";
  if (level === "amber") return "Amber";
  return "Green";
}

export function statusTone(level) {
  if (level === "red") {
    return {
      badge: "bg-red-container text-on-red-container",
      iconBox: "bg-red-container text-on-red-container",
      button: "bg-red text-on-red",
    };
  }
  if (level === "amber") {
    return {
      badge: "bg-amber-container text-on-amber-container",
      iconBox: "bg-amber-container text-on-amber-container",
      button: "bg-amber text-white",
    };
  }
  return {
    badge: "bg-primary-container text-on-primary-container",
    iconBox: "bg-primary-container text-on-primary-container",
    button: "bg-primary text-on-primary",
  };
}

export function moodLabel(mood) {
  const labels = {
    good: "Good",
    neutral: "Okay",
    low: "Low",
    anxious: "Anxious",
    irritable: "Irritable",
    not_clear: "Not clear",
  };
  return labels[mood] || "Not clear";
}

export function moodIcon(mood) {
  if (mood === "good") return "smile";
  if (mood === "low" || mood === "anxious" || mood === "irritable") return "frown";
  return "meh";
}

export function medsLabel(meds) {
  const labels = {
    yes: "Taken",
    no: "Not taken",
    partial: "Partly taken",
    not_mentioned: "Not mentioned",
  };
  return labels[meds] || "Not mentioned";
}

export function symptomLabel(kind) {
  const labels = {
    dizziness: "Dizziness",
    chest_pain: "Chest pain",
    breathless: "Breathlessness",
    fall: "Fall",
    slip: "Slip",
    headache: "Headache",
    joint_pain: "Joint pain",
    weakness: "Weakness",
    cough_cold: "Cough / cold",
    poor_sleep: "Poor sleep",
    poor_appetite: "Poor appetite",
    confusion: "Confusion",
    speech_or_face: "Speech / face change",
    other: "Other",
  };
  return labels[kind] || "Symptom";
}

export function todayFromData(data) {
  const days = data?.days || [];
  const today = data?.today || {};
  if (today.date) {
    const day = days.find((item) => item.date === today.date) || days[0] || {};
    return {
      ...day,
      ...today,
      level: today.level || day.level || "green",
      summary: today.summary || day.summary || "",
      weather: today.weather || day.weather || {},
    };
  }
  return { level: "green", summary: "", date: "", weather: {} };
}

export function weatherFromDay(day) {
  const weather = day?.weather || {};
  return {
    temp: Number.isFinite(Number(weather.temp_c)) ? Math.round(Number(weather.temp_c)) : 11,
    min: Number.isFinite(Number(weather.temp_min_c)) ? Math.round(Number(weather.temp_min_c)) : 8,
    summary: weather.summary || "cold morning",
    fog: Boolean(weather.fog),
    rain: Boolean(weather.rain),
    feels: Number.isFinite(Number(weather.temp_c)) ? Math.round(Number(weather.temp_c) - 2) : 9,
    wind: 12,
    safe: Number.isFinite(Number(weather.temp_c)) ? Number(weather.temp_c) >= 15 : false,
  };
}

export function dayLevel(day) {
  return day?.level || "green";
}

export function countBySymptom(days) {
  const counts = new Map();
  for (const day of days) {
    for (const symptom of day.symptoms || []) {
      const kind = symptom.kind || "other";
      counts.set(kind, (counts.get(kind) || 0) + 1);
    }
  }
  return counts;
}

export function reportForDays(days, member) {
  const recent = (days || []).slice(0, 7);
  const total = recent.length;
  const replied = recent.filter((day) => ["replied", "replied_unclear"].includes(day.status)).length;
  const medsYes = recent.filter((day) => day.meds_taken === "yes").length;
  const medsMissed = recent.filter((day) => day.meds_taken === "no" || day.meds_taken === "partial").length;
  const moodGood = recent.filter((day) => day.mood === "good").length;
  const symptomCounts = countBySymptom(recent);
  const dizzyDays = symptomCounts.get("dizziness") || 0;
  const lowMoodDays = recent.filter((day) => ["low", "anxious", "irritable"].includes(day.mood)).length;
  const coldDays = recent.filter((day) => day.weather?.fog || Number(day.weather?.temp_c) < 12).length;
  const highest = recent.reduce(
    (level, day) => (["green", "amber", "red"].indexOf(day.level) > ["green", "amber", "red"].indexOf(level) ? day.level : level),
    "green"
  );

  const patterns = [];
  if (dizzyDays >= 2) {
    patterns.push(`Dizziness on ${dizzyDays} of the last ${total} days.`);
  }
  if (medsMissed >= 2) {
    patterns.push(`Medicine skipped or partly taken on ${medsMissed} of the last ${total} days.`);
  }
  const lastThree = recent.slice(0, 3);
  const recentDizzy = lastThree.some((day) => (day.symptoms || []).some((item) => item.kind === "dizziness"));
  const recentMissed = lastThree.some((day) => day.meds_taken === "no" || day.meds_taken === "partial");
  if (recentDizzy && recentMissed) {
    patterns.push("Dizziness and a missed medicine in the last 3 days — worth a call.");
  }
  if (lowMoodDays >= 3) {
    patterns.push("Low mood on 3 or more days this week.");
  }
  if (recent.some((day) => (day.flags || []).some((flag) => flag.includes("activity")))) {
    patterns.push("A regular walk or activity was paused after a slip or bad weather.");
  }
  if (patterns.length === 0) {
    patterns.push("No recurring pattern stood out this week.");
  }

  let action = "A gentle follow-up: ask how they are feeling this evening.";
  if (highest === "red") {
    action = "Call the family doctor or emergency contact now to review the red-flag symptoms.";
  } else if (recentDizzy && recentMissed) {
    action = "Call the family doctor to review dizziness and medicine adherence.";
  } else if (dizzyDays >= 2) {
    action = "Schedule a doctor visit to evaluate recurring dizziness.";
  } else if (lowMoodDays >= 3) {
    action = "Have a calm conversation about mood and how things have been.";
  }

  const summary = [];
  if (total === 0) {
    summary.push("No check-ins have arrived in this window yet.");
  } else {
    summary.push(`${replied} of ${total} days had a family check-in reply.`);
    summary.push(
      medsMissed > 0
        ? `Medicine was fully taken on ${medsYes} of ${total} days; missed or partial on ${medsMissed}.`
        : `Medicine was reported taken on ${medsYes} of ${total} days.`
    );
    if (dizzyDays > 0) summary.push(`Dizziness was mentioned on ${dizzyDays} day${dizzyDays === 1 ? "" : "s"}.`);
    if (lowMoodDays > 0) summary.push(`Mood was low or anxious on ${lowMoodDays} day${lowMoodDays === 1 ? "" : "s"}.`);
    if (coldDays > 0) summary.push(`${coldDays} morning${coldDays === 1 ? " was" : "s were"} cold or foggy, so outdoor plans may have changed.`);
  }

  const defaultQuestions = [
    "Should the morning walk move later during cold or foggy weather?",
    "Is there anything to review about the medicines being taken regularly?",
  ];

  return {
    member,
    total,
    replied,
    medsYes,
    medsMissed,
    moodGood,
    dizzyDays,
    lowMoodDays,
    coldDays,
    highest,
    patterns,
    action,
    summary,
    defaultQuestions,
    dateStart: recent.length ? recent[recent.length - 1].date : "",
    dateEnd: recent.length ? recent[0].date : "",
    days: recent,
  };
}

export function weekRangeLabel(report) {
  if (!report.dateStart || !report.dateEnd) return "No week selected";
  return `${formatDate(report.dateStart)} – ${formatDate(report.dateEnd)}`;
}

export function memberLabel(member) {
  if (!member) return "Family member";
  return `${member.call || member.name || "Member"}${member.name && member.name !== member.call ? ` (${member.name})` : ""}`;
}

export function slugify(value) {
  return String(value || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "") || "family";
}
