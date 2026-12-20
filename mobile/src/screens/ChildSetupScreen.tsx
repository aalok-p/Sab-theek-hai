import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { updateChildProfile } from '../api';
import { Button, Card, ErrorText, Eyebrow, Field, Screen, Subtitle, Title } from '../components/ui';
import type { ChildSession } from '../storage';
import { colors } from '../theme';

export function ChildSetupScreen({
  session,
  onBack,
  onCreated,
}: {
  session: ChildSession;
  onBack: () => void;
  onCreated: (session: ChildSession) => void;
}) {
  const [name, setName] = useState(session.name || '');
  const [phone, setPhone] = useState(session.phone || '');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit() {
    setError('');
    if (!name.trim()) {
      setError('Please enter your name.');
      return;
    }
    if (!phone.trim()) {
      setError('Please enter your phone number so your parents can call you in an emergency.');
      return;
    }
    setLoading(true);
    try {
      const data = await updateChildProfile(session, { name: name.trim(), phone: phone.trim() });
      onCreated({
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
    <Screen>
      <Eyebrow>Step 2 of 2</Eyebrow>
      <Title>Finish your profile</Title>
      <Subtitle>
        Your parents will see this name in their app. Your phone number is used only when they press
        the emergency button.
      </Subtitle>

      {session.email ? (
        <View style={styles.googleRow}>
          <View style={styles.gBadge}>
            <Text style={styles.gText}>G</Text>
          </View>
          <View style={styles.grow}>
            <Text style={styles.googleLabel}>Signed in with Google</Text>
            <Text style={styles.googleEmail}>{session.email}</Text>
          </View>
        </View>
      ) : null}

      <Card>
        <Field label="Your name" value={name} onChangeText={setName} placeholder="e.g. Priya" />
        <Field
          label="Your phone number"
          value={phone}
          onChangeText={setPhone}
          placeholder="e.g. 9876543210"
          keyboardType="phone-pad"
        />
        <Text style={styles.hint}>Next, you'll add your parents and share their invite codes.</Text>
      </Card>

      <ErrorText>{error}</ErrorText>
      <Button title="Open my dashboard" onPress={submit} loading={loading} />
      <Button title="Use another Google account" onPress={onBack} variant="secondary" />
    </Screen>
  );
}

const styles = StyleSheet.create({
  googleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 11,
    backgroundColor: colors.tealSoft,
    borderRadius: 16,
    paddingHorizontal: 14,
    paddingVertical: 12,
    borderWidth: 1,
    borderColor: '#C6E4DC',
  },
  gBadge: {
    width: 34,
    height: 34,
    borderRadius: 11,
    backgroundColor: colors.white,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: '#C6E4DC',
  },
  gText: { fontSize: 17, fontWeight: '900', color: colors.tealDark },
  grow: { flex: 1 },
  googleLabel: { fontSize: 11.5, fontWeight: '800', color: colors.tealDark, letterSpacing: 0.4, textTransform: 'uppercase' },
  googleEmail: { fontSize: 15, fontWeight: '700', color: colors.ink, marginTop: 2 },
  hint: { fontSize: 13, color: colors.muted, lineHeight: 19, marginTop: 2 },
});
