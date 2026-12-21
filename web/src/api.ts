import { apiUrl } from './config';
import type { ChildSession, ParentSession } from './storage';

type RequestOptions = {
  method?: string;
  body?: Record<string, unknown>;
  headers?: Record<string, string>;
  query?: Record<string, string | undefined>;
};

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  if (!apiUrl) {
    throw new Error('Set VITE_API_URL to the deployed API URL.');
  }
  const query = Object.entries(options.query || {})
    .filter(([, value]) => value !== undefined && value !== '')
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`)
    .join('&');
  const url = `${apiUrl}${path}${query ? `?${query}` : ''}`;
  const headers: Record<string, string> = {
    'content-type': 'application/json',
    ...(options.headers || {}),
  };
  const response = await fetch(url, {
    method: options.method || 'GET',
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const text = await response.text();
  let data: any = {};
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

export function signInChild(idToken: string) {
  return request<any>('/app/auth/google', {
    method: 'POST',
    body: { id_token: idToken },
  });
}

export function updateChildProfile(session: ChildSession, input: { name?: string; phone?: string }) {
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
  return request<any>('/app/parents', {
    method: 'POST',
    headers: childHeaders(session),
    body: { family_id: session.familyId, ...input },
  });
}

export function updateParent(session: ChildSession, parentId: string, patch: Record<string, unknown>) {
  return request<any>('/app/parents', {
    method: 'PATCH',
    headers: childHeaders(session),
    body: { family_id: session.familyId, parent_id: parentId, ...patch },
  });
}

export function childDashboard(session: ChildSession) {
  return request<any>('/app/child/dashboard', {
    headers: childHeaders(session),
    query: { family_id: session.familyId },
  });
}

export function getChildChat(session: ChildSession, parentId: string) {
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
  return request<any>('/app/child/chat', {
    method: 'POST',
    headers: childHeaders(session),
    body: { family_id: session.familyId, parent_id: parentId, ...payload },
  });
}

export function joinParent(inviteCode: string) {
  return request<any>('/app/join', {
    method: 'POST',
    body: { invite_code: inviteCode },
  });
}

export function parentDashboard(session: ParentSession) {
  return request<any>('/app/parent/dashboard', {
    headers: parentHeaders(session),
    query: { parent_id: session.parentId },
  });
}

export function postParentChat(
  session: ParentSession,
  payload: { text?: string; audio_base64?: string; media_type?: string },
) {
  return request<any>('/app/parent/chat', {
    method: 'POST',
    headers: parentHeaders(session),
    body: { parent_id: session.parentId, ...payload },
  });
}

export function setReminderDone(session: ParentSession, reminderId: string, done: boolean) {
  return request<any>('/app/parent/reminders/done', {
    method: 'POST',
    headers: parentHeaders(session),
    body: { parent_id: session.parentId, reminder_id: reminderId, done },
  });
}

export function updateParentProfile(session: ParentSession, patch: Record<string, unknown>) {
  return request<any>('/app/parent/profile', {
    method: 'PATCH',
    headers: parentHeaders(session),
    body: { parent_id: session.parentId, ...patch },
  });
}

export function parentEmergency(session: ParentSession) {
  return request<any>('/app/parent/emergency', {
    method: 'POST',
    headers: parentHeaders(session),
    body: { parent_id: session.parentId },
  });
}
