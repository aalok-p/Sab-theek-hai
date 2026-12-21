import { Link } from 'react-router-dom';
import { Page } from '../ui';
import type { ParentSession } from '../storage';

export function ParentJoinPage(_props: { onJoined: (session: ParentSession) => void }) {
  return <Page narrow><Link className="link-btn back" to="/">‹ Back</Link><p className="muted">Parent join coming next.</p></Page>;
}
