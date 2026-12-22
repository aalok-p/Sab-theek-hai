import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { signInChild } from '../api';
import { googleConfigured, renderGoogleButton } from '../google';
import { ErrorText, Page } from '../ui';
import type { ChildSession } from '../storage';

type Props = {
  onSignedIn: (session: ChildSession, needsProfile: boolean) => void;
};

function sessionFromAuth(data: any): ChildSession {
  return {
    role: 'child',
    familyId: data.family_id,
    token: data.child_token,
    name: data.child?.name || 'Child',
    phone: data.child?.phone || '',
    email: data.child?.email || '',
  };
}

export function ChildSignInPage({ onSignedIn }: Props) {
  const buttonRef = useRef<HTMLDivElement | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [accessEmail, setAccessEmail] = useState('');
  const [sent, setSent] = useState(false);

  useEffect(() => {
    if (!googleConfigured() || !buttonRef.current) return;
    let active = true;
    renderGoogleButton(
      buttonRef.current,
      async (credential) => {
        if (!active || busy) return;
        setBusy(true);
        setError('');
        try {
          const data = await signInChild(credential);
          if (active) onSignedIn(sessionFromAuth(data), Boolean(data.needs_profile));
        } catch (err) {
          if (active) {
            setError(err instanceof Error ? err.message : 'Could not sign in with Google.');
            setBusy(false);
          }
        }
      },
      (message) => {
        if (active) setError(message);
      },
    ).catch((err) => {
      if (active) setError(err instanceof Error ? err.message : 'Could not load Google sign-in.');
    });
    return () => {
      active = false;
    };
  }, [onSignedIn]);

  function submitAccessRequest(e: React.FormEvent) {
    e.preventDefault();
    const email = accessEmail.trim();
    if (!email) return;
    const subject = encodeURIComponent('Hushiee early access request');
    const body = encodeURIComponent(`Hi,\n\nPlease add me to the Hushiee test list.\n\nMy Google email: ${email}\n`);
    window.location.href = `mailto:alokpal2803@gmail.com?subject=${subject}&body=${body}`;
    setSent(true);
  }

  return (
    <Page narrow>
      <Link className="link-btn back" to="/">‹ Back</Link>
      <div className="hero">
        <img src="/logo.png" alt="Hushiee logo" style={{ width: 88, height: 88, objectFit: 'contain', marginBottom: 8 }} />
        <h1 className="title">Sign in as Child</h1>
        <p className="subtitle">Use your Google account to manage your family dashboard.</p>
      </div>
      <div className="stack">
        {googleConfigured() ? (
          <div className="card stack" style={{ alignItems: 'center' }}>
            <div ref={buttonRef} style={{ minHeight: 44 }} />
            {busy ? <p className="muted">Signing in...</p> : null}
          </div>
        ) : (
          <div className="card">
            <p className="muted">Google sign-in is not set up. Add VITE_GOOGLE_CLIENT_ID and a matching backend Google client ID.</p>
          </div>
        )}
        <div className="card" style={{ background: '#fbfaf7' }}>
          <p className="label" style={{ marginBottom: 6 }}>First time here?</p>
          <p className="muted" style={{ margin: '0 0 12px 0' }}>
            Hushiee is in early access. Drop your Google email and we will add you to the test list.
          </p>
          {sent ? (
            <p className="muted" style={{ margin: 0, color: 'var(--green)' }}>Thanks. Your mail app should open with the request.</p>
          ) : (
            <form onSubmit={submitAccessRequest} className="row" style={{ gap: 8 }}>
              <input
                className="input"
                type="email"
                placeholder="your@gmail.com"
                value={accessEmail}
                onChange={(e) => setAccessEmail(e.target.value)}
                style={{ flex: 1, minWidth: 0 }}
              />
              <button className="btn btn-secondary btn-small" type="submit">Send</button>
            </form>
          )}
        </div>
        <ErrorText message={error} />
      </div>
    </Page>
  );
}
