import AsyncStorage from '@react-native-async-storage/async-storage';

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

const SESSION_KEY = 'sth.session';

export async function loadSession(): Promise<Session | null> {
  const raw = await AsyncStorage.getItem(SESSION_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as Session;
  } catch {
    return null;
  }
}

export async function saveSession(session: Session): Promise<void> {
  await AsyncStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export async function clearSession(): Promise<void> {
  await AsyncStorage.removeItem(SESSION_KEY);
}
