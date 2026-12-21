export type ChildSession = {
  role: 'child';
  familyId: string;
  token: string;
  name: string;
  phone: string;
  email?: string;
};

export type ParentSession = {
  role: 'parent';
  parentId: string;
  familyId: string;
  token: string;
  call: string;
};

export type Session = ChildSession | ParentSession;

const SESSION_KEY = 'hushiee.session';

export function loadSession(): Session | null {
  const raw = localStorage.getItem(SESSION_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as Session;
  } catch {
    return null;
  }
}

export function saveSession(session: Session): void {
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export function clearSession(): void {
  localStorage.removeItem(SESSION_KEY);
}
