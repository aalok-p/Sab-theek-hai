import { useState } from 'react';
import { Share, StyleSheet, Text, View } from 'react-native';
import { updateParent } from '../api';
import { Avatar, Button, Card, Chip, ErrorText, Screen } from '../components/ui';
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
      message: `Join me on Hushiee. Enter invite code ${parent.invite_code} or tap ${parent.invite_link}`,
    });
  }

  return (
    <Screen>
      <Text style={styles.pageTitle}>Settings</Text>
      <ErrorText>{error}</ErrorText>

      <Card>
        <View style={styles.profileRow}>
          <View style={styles.heart}>
            <Text style={styles.heartText}>♥</Text>
          </View>
          <View style={styles.grow}>
            <Text style={styles.name}>{session.name}</Text>
            <Text style={styles.muted}>{session.email || session.phone}</Text>
          </View>
        </View>
      </Card>

      <Text style={styles.section}>Parents</Text>
      {(dashboard?.parents || []).map((parent: any) => (
        <Card key={parent.parent_id}>
          <View style={styles.row}>
            <Avatar label={parent.call} size={44} />
            <View style={styles.grow}>
              <Text style={styles.name}>{parent.call}</Text>
              {parent.name !== parent.call ? <Text style={styles.muted}>{parent.name}</Text> : null}
            </View>
            <View style={[styles.joinedPill, parent.joined ? styles.joinedPillOn : styles.joinedPillOff]}>
              <Text style={[styles.joined, { color: parent.joined ? colors.green : colors.amber }]}>
                {parent.joined ? 'Joined' : 'Invited'}
              </Text>
            </View>
          </View>
          {!parent.joined ? <Text style={styles.codeLine}>Code: {parent.invite_code}</Text> : null}
          <Text style={styles.label}>Language</Text>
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
          {!parent.joined ? <Button title="Share invite" onPress={() => share(parent)} variant="secondary" /> : null}
        </Card>
      ))}

      <Button title="Add parent" onPress={onAddParent} />
      <Button title="Sign out" onPress={onLogout} variant="secondary" />
    </Screen>
  );
}

const styles = StyleSheet.create({
  pageTitle: { fontSize: 30, fontWeight: '900', color: colors.ink, letterSpacing: -0.6 },
  profileRow: { flexDirection: 'row', alignItems: 'center', gap: 14 },
  heart: { width: 52, height: 52, borderRadius: 26, backgroundColor: colors.redSoft, alignItems: 'center', justifyContent: 'center' },
  heartText: { fontSize: 26, color: colors.red, marginTop: 2 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  name: { fontSize: 19, fontWeight: '800', color: colors.ink },
  muted: { fontSize: 14, color: colors.muted },
  section: { fontSize: 16, fontWeight: '800', color: colors.ink, marginTop: 4 },
  label: { fontSize: 13, fontWeight: '800', color: colors.inkSoft },
  codeLine: { fontSize: 15, fontWeight: '800', color: colors.teal, letterSpacing: 1 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  joinedPill: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999 },
  joinedPillOn: { backgroundColor: colors.greenSoft },
  joinedPillOff: { backgroundColor: colors.amberSoft },
  joined: { fontSize: 11.5, fontWeight: '800' },
});
