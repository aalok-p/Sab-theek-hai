import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { joinParent } from '../api';
import { Button, Card, ErrorText, Field, Page } from '../ui';
import type { ParentSession } from '../storage';

export function ParentJoinPage({ onJoined }: { onJoined: (session: ParentSession) => void }) {
  const [params] = useSearchParams();
  const [code, setCode] = useState((params.get('code') || '').trim());
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!code.trim()) {
      setError('Please enter the invite code shared by your child.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const data = await joinParent(code.trim());
      onJoined({
        role: 'parent',
        parentId: data.parent_id,
        familyId: data.family_id,
        token: data.parent_token,
        call: data.parent?.call || 'Parent',
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not join. Check the invite code.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Page narrow>
      <Link className="link-btn back" to="/">‹ Back</Link>
      <p className="eyebrow">Parent access</p>
      <h1 className="title">Join your family</h1>
      <p className="subtitle">Enter the invite code your child shared with you. It opens your own private dashboard.</p>
      <Card>
        <form className="stack" onSubmit={submit}>
          <Field
            label="Invite code"
            value={code}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            placeholder="e.g. A1B2C3"
            autoCapitalize="characters"
          />
          <ErrorText message={error} />
          <Button type="submit" disabled={loading}>{loading ? 'Opening...' : 'Open my dashboard'}</Button>
        </form>
      </Card>
    </Page>
  );
}
