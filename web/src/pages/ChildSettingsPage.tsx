import type { ChildSession } from '../storage';

export function ChildSettingsPage(_props: {
  session: ChildSession;
  dashboard: any;
  onRefresh: () => void;
  onAddParent: () => void;
  onLogout: () => void;
}) {
  return <p className="muted">Settings coming next.</p>;
}
