import { Link } from 'react-router-dom';
import { Page } from '../ui';

export function TermsPage() {
  return (
    <Page narrow>
      <div className="stack">
        <div className="row">
          <Link className="btn btn-secondary btn-small" to="/">Back</Link>
        </div>
        <p className="eyebrow">Hushiee</p>
        <h1 className="title">Terms of Service</h1>
        <p className="muted">Last updated: December 22, 2026</p>

        <div className="card stack">
          <p className="subtitle">
            By using Hushiee, you agree to these terms.
          </p>

          <h2 className="label">What Hushiee is</h2>
          <p className="muted">
            Hushiee is a family communication tool that helps families check in with elderly parents.
            Hushiee is not a medical device, does not provide medical advice, diagnosis, or treatment,
            and should not be used as a substitute for professional care or emergency services.
          </p>

          <h2 className="label">Emergency</h2>
          <p className="muted">
            If there is a medical emergency, contact local emergency services immediately (for example
            112 or 108 in India) or a qualified doctor.
          </p>

          <h2 className="label">Your responsibilities</h2>
          <p className="muted">
            You are responsible for the information you provide and for using the app lawfully. You should
            only add people and information you have permission to share. You must keep your account access secure.
          </p>

          <h2 className="label">Accounts</h2>
          <p className="muted">
            Child/caregiver accounts may sign in with Google. Parent access may use invite codes/links.
            You are responsible for activity under your account.
          </p>

          <h2 className="label">Service availability</h2>
          <p className="muted">
            Hushiee is provided on an "as is" and "as available" basis. We may change, pause, or stop
            parts of the service at any time.
          </p>

          <h2 className="label">Limitation of liability</h2>
          <p className="muted">
            To the extent allowed by law, Hushiee and its creators are not liable for indirect, incidental,
            or consequential damages arising from use of the service.
          </p>

          <h2 className="label">Contact</h2>
          <p className="muted">
            For questions about these terms, contact: alokpal2803@gmail.com
          </p>
        </div>
      </div>
    </Page>
  );
}
