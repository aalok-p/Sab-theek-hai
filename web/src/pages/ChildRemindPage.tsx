import type { ChildSession } from '../storage';

export function ChildRemindPage(_props: {
  session: ChildSession;
  parentId: string;
  parentCall: string;
  parents: any[];
  onSelectParent: (id: string) => void;
  onChanged: () => void;
}) {
  return <p className="muted">Reminders coming next.</p>;
}
