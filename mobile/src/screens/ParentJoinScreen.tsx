import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { joinParent, previewMode } from '../api';
import { Button, Card, ErrorText, Eyebrow, Field, Screen, Subtitle, Title } from '../components/ui';
import type { ParentSession } from '../storage';
import { colors } from '../theme';

export function ParentJoinScreen({
  initialCode,
  onBack,
  onJoined,
}: {
  initialCode?: string;
  onBack: () => void;
  onJoined: (session: ParentSession) => void;
}) {
  const [code, setCode] = useState(initialCode || '');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit() {
    setError('');
    if (!code.trim()) {
      setError('Please enter the invite code shared by your child.');
      return;
    }
    setLoading(true);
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
    <Screen>
      <View style={styles.header}>
        <View style={styles.mark}>
          <Text style={styles.markText}>स</Text>
        </View>
        <View style={styles.grow}>
          <Eyebrow>Parent access</Eyebrow>
          <Title>Join your family</Title>
        </View>
      </View>
      <Subtitle>Enter the invite code your child shared with you. It opens your own private dashboard.</Subtitle>
      <Card>
        <Field
          label="Invite code"
          value={code}
          onChangeText={setCode}
          placeholder={previewMode ? 'Any code works in preview' : 'e.g. A1B2C3'}
          autoCapitalize="characters"
          style={styles.codeInput}
        />
        {previewMode ? <Text style={styles.hint}>Preview mode: use any code to open a sample parent dashboard.</Text> : null}
      </Card>
      <ErrorText>{error}</ErrorText>
      <Button title="Open my dashboard" onPress={submit} loading={loading} />
      <Button title="Back" onPress={onBack} variant="secondary" />
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  mark: { width: 48, height: 48, borderRadius: 16, backgroundColor: colors.teal, alignItems: 'center', justifyContent: 'center' },
  markText: { color: '#fff', fontSize: 24, fontWeight: '900' },
  codeInput: { letterSpacing: 2, fontWeight: '800', fontSize: 20 },
  hint: { fontSize: 12.5, color: colors.muted, lineHeight: 18 },
});
