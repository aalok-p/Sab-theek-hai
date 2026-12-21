import { Page } from '../ui';
import type { ParentSession } from '../storage';

export function ParentDashboardPage({ session }: { session: ParentSession; onLogout: () => void }) {
  return <Page><p className="muted">Welcome, {session.call}.</p></Page>;
}
