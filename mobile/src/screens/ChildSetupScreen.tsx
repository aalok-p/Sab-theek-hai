import { useState } from 'react';
import { StyleSheet, Text } from 'react-native';
import { Button, Card, ErrorText, Eyebrow, Field, Screen, Subtitle, Title } from '../components/ui';
import { createChild } from '../api';
import type { ChildSession } from '../storage';

export function ChildSetupScreen({
  onBack,
  onCreated,
}: {
  onBack: () => void;
  onCreated: (session: ChildSession) => void;
}) {
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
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
      const data = await createChild(name.trim(), phone.trim());
      onCreated({
        role: 'child',
        familyId: data.family_id,
        token: data.child_token,
        name: data.child?.name || name.trim(),
        phone: data.child?.phone || phone.trim(),
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create profile.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Screen>
      <Eyebrow>Step 1 of 2</Eyebrow>
      <Title>Your details</Title>
      <Subtitle>This helps your parents know who is checking in on them. You can add parents next.</Subtitle>
      <Card>
        <Field label="Your name" value={name} onChangeText={setName} placeholder="e.g. Priya" />
        <Field
          label="Your phone number"
          value={phone}
          onChangeText={setPhone}
          placeholder="e.g. 9876543210"
          keyboardType="phone-pad"
        />
        <Text style={styles.hint}>Used only when a parent presses the emergency button.</Text>
      </Card>
      <ErrorText>{error}</ErrorText>
      <Button title="Continue" onPress={submit} loading={loading} />
      <Button title="Back" onPress={onBack} variant="secondary" />
    </Screen>
  );
}

const styles = StyleSheet.create({
  hint: { fontSize: 13, color: '#7A8881', lineHeight: 19, marginTop: 2 },
});
