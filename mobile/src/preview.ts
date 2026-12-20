type Day = {
  date: string;
  status: string;
  level: string;
  flags: string[];
  mood: string;
  symptoms: { kind: string; label: string }[];
  meds_taken: string;
  summary: string;
  weather: Record<string, unknown>;
};

type Reminder = {
  id: string;
  label: string;
  time: string;
  days: string;
};

type MockParent = {
  parent_id: string;
  family_id: string;
  name: string;
  call: string;
  phone: string;
  city: string;
  language: string;
  conditions: string[];
  reminders: Reminder[];
  invite_code: string;
  invite_link: string;
  primary: boolean;
  paused: boolean;
  joined: boolean;
  days: Day[];
  done: string[];
};

type ChatMessage = {
  id: string;
  role: string;
  text: string;
  kind: string;
  level: string;
  created_at: string;
};

type Alert = {
  alert_id: string;
  parent_id: string;
  level: string;
  type: string;
  text: string;
  ts: string;
  acked_at: string | null;
};

type PreviewState = {
  familyId: string;
  childName: string;
  childPhone: string;
  childEmail: string;
  googleSignedIn: boolean;
  parents: MockParent[];
  alerts: Alert[];
  chats: Record<string, ChatMessage[]>;
  counter: number;
};

const state: PreviewState = {
  familyId: 'fam_preview',
  childName: 'Priya',
  childPhone: '9876543210',
  childEmail: 'priya@example.com',
  googleSignedIn: false,
  parents: [],
  alerts: [],
  chats: {},
  counter: 1,
};

function now() {
  return new Date().toISOString();
}

function dateOffset(daysAgo: number) {
  const date = new Date();
  date.setDate(date.getDate() - daysAgo);
  return date.toISOString().slice(0, 10);
}

function weather() {
  return { temp_c: 14, temp_min_c: 11, summary: 'cold', fog: false, rain: false };
}

function sampleDays(call: string): Day[] {
  return [
    {
      date: dateOffset(0),
      status: 'replied',
      level: 'green',
      flags: [],
      mood: 'good',
      symptoms: [],
      meds_taken: 'yes',
      summary: `${call} took BP medicine on time. Mood was good.`,
      weather: weather(),
    },
    {
      date: dateOffset(1),
      status: 'replied',
      level: 'green',
      flags: [],
      mood: 'good',
      symptoms: [],
      meds_taken: 'yes',
      summary: `${call} slept well and went for a short walk.`,
      weather: weather(),
    },
    {
      date: dateOffset(2),
      status: 'replied',
      level: 'amber',
      flags: ['amber_joint_pain'],
      mood: 'neutral',
      symptoms: [{ kind: 'joint_pain', label: 'joint pain' }],
      meds_taken: 'yes',
      summary: `${call} mentioned mild knee pain. Medicine was taken.`,
      weather: weather(),
    },
  ];
}

function languageName(language: string) {
  if (language === 'en-IN') return 'English';
  if (language === 'kn-IN') return 'Kannada';
  return 'Hindi';
}

function inviteCode() {
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let code = '';
  for (let index = 0; index < 6; index += 1) {
    code += alphabet[Math.floor(Math.random() * alphabet.length)];
  }
  return code;
}

function conditionsFrom(input: any) {
  if (Array.isArray(input)) return input.map((item) => String(item || '').trim()).filter(Boolean);
  return String(input || '')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
}

function remindersFrom(input: any, call: string): Reminder[] {
  const label = String(input?.reminder_label || '').trim() || `${call} BP tablet`;
  const time = String(input?.reminder_time || '').trim() || '07:30';
  return [{ id: `rem_${Date.now()}`, label, time, days: 'Every day' }];
}

function parentView(parent: MockParent) {
  const today = parent.days.find((day) => day.date === dateOffset(0)) || null;
  return {
    parent_id: parent.parent_id,
    name: parent.name,
    call: parent.call,
    phone: parent.phone,
    city: parent.city,
    language: parent.language,
    language_name: languageName(parent.language),
    conditions: parent.conditions,
    reminders: parent.reminders,
    invite_code: parent.invite_code,
    invite_link: parent.invite_link,
    primary: parent.primary,
    paused: parent.paused,
    joined: parent.joined,
    today,
    days: parent.days,
  };
}

function newParent(familyId: string, input: any, primary: boolean, joined = false): MockParent {
  const name = String(input.name || input.call || 'Parent').trim();
  const call = String(input.call || input.name || 'Parent').trim();
  const city = String(input.city || 'Belagavi').trim();
  const code = String(input.invite_code || inviteCode()).toUpperCase();
  const parent: MockParent = {
    parent_id: `p_${Date.now()}_${state.counter++}`,
    family_id: familyId,
    name,
    call,
    phone: String(input.phone || ''),
    city,
    language: String(input.language || 'hi-IN'),
    conditions: conditionsFrom(input.conditions),
    reminders: input.reminders || remindersFrom(input, call),
    invite_code: code,
    invite_link: `stheekhai://join?code=${code}`,
    primary,
    paused: false,
    joined,
    days: sampleDays(call),
    done: [],
  };
  state.parents.push(parent);
  return parent;
}

function findParent(parentId: string) {
  const parent = state.parents.find((item) => item.parent_id === parentId);
  if (!parent) throw new Error('Parent not found in preview.');
  return parent;
}

function todayFor(parent: MockParent): Day {
  let today = parent.days.find((day) => day.date === dateOffset(0));
  if (!today) {
    today = {
      date: dateOffset(0),
      status: 'sent',
      level: 'green',
      flags: [],
      mood: 'not_clear',
      symptoms: [],
      meds_taken: 'not_mentioned',
      summary: '',
      weather: weather(),
    };
    parent.days.unshift(today);
  }
  return today;
}

function chatFor(parentId: string, audience: string) {
  const key = `${parentId}:${audience}`;
  if (!state.chats[key]) state.chats[key] = [];
  return state.chats[key];
}

function addMessage(parentId: string, audience: string, role: string, text: string, kind = 'chat', level = 'green') {
  const message: ChatMessage = {
    id: `msg_${Date.now()}_${Math.random().toString(16).slice(2, 8)}`,
    role,
    text,
    kind,
    level,
    created_at: now(),
  };
  chatFor(parentId, audience).push(message);
  return message;
}

function morningText(parent: MockParent) {
  if (parent.language === 'en-IN') {
    return `Namaste ${parent.call}. It is 14 degrees in ${parent.city} today. Wear warm clothes. Have you taken your morning medicine?`;
  }
  if (parent.language === 'kn-IN') {
    return `ನಮಸ್ಕಾರ ${parent.call}. ಇವತ್ತು ${parent.city} ನಲ್ಲಿ 14 ಡಿಗ್ರಿ ಇದೆ. ಬೆಚ್ಚಗಿನ ಬಟ್ಟೆ ಹಾಕಿಕೊಳ್ಳಿ. ಬೆಳಗಿನ ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿರಾ?`;
  }
  return `Namaste ${parent.call}. Aaj ${parent.city} mein 14 degree hai. Garam kapde pehen lena. Subah ki dawai li?`;
}

function ackText(language: string) {
  if (language === 'en-IN') return 'Got it, thank you.';
  if (language === 'kn-IN') return 'ಕೇಳಿಸಿಕೊಂಡೆ, ಧನ್ಯವಾದಗಳು.';
  return 'Sun liya, dhanyavaad.';
}

function redText(parent: MockParent) {
  if (parent.language === 'en-IN') {
    return `${parent.call}, I have informed your family. If you are very unwell, please call 112 or 108 right now.`;
  }
  if (parent.language === 'kn-IN') {
    return `${parent.call}, ನಿಮ್ಮ ಮನೆಯವರಿಗೆ ತಿಳಿಸಿದ್ದೇನೆ. ತುಂಬಾ ಆರೋಗ್ಯ ಸರಿ ಇಲ್ಲದಿದ್ದರೆ ಈಗಲೇ 112 ಅಥವಾ 108 ಗೆ ಕರೆ ಮಾಡಿ.`;
  }
  return `${parent.call}, maine aapke bete ko khabar kar di hai. Agar takleef zyada ho toh abhi 112 ya 108 par phone kijiye.`;
}

function ensureMorning(parent: MockParent) {
  const messages = chatFor(parent.parent_id, 'parent');
  const morning = messages.find((message) => message.kind === 'morning');
  const fresh = morningText(parent);
  if (morning) {
    if (morning.text !== fresh) {
      morning.text = fresh;
      morning.created_at = now();
    }
    return;
  }
  addMessage(parent.parent_id, 'parent', 'agent', fresh, 'morning');
}

function remindersWithStatus(parent: MockParent) {
  return parent.reminders.map((item) => ({
    ...item,
    done: parent.done.includes(item.id),
  }));
}

export const previewMode = true;

function childPayload() {
  return {
    family_id: state.familyId,
    child_token: 'preview-child-token',
    child: {
      name: state.childName,
      phone: state.childPhone,
      email: state.childEmail,
    },
  };
}

export async function signInChild(_idToken: string) {
  if (state.googleSignedIn) {
    return {
      ...childPayload(),
      created: false,
      needs_profile: !state.childPhone,
    };
  }
  state.familyId = `fam_preview_${Date.now().toString(36)}`;
  state.childName = 'Priya Sharma';
  state.childEmail = 'priya@example.com';
  state.childPhone = '';
  state.parents = [];
  state.alerts = [];
  state.chats = {};
  state.counter = 1;
  state.googleSignedIn = true;
  return {
    ...childPayload(),
    created: true,
    needs_profile: true,
  };
}

export async function updateChildProfile(session: any, input: any) {
  if ('name' in input) {
    state.childName = String(input.name || '').trim() || state.childName;
  }
  if ('phone' in input) {
    state.childPhone = String(input.phone || '').trim();
  }
  return {
    ...childPayload(),
    family_id: session.familyId || state.familyId,
    child_token: session.token || 'preview-child-token',
    created: false,
    needs_profile: !state.childPhone,
  };
}

export async function createChild(name: string, phone: string) {
  state.familyId = `fam_preview_${Date.now().toString(36)}`;
  state.childName = name;
  state.childPhone = phone;
  state.childEmail = 'priya@example.com';
  state.googleSignedIn = true;
  state.parents = [];
  state.alerts = [];
  state.chats = {};
  state.counter = 1;
  return childPayload();
}

export async function addParent(session: any, input: any) {
  const parent = newParent(session.familyId, input, state.parents.length === 0);
  return { parent: parentView(parent) };
}

export async function updateParent(session: any, parentId: string, patch: any) {
  const parent = findParent(parentId);
  if ('name' in patch) parent.name = String(patch.name || '');
  if ('call' in patch) parent.call = String(patch.call || '');
  if ('phone' in patch) parent.phone = String(patch.phone || '');
  if ('city' in patch) parent.city = String(patch.city || '');
  if ('language' in patch) parent.language = String(patch.language || 'hi-IN');
  if ('conditions' in patch) parent.conditions = conditionsFrom(patch.conditions);
  return { parent: parentView(parent) };
}

export async function childDashboard(session: any) {
  const parents = state.parents.filter((item) => item.family_id === session.familyId);
  return {
    family_id: session.familyId,
    child: {
      name: state.childName || session.name,
      phone: state.childPhone || session.phone,
      email: state.childEmail || session.email || '',
    },
    parents: parents.map(parentView),
    contacts: [
      {
        id: 'child_1',
        role: 'child',
        name: state.childName || session.name,
        phone: state.childPhone || session.phone,
        relation: 'Child',
      },
    ],
    alerts: state.alerts,
  };
}

export async function getChildChat(session: any, parentId: string) {
  const parent = findParent(parentId);
  const messages = chatFor(parentId, 'child');
  if (messages.length === 0) {
    addMessage(
      parentId,
      'child',
      'agent',
      `Ask me to add a reminder for ${parent.call}, or ask how ${parent.call} is doing.`,
    );
  }
  return { parent: parentView(parent), messages: chatFor(parentId, 'child') };
}

function timeFrom(text: string) {
  const match = text.match(/(\d{1,2})(?::(\d{2}))?\s*(am|pm|baje)/i) || text.match(/(?:at|@)\s*(\d{1,2})(?::(\d{2}))?/i);
  if (!match) return '';
  let hour = Number(match[1]);
  const minute = Number(match[2] || 0);
  const suffix = String(match[3] || '').toLowerCase();
  if (suffix === 'pm' && hour < 12) hour += 12;
  if (suffix === 'am' && hour === 12) hour = 0;
  if (hour > 23 || minute > 59) return '';
  return `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`;
}

export async function postChildChat(session: any, parentId: string, payload: any) {
  const parent = findParent(parentId);
  const text = String(payload.text || (payload.audio_base64 ? `remind ${parent.call} to take medicine at 8:00 am` : '')).trim();
  if (!text) throw new Error('text or audio is required');
  addMessage(parentId, 'child', 'child', payload.audio_base64 ? '(voice note)' : text);
  const lower = text.toLowerCase();
  const wantsReminder = /remind|reminder|yaad/.test(lower);
  const time = timeFrom(text);
  if (wantsReminder && time) {
    const before = text.replace(/(?:please\s+)?remind\s+(?:me\s+)?(?:to\s+)?/i, '');
    const label = before
      .replace(new RegExp(`^(?:${parent.call}\\s+)?(?:ko\\s+|se\\s+|to\\s+)?`, 'i'), '')
      .replace(/\b(?:at|@|se|baje)\b.*$/i, '')
      .trim() || 'Medicine';
    const reminder: Reminder = { id: `rem_${Date.now()}`, label, time, days: 'Every day' };
    parent.reminders.push(reminder);
    const reply = `Done. I added a reminder for ${parent.call} at ${time}: ${label}.`;
    addMessage(parentId, 'child', 'agent', reply, 'reminder');
    return {
      reply,
      intent: 'add_reminder',
      reminder_added: true,
      reminder,
      reminders: parent.reminders,
    };
  }
  const asksStatus = /how|kaisa|kaisi|haal|status|doing|theek/.test(lower);
  if (asksStatus) {
    const day = todayFor(parent);
    const reply = `${parent.call}: ${day.summary || 'No health issues mentioned today.'}`;
    addMessage(parentId, 'child', 'agent', reply);
    return { reply, intent: 'status', reminder_added: false, reminder: null, reminders: parent.reminders };
  }
  const reply = `I can add a reminder for ${parent.call} or tell you how ${parent.call} is doing. Try "remind ${parent.call} to take BP medicine at 8:00 am".`;
  addMessage(parentId, 'child', 'agent', reply);
  return { reply, intent: 'other', reminder_added: false, reminder: null, reminders: parent.reminders };
}

export async function joinParent(inviteCodeInput: string) {
  const code = String(inviteCodeInput || '').trim().toUpperCase();
  if (!code) throw new Error('Invite code is required.');
  let parent = state.parents.find((item) => item.invite_code === code);
  if (!parent) {
    parent = newParent(
      state.familyId,
      {
        name: 'Ramesh',
        call: 'Papa',
        city: 'Belagavi',
        language: 'hi-IN',
        conditions: ['BP'],
        phone: '9876543210',
        invite_code: code,
      },
      state.parents.length === 0,
      true,
    );
  }
  parent.joined = true;
  return {
    parent_id: parent.parent_id,
    parent_token: `preview-parent-token-${parent.parent_id}`,
    family_id: parent.family_id,
    parent: parentView(parent),
  };
}

export async function parentDashboard(session: any) {
  let parent = state.parents.find((item) => item.parent_id === session.parentId);
  if (!parent) {
    parent = newParent(
      session.familyId,
      { name: 'Ramesh', call: session.call || 'Papa', city: 'Belagavi', language: 'hi-IN', conditions: ['BP'] },
      true,
      true,
    );
    parent.parent_id = session.parentId;
  }
  ensureMorning(parent);
  const today = todayFor(parent);
  return {
    parent: parentView(parent),
    today: {
      ...today,
      morning_message: morningText(parent),
      highlight: today.level === 'red',
    },
    reminders: remindersWithStatus(parent),
    messages: chatFor(parent.parent_id, 'parent'),
    emergency_contacts: [
      {
        id: 'child_1',
        name: state.childName,
        relation: 'Child',
        phone: state.childPhone,
      },
    ],
  };
}

function looksRed(text: string) {
  return /chest pain|seene mein dard|chhati mein dard|saans|breathless|shortness of breath|gir gaya|gir gayi|fell|behosh|unconscious|speech|face change|stroke/i.test(text);
}

function looksLikeMedsTaken(text: string) {
  return /medicine|dawai|tablet|goli|le li|liya|took|taken/i.test(text);
}

export async function postParentChat(session: any, payload: any) {
  const parent = findParent(session.parentId);
  const text = String(
    payload.text || (payload.audio_base64 ? 'Aaj main theek hoon, dawai le li.' : ''),
  ).trim();
  if (!text) throw new Error('text or audio is required');
  addMessage(parent.parent_id, 'parent', 'parent', payload.audio_base64 ? '(voice note)' : text);
  const today = todayFor(parent);
  const red = looksRed(text);
  const medsTaken = looksLikeMedsTaken(text);
  if (medsTaken) {
    today.meds_taken = 'yes';
    for (const reminder of parent.reminders) {
      if (!parent.done.includes(reminder.id) && /med|dawai|tablet|goli|bp|sugar/i.test(reminder.label)) {
        parent.done.push(reminder.id);
      }
    }
  }
  today.status = 'replied';
  today.level = red ? 'red' : 'green';
  today.flags = red ? ['backstop_red_words'] : [];
  today.mood = red ? 'anxious' : 'good';
  today.symptoms = red ? [{ kind: 'chest_pain', label: 'chest pain' }] : [];
  today.summary = red
    ? `${parent.call} mentioned chest pain or breathlessness.`
    : `${parent.call} said he is feeling well today${medsTaken ? ' and took medicine' : ''}.`;
  let reply = ackText(parent.language);
  if (red) {
    const alert: Alert = {
      alert_id: `alert_${Date.now()}`,
      parent_id: parent.parent_id,
      level: 'red',
      type: 'checkin',
      text: `${parent.call} mentioned chest pain or breathlessness today. Please call now.`,
      ts: now(),
      acked_at: null,
    };
    state.alerts.unshift(alert);
    reply = redText(parent);
  }
  addMessage(parent.parent_id, 'parent', 'agent', reply, 'chat', today.level);
  return {
    reply,
    status: 'replied',
    level: today.level,
    flags: today.flags,
    today,
    reminders: remindersWithStatus(parent),
    reply_message: reply,
  };
}

export async function setReminderDone(session: any, reminderId: string, done: boolean) {
  const parent = findParent(session.parentId);
  if (done && !parent.done.includes(reminderId)) parent.done.push(reminderId);
  if (!done) parent.done = parent.done.filter((item) => item !== reminderId);
  return { reminders: remindersWithStatus(parent) };
}

export async function updateParentProfile(session: any, patch: any) {
  const parent = findParent(session.parentId);
  if ('language' in patch) parent.language = String(patch.language || 'hi-IN');
  return { parent: parentView(parent) };
}

export async function parentEmergency(session: any) {
  const parent = findParent(session.parentId);
  const alert: Alert = {
    alert_id: `alert_${Date.now()}`,
    parent_id: parent.parent_id,
    level: 'red',
    type: 'emergency',
    text: `Emergency: ${parent.call} pressed the emergency button. Please call now.`,
    ts: now(),
    acked_at: null,
  };
  state.alerts.unshift(alert);
  addMessage(parent.parent_id, 'parent', 'agent', 'Emergency alert sent to your family. Calling your family now.', 'emergency', 'red');
  return {
    alert,
    contacts: [{ id: 'child_1', name: state.childName, relation: 'Child', phone: state.childPhone }],
    call_number: state.childPhone,
  };
}
