import { Page } from '../ui';
import type { ChildSession } from '../storage';

export function ChildApp({ session }: { session: ChildSession; onLogout: () => void }) {
  return <Page><p className="muted">Welcome, {session.name}.</p></Page>;
}
