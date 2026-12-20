import type { ChildSession, ParentSession } from './storage';
import * as preview from './preview';

const API_URL = (process.env.EXPO_PUBLIC_API_URL || '').replace(/\/$/, '');
const PREVIEW = !API_URL || process.env.EXPO_PUBLIC_PREVIEW === '1';

export const previewMode = PREVIEW;

type RequestOptions = {
  method?: string;
  body?: Record<string, unknown>;
  headers?: Record<string, string>;
  query?: Record<string, string | undefined>;
};

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  if (!API_URL) {
    throw new Error('Set EXPO_PUBLIC_API_URL to the deployed HTTP API URL.');
  }
  const query = Object.entries(options.query || {})
    .filter(([, value]) => value !== undefined && value !== '')
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`)
    .join('&');
  const url = `${API_URL}${path}${query ? `?${query}` : ''}`;
  const headers: Record<string, string> = {
    'content-type': 'application/json',
    ...(options.headers || {}),
  };
  const response = await fetch(url, {
    method: options.method || 'GET',
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  let data: any = {};
  const text = await response.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { error: text };
    }
  }
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data as T;
}

function childHeaders(session: ChildSession) {
  return { 'x-child-token': session.token };
}

function parentHeaders(session: ParentSession) {
  return { 'x-parent-token': session.token };
}

export function createChild(name: string, phone: string) {
  if (PREVIEW) return preview.createChild(name, phone);
  return request<any>('/app/child', {
    method: 'POST',
    body: { name, phone },
  });
}

export function signInChild(idToken: string) {
  if (PREVIEW) return preview.signInChild(idToken);
  return request<any>('/app/auth/google', {
    method: 'POST',
    body: { id_token: idToken },
  });
}

export function updateChildProfile(session: ChildSession, input: { name?: string; phone?: string }) {
  if (PREVIEW) return preview.updateChildProfile(session, input);
  return request<any>('/app/child', {
    method: 'PATCH',
    headers: childHeaders(session),
    body: { family_id: session.familyId, ...input },
  });
}

export type ParentInput = {
  name: string;
  call: string;
  phone?: string;
  city: string;
  language: string;
  conditions?: string;
  reminder_label?: string;
  reminder_time?: string;
};

export function addParent(session: ChildSession, input: ParentInput) {
  if (PREVIEW) return preview.addParent(session, input);
  return request<any>('/app/parents', {
    method: 'POST',
    headers: childHeaders(session),
    body: { family_id: session.familyId, ...input },
  });
}

export function updateParent(session: ChildSession, parentId: string, patch: Record<string, unknown>) {
  if (PREVIEW) return preview.updateParent(session, parentId, patch);
  return request<any>('/app/parents', {
    method: 'PATCH',
    headers: childHeaders(session),
    body: { family_id: session.familyId, parent_id: parentId, ...patch },
  });
}

export function childDashboard(session: ChildSession) {
  if (PREVIEW) return preview.childDashboard(session);
  return request<any>('/app/child/dashboard', {
    headers: childHeaders(session),
    query: { family_id: session.familyId },
  });
}

export function getChildChat(session: ChildSession, parentId: string) {
  if (PREVIEW) return preview.getChildChat(session, parentId);
  return request<any>('/app/child/chat', {
    headers: childHeaders(session),
    query: { family_id: session.familyId, parent_id: parentId },
  });
}

export function postChildChat(
  session: ChildSession,
  parentId: string,
  payload: { text?: string; audio_base64?: string; media_type?: string },
) {
  if (PREVIEW) return preview.postChildChat(session, parentId, payload);
  return request<any>('/app/child/chat', {
    method: 'POST',
    headers: childHeaders(session),
    body: { family_id: session.familyId, parent_id: parentId, ...payload },
  });
}

export function joinParent(inviteCode: string) {
  if (PREVIEW) return preview.joinParent(inviteCode);
  return request<any>('/app/join', {
    method: 'POST',
    body: { invite_code: inviteCode },
  });
}

export function parentDashboard(session: ParentSession) {
  if (PREVIEW) return preview.parentDashboard(session);
  return request<any>('/app/parent/dashboard', {
    headers: parentHeaders(session),
    query: { parent_id: session.parentId },
  });
}

export function postParentChat(
  session: ParentSession,
  payload: { text?: string; audio_base64?: string; media_type?: string },
) {
  if (PREVIEW) return preview.postParentChat(session, payload);
  return request<any>('/app/parent/chat', {
    method: 'POST',
    headers: parentHeaders(session),
    body: { parent_id: session.parentId, ...payload },
  });
}

export function setReminderDone(session: ParentSession, reminderId: string, done: boolean) {
  if (PREVIEW) return preview.setReminderDone(session, reminderId, done);
  return request<any>('/app/parent/reminders/done', {
    method: 'POST',
    headers: parentHeaders(session),
    body: { parent_id: session.parentId, reminder_id: reminderId, done },
  });
}

export function updateParentProfile(session: ParentSession, patch: Record<string, unknown>) {
  if (PREVIEW) return preview.updateParentProfile(session, patch);
  return request<any>('/app/parent/profile', {
    method: 'PATCH',
    headers: parentHeaders(session),
    body: { parent_id: session.parentId, ...patch },
  });
}

export function parentEmergency(session: ParentSession) {
  if (PREVIEW) return preview.parentEmergency(session);
  return request<any>('/app/parent/emergency', {
    method: 'POST',
    headers: parentHeaders(session),
    body: { parent_id: session.parentId },
  });
}
