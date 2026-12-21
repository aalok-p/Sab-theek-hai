import { useEffect, useState } from 'react';
import { parentDashboard, parentEmergency, postParentChat, setReminderDone, updateParentProfile } from '../api';
import { Avatar, Button, Card, Chip, ErrorText, Page, Spinner, languages } from '../ui';
import { VoiceRecorder } from '../VoiceRecorder';
import type { ParentSession } from '../storage';

type Props = {
  session: ParentSession;
  onLogout: () => void;
};

export function ParentDashboardPage({ session, onLogout }: Props) {
  const [dashboard, setDashboard] = useState<any>(null);
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [sending, setSending] = useState(false);
  const [languageBusy, setLanguageBusy] = useState(false);
  const [emergencyBusy, setEmergencyBusy] = useState(false);
  const [error, setError] = useState('');

  async function load(showSpinner = false) {
    if (showSpinner) setRefreshing(true);
    setError('');
    try {
      const data = await parentDashboard(session);
      setDashboard(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load dashboard.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function changeLanguage(language: string) {
    if (languageBusy || dashboard?.parent?.language === language) return;
    setLanguageBusy(true);
    setError('');
    try {
      await updateParentProfile(session, { language });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not change language.');
    } finally {
      setLanguageBusy(false);
    }
  }

  async function sendText() {
    const value = text.trim();
    if (!value || sending) return;
    setSending(true);
    setText('');
    setError('');
    try {
      await postParentChat(session, { text: value });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send message.');
    } finally {
      setSending(false);
    }
  }

  async function sendAudio(audioBase64: string, mediaType: string) {
    if (sending) return;
    setSending(true);
    setError('');
    try {
      await postParentChat(session, { audio_base64: audioBase64, media_type: mediaType });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send voice note.');
    } finally {
      setSending(false);
    }
  }

  async function toggleReminder(reminderId: string, done: boolean) {
    setError('');
    try {
      await setReminderDone(session, reminderId, done);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update reminder.');
    }
  }

  async function emergency() {
    if (emergencyBusy) return;
    setEmergencyBusy(true);
    setError('');
    try {
      const result = await parentEmergency(session);
      if (result.call_number) {
        window.location.href = `tel:${result.call_number}`;
      } else {
        window.alert('Emergency alert sent. No family phone number is saved. Call 112 or 108 if urgent.');
      }
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send emergency alert.');
    } finally {
      setEmergencyBusy(false);
    }
  }

  if (loading || !dashboard) {
    return <Page><Spinner label="Loading..." /><ErrorText message={error} /></Page>;
  }

  const parent = dashboard.parent;
  const today = dashboard.today || {};
  const reminders = dashboard.reminders || [];
  const messages = dashboard.messages || [];
  const primaryContact = dashboard.emergency_contacts?.[0];
  const doneCount = reminders.filter((item: any) => item.done).length;

  return (
    <Page>
      <div className="row-between">
        <div className="row">
          <Avatar label={parent.call} size={52} />
          <div>
            <h1 className="title" style={{ fontSize: 28 }}>Namaste, {parent.call}</h1>
            <p className="muted">Your family dashboard</p>
          </div>
        </div>
        <div className="row">
          <Button variant="secondary" small onClick={() => load(true)} disabled={refreshing}>{refreshing ? 'Refreshing...' : 'Refresh'}</Button>
          <Button variant="secondary" small onClick={onLogout}>Switch</Button>
        </div>
      </div>

      <ErrorText message={error} />

      <div className="stack" style={{ gap: 8 }}>
        <p className="label">Language</p>
        <div className="row wrap">
          {languages.map((item) => (
            <Chip
              key={item.code}
              label={item.label}
              selected={parent.language === item.code}
              onClick={() => changeLanguage(item.code)}
            />
          ))}
        </div>
      </div>

      <Card tone={today.highlight ? 'red' : undefined}>
        <div className="row-between">
          <p className="eyebrow">Today</p>
          {today.weather?.temp_c !== undefined && today.weather?.temp_c !== null ? (
            <span className="badge badge-green">{today.weather.temp_c}°C</span>
          ) : null}
        </div>
        <p style={{ margin: 0, fontSize: 22, lineHeight: 1.5, fontWeight: 600 }}>{today.morning_message || 'Good morning. How are you feeling today?'}</p>
        {today.summary ? (
          <>
            <div className="divider" />
            <p style={{ margin: 0, fontSize: 17, fontWeight: 700, color: today.highlight ? 'var(--red)' : 'var(--ink)' }}>{today.summary}</p>
          </>
        ) : null}
        {today.highlight ? <p className="error">Please call your family now.</p> : null}
      </Card>

      <Card>
        <div className="row-between">
          <p className="eyebrow">Reminders</p>
          {reminders.length > 0 ? <span className="badge badge-green">{doneCount}/{reminders.length} done</span> : null}
        </div>
        {reminders.length === 0 ? <p className="muted">No reminders yet.</p> : null}
        {reminders.map((item: any) => (
          <button
            key={item.id}
            type="button"
            onClick={() => toggleReminder(item.id, !item.done)}
            className="row"
            style={{ width: '100%', textAlign: 'left', padding: '12px 0', border: 'none', borderTop: '1px solid var(--border)', background: 'transparent', cursor: 'pointer' }}
          >
            <span style={{ width: 28, height: 28, borderRadius: 9, border: '2px solid var(--teal)', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', background: item.done ? 'var(--teal)' : 'transparent', color: '#fff', fontWeight: 900, flexShrink: 0 }}>
              {item.done ? '✓' : ''}
            </span>
            <span className="grow">
              <span style={{ display: 'block', fontSize: 16, fontWeight: 700, color: 'var(--ink)', textDecoration: item.done ? 'line-through' : 'none' }}>{item.label || 'Medicine reminder'}</span>
              <span className="muted">{item.time} · {item.days}</span>
            </span>
            <span style={{ color: 'var(--teal)', fontWeight: 800, fontSize: 12 }}>{item.done ? 'Done' : 'Mark done'}</span>
          </button>
        ))}
      </Card>

      <Card tone="red">
        <p className="eyebrow">Emergency</p>
        <p className="muted">This sends an alert to your family and opens the phone call.</p>
        <Button variant="danger" onClick={emergency} disabled={emergencyBusy}>
          {emergencyBusy ? 'Sending...' : `Call ${primaryContact?.name || 'family'}`}
        </Button>
      </Card>

      <Card>
        <p className="eyebrow">Family assistant</p>
        <div className="chat-list">
          {messages.length === 0 ? <p className="muted">No messages yet.</p> : null}
          {messages.map((message: any) => (
            <div
              key={message.id}
              className={[
                'bubble',
                message.role === 'parent' ? 'bubble-parent' : 'bubble-agent',
                message.level === 'red' ? 'bubble-red' : '',
              ].join(' ').trim()}
            >
              {message.kind === 'emergency' ? <div className="bubble-tag">EMERGENCY ALERT</div> : null}
              <div>{message.text}</div>
            </div>
          ))}
        </div>
      </Card>

      <div className="stack">
        <div className="composer">
          <input
            className="input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Type a message"
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                sendText();
              }
            }}
            disabled={sending}
          />
          <Button type="button" onClick={sendText} disabled={sending || !text.trim()}>Send</Button>
        </div>
        <VoiceRecorder onAudio={sendAudio} disabled={sending} label="Record voice note" />
      </div>
    </Page>
  );
}
