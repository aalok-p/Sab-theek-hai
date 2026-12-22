import { Link } from 'react-router-dom';
import { Page } from '../ui';

export function WelcomePage() {
  return (
    <Page narrow center>
      <div className="hero">
        <img src="/logo.png" alt="Hushiee logo" style={{ width: 88, height: 88, objectFit: 'contain', marginBottom: 8 }} />
        <h1 className="hero-title">Hushiee</h1>
        <p className="hero-tagline">Care for the ones you love.</p>
      </div>
      <div className="stack">
        <Link className="btn btn-primary btn-block" to="/join">Sign in as Parent</Link>
        <Link className="btn btn-secondary btn-block" to="/child/sign-in">Sign in as Child</Link>
      </div>
      <p className="muted" style={{ marginTop: 24, textAlign: 'center' }}>
        <Link to="/privacy">Privacy Policy</Link> · <Link to="/terms">Terms of Service</Link>
      </p>
    </Page>
  );
}
