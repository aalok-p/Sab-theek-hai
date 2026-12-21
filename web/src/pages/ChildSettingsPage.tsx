import { useState } from 'react';
import { updateParent } from '../api';
import { Avatar, Button, Card, Chip, ErrorText, languages } from '../ui';
import type { ChildSession } from '../storage';

type Props = {
  session: ChildSession;
  dashboard: any;
  onRefresh: () => void;
  onAddParent: () => void;
  onLogout: () => void;
};

export function ChildSettingsPage({ session, dashboard, onRefresh, onAddParent, onLogout }: Props) {
  const [error, setError] = useState('');
  const [busyId, setBusyId] = useState('');

  async function changeLanguage(parentId: string, language: string) {
    setError('');
    setBusyId(parentId);
    try {
      await updateParent(session, parentId, { language });
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update language.');
    } finally {
      setBusyId('');
    }
  }

  async function share(parent: any) {
    const message = `Join me on Hushiee. Enter invite code ${parent.invite_code} or tap ${parent.invite_link}`;
    if (navigator.share) {
      await navigator.share({ title: 'Hushiee invite', text: message });
      return;
    }
    await navigator.clipboard.writeText(message);
    setError('Invite copied to clipboard.');
  }

  const parents = dashboard?.parents || [];

  return (
    <div className="stack">
      <h2 className="title" style={{ fontSize: 30 }}>Settings</h2>
      <ErrorText message={error} />

      <Card>
        <div className="row">
          <Avatar label={session.name} size={52} />
          <div className="grow">
            <p style={{ margin: 0, fontSize: 20, fontWeight: 800 }}>{session.name}</p>
            <p className="muted">{session.email || session.phone}</p>
          </div>
        </div>
      </Card>

      <p className="eyebrow">Parents</p>
      {parents.map((parent: any) => (
        <Card key={parent.parent_id}>
          <div className="row-between">
            <div className="row">
              <Avatar label={parent.call} size={44} />
              <div>
                <p style={{ margin: 0, fontSize: 18, fontWeight: 800 }}>{parent.call}</p>
                {parent.name !== parent.call ? <p className="muted">{parent.name}</p> : null}
              </div>
            </div>
            <span className={`badge ${parent.joined ? 'badge-green' : 'badge-amber'}`}>{parent.joined ? 'Joined' : 'Invited'}</span>
          </div>

          {!parent.joined ? <p className="muted">Code: <strong style={{ color: 'var(--teal)' }}>{parent.invite_code}</strong></p> : null}

          <p className="label">Language</p>
          <div className="row wrap">
            {languages.map((item) => (
              <Chip
                key={item.code}
                label={item.label}
                selected={parent.language === item.code}
                onClick={() => {
                  if (busyId !== parent.parent_id && parent.language !== item.code) {
                    changeLanguage(parent.parent_id, item.code);
                  }
                }}
              />
            ))}
          </div>

          {!parent.joined ? <Button variant="secondary" onClick={() => share(parent)}>Share invite</Button> : null}
        </Card>
      ))}

      <Button onClick={onAddParent}>Add parent</Button>
      <Button variant="secondary" onClick={onLogout}>Sign out</Button>
    </div>
  );
}
