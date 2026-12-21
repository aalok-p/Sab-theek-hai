import { useState } from 'react';
import { addParent } from '../api';
import { Button, Card, Chip, ErrorText, Field, Page, languages } from '../ui';
import type { ChildSession } from '../storage';

type CreatedParent = {
  parent_id: string;
  call: string;
  invite_code: string;
  invite_link: string;
  language_name: string;
};

export function AddParentPage({
  session,
  onDone,
  onCancel,
}: {
  session: ChildSession;
  onDone: () => void;
  onCancel?: () => void;
}) {
  const [name, setName] = useState('');
  const [call, setCall] = useState('');
  const [phone, setPhone] = useState('');
  const [city, setCity] = useState('');
  const [language, setLanguage] = useState('hi-IN');
  const [conditions, setConditions] = useState('');
  const [reminderLabel, setReminderLabel] = useState('');
  const [reminderTime, setReminderTime] = useState('07:30');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [created, setCreated] = useState<CreatedParent | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim() || !call.trim()) {
      setError('Please enter your parent name and how you call them.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const data = await addParent(session, {
        name: name.trim(),
        call: call.trim(),
        phone: phone.trim(),
        city: city.trim(),
        language,
        conditions: conditions.trim(),
        reminder_label: reminderLabel.trim(),
        reminder_time: reminderTime.trim() || '07:30',
      });
      setCreated(data.parent);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add parent.');
    } finally {
      setLoading(false);
    }
  }

  function reset() {
    setName('');
    setCall('');
    setPhone('');
    setCity('');
    setConditions('');
    setReminderLabel('');
    setReminderTime('07:30');
    setCreated(null);
    setError('');
  }

  async function shareInvite() {
    if (!created) return;
    const message = `Join me on Hushiee. Enter invite code ${created.invite_code} or tap ${created.invite_link}`;
    if (navigator.share) {
      await navigator.share({ title: 'Hushiee invite', text: message });
      return;
    }
    await navigator.clipboard.writeText(message);
    setError('Invite copied to clipboard.');
  }

  if (created) {
    return (
      <Page narrow>
        <p className="eyebrow">Parent added</p>
        <h1 className="title">{created.call}</h1>
        <p className="subtitle">Share this invite code with {created.call} so they can open their own dashboard.</p>
        <Card tone="green">
          <p className="eyebrow">Invite code</p>
          <p style={{ fontSize: 42, fontWeight: 900, letterSpacing: 6, color: 'var(--teal)', margin: 0 }}>{created.invite_code}</p>
          <div className="divider" />
          <p className="muted" style={{ wordBreak: 'break-word' }}>{created.invite_link}</p>
        </Card>
        <p className="muted">{created.call} will get messages in {created.language_name}. You can change this later from Settings.</p>
        <ErrorText message={error} />
        <Button onClick={shareInvite}>Share invite</Button>
        <Button variant="secondary" onClick={reset}>Add another parent</Button>
        <Button variant="secondary" onClick={onDone}>Done</Button>
      </Page>
    );
  }

  return (
    <Page narrow>
      <p className="eyebrow">Add a parent</p>
      <h1 className="title">Add a parent</h1>
      <p className="subtitle">Each parent gets their own dashboard, reminders and language.</p>
      <form className="stack" onSubmit={submit}>
        <Card>
          <p className="eyebrow">About them</p>
          <Field label="Parent name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" />
          <Field label="What do you call them?" value={call} onChange={(e) => setCall(e.target.value)} placeholder="e.g. Papa / Mummy" />
          <Field label="Parent phone (optional)" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Phone number" />
          <Field label="City" value={city} onChange={(e) => setCity(e.target.value)} placeholder="City" />
        </Card>
        <Card>
          <p className="eyebrow">How the assistant speaks to them</p>
          <div className="row wrap">
            {languages.map((item) => (
              <Chip key={item.code} label={item.label} selected={language === item.code} onClick={() => setLanguage(item.code)} />
            ))}
          </div>
        </Card>
        <Card>
          <p className="eyebrow">Health and reminders</p>
          <Field label="Health conditions" value={conditions} onChange={(e) => setConditions(e.target.value)} placeholder="e.g. BP, sugar" />
          <Field label="Daily medicine reminder" value={reminderLabel} onChange={(e) => setReminderLabel(e.target.value)} placeholder="e.g. BP tablet" />
          <Field label="Reminder time (24h)" value={reminderTime} onChange={(e) => setReminderTime(e.target.value)} placeholder="07:30" />
        </Card>
        <ErrorText message={error} />
        <Button type="submit" disabled={loading}>{loading ? 'Adding...' : 'Add parent'}</Button>
        {onCancel ? <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button> : null}
      </form>
    </Page>
  );
}
