import { useState } from 'react';
import { Share, StyleSheet, Text, View } from 'react-native';
import { updateParent } from '../api';
import { Button, Card, Chip, ErrorText, Screen, Subtitle, Title } from '../components/ui';
import type { ChildSession } from '../storage';
import { colors, languages } from '../theme';

type Props = {
  session: ChildSession;
  dashboard: any;
  onRefresh: () => void;
  onAddParent: () => void;
  onLogout: () => void;
};

export function ChildSettingsScreen({ session, dashboard, onRefresh, onAddParent, onLogout }: Props) {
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
    await Share.share({
      message: `Join me on Sab Theek Hai. Install the app and enter invite code ${parent.invite_code}, or tap ${parent.invite_link}`,
    });
  }

  return (
    <Screen>
      <Title>Settings</Title>
      <ErrorText>{error}</ErrorText>
      <Card>
        <Text style={styles.name}>{session.name}</Text>
        <Text style={styles.muted}>{session.phone}</Text>
        <Text style={styles.muted}>Family ID: {session.familyId}</Text>
      </Card>

      <Text style={styles.section}>Parents</Text>
      {(dashboard?.parents || []).map((parent: any) => (
        <Card key={parent.parent_id}>
          <View style={styles.row}>
            <View style={styles.grow}>
              <Text style={styles.name}>{parent.call}</Text>
              <Text style={styles.muted}>
                {parent.name} · {parent.city || 'No city'}
              </Text>
            </View>
            <Text style={styles.joined}>{parent.joined ? 'Joined' : 'Not joined'}</Text>
          </View>
          {parent.conditions?.length ? (
            <Text style={styles.muted}>Conditions: {parent.conditions.join(', ')}</Text>
          ) : null}
          <Text style={styles.muted}>
            Invite code: {parent.invite_code}
          </Text>
          <Text style={styles.label}>Message language</Text>
          <View style={styles.chips}>
            {languages.map((item) => (
              <Chip
                key={item.code}
                label={item.label}
                selected={parent.language === item.code}
                onPress={() => {
                  if (busyId !== parent.parent_id && parent.language !== item.code) {
                    changeLanguage(parent.parent_id, item.code);
                  }
                }}
              />
            ))}
          </View>
          <Button title="Share invite" onPress={() => share(parent)} variant="secondary" />
        </Card>
      ))}

      <Button title="Add another parent" onPress={onAddParent} />
      <Button title="Switch profile" onPress={onLogout} variant="secondary" />
      <Subtitle>Each parent is separate. Reminders and chat for one parent never change the other.</Subtitle>
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  grow: { flex: 1 },
  name: { fontSize: 20, fontWeight: '800', color: colors.ink },
  muted: { fontSize: 15, color: colors.muted, lineHeight: 21 },
  section: { fontSize: 18, fontWeight: '800', color: colors.ink, marginTop: 4 },
  label: { fontSize: 14, fontWeight: '700', color: colors.ink, marginTop: 4 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  joined: { fontSize: 13, fontWeight: '700', color: colors.teal },
});
