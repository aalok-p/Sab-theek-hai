import { Avatar, Badge, Button, Card, ErrorText, levelTone, medLabel, moodLabel } from '../ui';
import type { ChildSession } from '../storage';

type Props = {
  session: ChildSession;
  dashboard: any;
  activeParentId: string;
  onSelectParent: (id: string) => void;
  onRefresh: () => void;
  refreshing: boolean;
  error?: string;
  onAddParent: () => void;
};

export function ChildHomePage({
  session,
  dashboard,
  activeParentId,
  onSelectParent,
  onRefresh,
  refreshing,
  error,
  onAddParent,
}: Props) {
  const parents = dashboard?.parents || [];
  const active = parents.find((item: any) => item.parent_id === activeParentId) || parents[0];
  const today = active?.today || null;
  const day = today || active?.days?.[0] || null;
  const alerts = (dashboard?.alerts || []).filter((item: any) => !active || item.parent_id === active.parent_id);
  const dateText = new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'short' });

  async function shareInvite() {
    if (!active) return;
    const message = `Join me on Hushiee. Enter invite code ${active.invite_code} or tap ${active.invite_link}`;
    if (navigator.share) {
      await navigator.share({ title: 'Hushiee invite', text: message });
      return;
    }
    await navigator.clipboard.writeText(message);
  }

  return (
    <div className="stack">
      <div className="row-between">
        <div>
          <h1 className="title" style={{ fontSize: 30 }}>Hello, {session.name}</h1>
          <p className="muted">{dateText}</p>
        </div>
        <div className="row">
          <Button variant="secondary" small onClick={onRefresh} disabled={refreshing}>{refreshing ? 'Refreshing...' : 'Refresh'}</Button>
          <Avatar label={session.name} size={48} />
        </div>
      </div>

      <ErrorText message={error} />

      {parents.length > 1 ? (
        <div className="row wrap">
          {parents.map((item: any) => {
            const selected = active?.parent_id === item.parent_id;
            return (
              <button
                key={item.parent_id}
                type="button"
                className={`chip ${selected ? 'chip-selected' : ''}`}
                onClick={() => onSelectParent(item.parent_id)}
              >
                {item.call}
              </button>
            );
          })}
        </div>
      ) : null}

      {!active ? (
        <Card>
          <p className="subtitle">Add a parent to get started.</p>
          <Button onClick={onAddParent}>Add parent</Button>
        </Card>
      ) : (
        <>
          <Card tone={levelTone(day?.level)}>
            <div className="row-between">
              <div className="row">
                <Avatar label={active.call} size={52} />
                <div>
                  <p style={{ margin: 0, fontSize: 22, fontWeight: 900 }}>{active.call}</p>
                  {active.city ? <p className="muted">{active.city}</p> : null}
                </div>
              </div>
              <Badge level={day?.level || 'green'} />
            </div>
            {day ? (
              <>
                <p style={{ margin: 0, fontSize: 18, lineHeight: 1.5 }}>{day.summary || 'No summary yet.'}</p>
                <div className="metric-grid">
                  <div className="metric">
                    <div className="metric-label">Medicine</div>
                    <div className="metric-value">{medLabel(day.meds_taken)}</div>
                  </div>
                  <div className="metric">
                    <div className="metric-label">Mood</div>
                    <div className="metric-value">{moodLabel(day.mood)}</div>
                  </div>
                </div>
              </>
            ) : (
              <p className="muted">No update yet.</p>
            )}
          </Card>

          {!active.joined ? (
            <Card>
              <p className="eyebrow">Invite code</p>
              <p style={{ margin: 0, fontSize: 34, fontWeight: 900, letterSpacing: 4, color: 'var(--teal)' }}>{active.invite_code}</p>
              <p className="muted" style={{ wordBreak: 'break-word' }}>{active.invite_link}</p>
              <Button variant="secondary" onClick={shareInvite}>Share invite</Button>
            </Card>
          ) : null}

          {alerts.length > 0 ? (
            <>
              <p className="eyebrow">Needs attention</p>
              {alerts.slice(0, 8).map((alert: any) => (
                <Card key={alert.alert_id} tone={alert.level === 'red' || alert.type === 'emergency' ? 'red' : 'amber'}>
                  <div className="row-between">
                    <p style={{ margin: 0, fontWeight: 800, color: alert.level === 'red' ? 'var(--red)' : 'var(--amber)' }}>
                      {alert.type === 'emergency' ? 'Emergency' : 'Alert'}
                    </p>
                  </div>
                  <p style={{ margin: 0 }}>{alert.text}</p>
                </Card>
              ))}
            </>
          ) : null}

          <Button variant="secondary" onClick={onAddParent}>Add another parent</Button>
        </>
      )}
    </div>
  );
}
