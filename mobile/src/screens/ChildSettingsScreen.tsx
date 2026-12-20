import { useState } from 'react';
import { Share, StyleSheet, Text, View } from 'react-native';
import { updateParent } from '../api';
import { Avatar, Button, Card, Chip, ErrorText, Eyebrow, Screen, Subtitle } from '../components/ui';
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
      <Eyebrow>Your account</Eyebrow>
      <Text style={styles.pageTitle}>Settings</Text>
      <ErrorText>{error}</ErrorText>

      <Card>
        <View style={styles.profileRow}>
          <Avatar label={session.name} size={56} />
          <View style={styles.grow}>
            <Text style={styles.name}>{session.name}</Text>
            <Text style={styles.muted}>{session.phone}</Text>
            <Text style={styles.muted}>Family ID: {session.familyId}</Text>
          </View>
        </View>
        <View style={styles.googleBox}>
          <View style={styles.gBadge}>
            <Text style={styles.gText}>G</Text>
          </View>
          <View style={styles.grow}>
            <Text style={styles.googleLabel}>Signed in with Google</Text>
            <Text style={styles.googleEmail}>{session.email || 'Google account linked'}</Text>
          </View>
        </View>
        <Text style={styles.muted}>
          Your parents and chats are saved to this Google account. Sign in on any phone to restore them.
        </Text>
      </Card>

      <Text style={styles.section}>Parents</Text>
      {(dashboard?.parents || []).map((parent: any) => (
        <Card key={parent.parent_id}>
          <View style={styles.row}>
            <Avatar label={parent.call} size={44} />
            <View style={styles.grow}>
              <Text style={styles.name}>{parent.call}</Text>
              <Text style={styles.muted}>
                {parent.name} · {parent.city || 'No city'}
              </Text>
            </View>
            <View style={[styles.joinedPill, parent.joined ? styles.joinedPillOn : styles.joinedPillOff]}>
              <Text style={[styles.joined, { color: parent.joined ? colors.green : colors.amber }]}>
                {parent.joined ? 'Joined' : 'Invite sent'}
              </Text>
            </View>
          </View>
          {parent.conditions?.length ? (
            <Text style={styles.muted}>Conditions: {parent.conditions.join(', ')}</Text>
          ) : null}
          <Text style={styles.codeLine}>Invite code · {parent.invite_code}</Text>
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
      <Button title="Sign out of this device" onPress={onLogout} variant="secondary" />
      <Subtitle>
        Signing out only clears this phone. Your family comes back when you sign in with Google again.
      </Subtitle>
    </Screen>
  );
}

const styles = StyleSheet.create({
  pageTitle: { fontSize: 32, fontWeight: '800', color: colors.ink, letterSpacing: -0.6 },
  profileRow: { flexDirection: 'row', alignItems: 'center', gap: 14 },
  googleBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: colors.tealSoft,
    borderRadius: 14,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderWidth: 1,
    borderColor: '#C6E4DC',
  },
  gBadge: {
    width: 32,
    height: 32,
    borderRadius: 10,
    backgroundColor: colors.white,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: '#C6E4DC',
  },
  gText: { fontSize: 16, fontWeight: '900', color: colors.tealDark },
  googleLabel: { fontSize: 11, fontWeight: '800', color: colors.tealDark, letterSpacing: 0.4, textTransform: 'uppercase' },
  googleEmail: { fontSize: 14.5, fontWeight: '700', color: colors.ink, marginTop: 1 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  name: { fontSize: 19, fontWeight: '800', color: colors.ink },
  muted: { fontSize: 14, color: colors.muted, lineHeight: 20 },
  section: { fontSize: 13, fontWeight: '800', color: colors.teal, letterSpacing: 0.5, textTransform: 'uppercase', marginTop: 4 },
  label: { fontSize: 13, fontWeight: '800', color: colors.inkSoft, marginTop: 4 },
  codeLine: { fontSize: 13, fontWeight: '700', color: colors.tealDark, letterSpacing: 0.4 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  joinedPill: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999 },
  joinedPillOn: { backgroundColor: colors.greenSoft },
  joinedPillOff: { backgroundColor: colors.amberSoft },
  joined: { fontSize: 11.5, fontWeight: '800' },
});
