import { useState } from 'react';
import { updateChildProfile } from '../api';
import { Button, Card, ErrorText, Field, Page } from '../ui';
import type { ChildSession } from '../storage';

type Props = {
  session: ChildSession;
  onBack: () => void;
  onDone: (session: ChildSession) => void;
};

export function ChildSetupPage({ session, onBack, onDone }: Props) {
  const [name, setName] = useState(session.name || '');
  const [phone, setPhone] = useState(session.phone || '');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError('Please enter your name.');
      return;
    }
    if (!phone.trim()) {
      setError('Please enter your phone number so your parents can call you in an emergency.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const data = await updateChildProfile(session, { name: name.trim(), phone: phone.trim() });
      onDone({
        role: 'child',
        familyId: data.family_id || session.familyId,
        token: data.child_token || session.token,
        name: data.child?.name || name.trim(),
        phone: data.child?.phone || phone.trim(),
        email: data.child?.email || session.email || '',
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save your profile.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Page narrow>
      <p className="eyebrow">Step 2 of 2</p>
      <h1 className="title">Finish your profile</h1>
      <p className="subtitle">Your parents will see this name. Your phone number is used only when they press the emergency button.</p>

      {session.email ? (
        <div className="notice">
          <strong>Signed in with Google</strong>
          <div>{session.email}</div>
        </div>
      ) : null}

      <Card>
        <form className="stack" onSubmit={submit}>
          <Field label="Your name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" />
          <Field label="Your phone number" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="e.g. 9876543210" />
          <p className="muted">Next, you will add your parents and share their invite codes.</p>
          <ErrorText message={error} />
          <Button type="submit" disabled={loading}>{loading ? 'Saving...' : 'Open my dashboard'}</Button>
          <Button type="button" variant="secondary" onClick={onBack}>Use another Google account</Button>
        </form>
      </Card>
    </Page>
  );
}
