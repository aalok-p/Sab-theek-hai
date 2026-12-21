import { Link } from 'react-router-dom';
import { Page } from '../ui';
import type { ChildSession } from '../storage';

type Props = {
  onSignedIn: (session: ChildSession, needsProfile: boolean) => void;
};

export function ChildSignInPage(_props: Props) {
  return (
    <Page narrow>
      <Link className="link-btn back" to="/">‹ Back</Link>
      <p className="muted">Child sign-in will be added next.</p>
    </Page>
  );
}
