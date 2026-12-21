import { Page } from '../ui';
import type { ChildSession } from '../storage';

type Props = {
  session: ChildSession;
  onBack: () => void;
  onDone: (session: ChildSession) => void;
};

export function ChildSetupPage(_props: Props) {
  return <Page narrow><p className="muted">Setup coming next.</p></Page>;
}
