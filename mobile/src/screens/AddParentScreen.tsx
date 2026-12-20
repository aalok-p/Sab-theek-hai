import { useState } from 'react';
import { Share, StyleSheet, Text, View } from 'react-native';
import { addParent } from '../api';
import { Avatar, Button, Card, Chip, ErrorText, Eyebrow, Field, Screen, Subtitle, Title } from '../components/ui';
import type { ChildSession } from '../storage';
import { colors, languages } from '../theme';

type CreatedParent = {
  parent_id: string;
  call: string;
  invite_code: string;
  invite_link: string;
  language_name: string;
};

export function AddParentScreen({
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

  async function submit() {
    setError('');
    if (!name.trim() || !call.trim()) {
      setError('Please enter your parent name and how you call them.');
      return;
    }
    setLoading(true);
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
    await Share.share({
      message: `Join me on Sab Theek Hai. Install the app and enter invite code ${created.invite_code}, or tap ${created.invite_link}`,
    });
  }

  if (created) {
    return (
      <Screen>
        <View style={styles.doneHeader}>
          <Avatar label={created.call} size={56} />
          <View style={styles.grow}>
            <Eyebrow>Parent added</Eyebrow>
            <Title>{created.call}</Title>
          </View>
        </View>
        <Subtitle>Share this invite code with {created.call} so they can open their own dashboard.</Subtitle>
        <Card tone="green">
          <Text style={styles.codeLabel}>INVITE CODE</Text>
          <Text style={styles.code}>{created.invite_code}</Text>
          <View style={styles.divider} />
          <Text style={styles.link} numberOfLines={2}>{created.invite_link}</Text>
        </Card>
        <Text style={styles.note}>
          {created.call} will get messages in {created.language_name}. You can change this later from Settings.
        </Text>
        <Button title="Share invite" onPress={shareInvite} />
        <Button title="Add another parent" onPress={reset} variant="secondary" />
        <Button title="Done" onPress={onDone} />
      </Screen>
    );
  }

  return (
    <Screen>
      <Eyebrow>Step 2 of 2</Eyebrow>
      <Title>Add a parent</Title>
      <Subtitle>Each parent gets their own dashboard, reminders and language.</Subtitle>

      <Card>
        <Text style={styles.section}>About them</Text>
        <Field label="Parent name" value={name} onChangeText={setName} placeholder="e.g. Ramesh" />
        <Field label="What do you call them?" value={call} onChangeText={setCall} placeholder="e.g. Papa / Mummy" />
        <Field label="Parent phone (optional)" value={phone} onChangeText={setPhone} placeholder="Phone number" keyboardType="phone-pad" />
        <Field label="City" value={city} onChangeText={setCity} placeholder="e.g. Belagavi" />
      </Card>

      <Card>
        <Text style={styles.section}>How the assistant speaks to them</Text>
        <View style={styles.chips}>
          {languages.map((item) => (
            <Chip key={item.code} label={item.label} selected={language === item.code} onPress={() => setLanguage(item.code)} />
          ))}
        </View>
      </Card>

      <Card>
        <Text style={styles.section}>Health & reminders</Text>
        <Field
          label="Health conditions"
          value={conditions}
          onChangeText={setConditions}
          placeholder="e.g. BP, sugar"
        />
        <Field
          label="Daily medicine reminder"
          value={reminderLabel}
          onChangeText={setReminderLabel}
          placeholder="e.g. BP tablet"
        />
        <Field
          label="Reminder time (24h)"
          value={reminderTime}
          onChangeText={setReminderTime}
          placeholder="07:30"
          keyboardType="numbers-and-punctuation"
        />
      </Card>

      <ErrorText>{error}</ErrorText>
      <Button title="Add parent" onPress={submit} loading={loading} />
      {onCancel ? <Button title="Cancel" onPress={onCancel} variant="secondary" /> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  grow: { flex: 1 },
  doneHeader: { flexDirection: 'row', alignItems: 'center', gap: 14 },
  section: { fontSize: 13, fontWeight: '800', color: colors.teal, letterSpacing: 0.5, textTransform: 'uppercase' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  codeLabel: { fontSize: 11, fontWeight: '800', color: colors.green, letterSpacing: 1.4 },
  code: { fontSize: 42, fontWeight: '900', letterSpacing: 6, color: colors.teal },
  divider: { height: 1, backgroundColor: '#B9DFC9', marginVertical: 4 },
  link: { fontSize: 13, color: colors.inkSoft, lineHeight: 18 },
  note: { fontSize: 14, color: colors.muted, lineHeight: 21 },
});
