import { Pressable, StyleSheet, Text, View } from 'react-native';
import { previewMode } from '../api';
import { Screen, Subtitle } from '../components/ui';
import { colors } from '../theme';

export function WelcomeScreen({ onChild, onParent }: { onChild: () => void; onParent: () => void }) {
  return (
    <Screen>
      <View style={styles.hero}>
        <View style={styles.mark}>
          <Text style={styles.markText}>स</Text>
        </View>
        <Text style={styles.kicker}>FAMILY CARE COMPANION</Text>
        <Text style={styles.title}>Sab Theek Hai</Text>
        <Subtitle>Hear how your parents are really doing, even when they say “sab theek hai”.</Subtitle>
        {previewMode ? <Text style={styles.preview}>Preview mode · sample data on this device</Text> : null}
      </View>

      <View style={styles.features}>
        <View style={styles.feature}>
          <View style={[styles.dot, { backgroundColor: colors.teal }]} />
          <Text style={styles.featureText}>Daily morning check-in in their language</Text>
        </View>
        <View style={styles.feature}>
          <View style={[styles.dot, { backgroundColor: colors.amber }]} />
          <Text style={styles.featureText}>Simple summaries, never raw audio</Text>
        </View>
        <View style={styles.feature}>
          <View style={[styles.dot, { backgroundColor: colors.red }]} />
          <Text style={styles.featureText}>Red flags and emergencies reach you fast</Text>
        </View>
      </View>

      <View style={styles.actions}>
        <Text style={styles.section}>How would you like to continue?</Text>
        <Pressable onPress={onChild} style={({ pressed }) => [styles.roleCard, styles.childCard, pressed && styles.pressed]}>
          <View style={[styles.roleIcon, { backgroundColor: colors.tealSoft }]}>
            <Text style={[styles.roleIconText, { color: colors.tealDark }]}>C</Text>
          </View>
          <View style={styles.roleBody}>
            <Text style={styles.roleTitle}>I am a child or caregiver</Text>
            <Text style={styles.roleSub}>Sign in with Google to set up and manage your family</Text>
          </View>
          <Text style={styles.arrow}>›</Text>
        </Pressable>
        <Pressable onPress={onParent} style={({ pressed }) => [styles.roleCard, pressed && styles.pressed]}>
          <View style={[styles.roleIcon, { backgroundColor: colors.amberSoft }]}>
            <Text style={[styles.roleIconText, { color: colors.amber }]}>P</Text>
          </View>
          <View style={styles.roleBody}>
            <Text style={styles.roleTitle}>I am a parent</Text>
            <Text style={styles.roleSub}>Join your family with an invite code</Text>
          </View>
          <Text style={styles.arrow}>›</Text>
        </Pressable>
      </View>

      <Text style={styles.footnote}>A family communication tool, not a medical device.</Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { paddingTop: 28, gap: 10 },
  mark: {
    width: 58,
    height: 58,
    borderRadius: 20,
    backgroundColor: colors.teal,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 10,
    shadowColor: colors.tealDark,
    shadowOpacity: 0.2,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 6 },
    elevation: 4,
  },
  markText: { color: '#fff', fontSize: 30, fontWeight: '900' },
  kicker: { fontSize: 12, fontWeight: '800', color: colors.teal, letterSpacing: 1.6 },
  title: { fontSize: 42, fontWeight: '900', color: colors.ink, letterSpacing: -1.2 },
  preview: {
    alignSelf: 'flex-start',
    fontSize: 12,
    fontWeight: '800',
    color: colors.tealDark,
    backgroundColor: colors.tealSoft,
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 999,
    overflow: 'hidden',
    marginTop: 4,
  },
  features: { gap: 10, marginTop: 8 },
  feature: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  featureText: { fontSize: 14.5, color: colors.inkSoft, fontWeight: '600', flex: 1 },
  actions: { gap: 12, marginTop: 12 },
  section: { fontSize: 13, fontWeight: '800', color: colors.muted, letterSpacing: 0.4 },
  roleCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    backgroundColor: colors.card,
    borderRadius: 22,
    padding: 16,
    borderWidth: 1,
    borderColor: colors.border,
    shadowColor: '#6B5B45',
    shadowOpacity: 0.08,
    shadowRadius: 14,
    shadowOffset: { width: 0, height: 6 },
    elevation: 2,
  },
  childCard: { borderColor: '#C6E4DC' },
  pressed: { opacity: 0.86, transform: [{ scale: 0.99 }] },
  roleIcon: { width: 48, height: 48, borderRadius: 16, alignItems: 'center', justifyContent: 'center' },
  roleIconText: { fontSize: 20, fontWeight: '900' },
  roleBody: { flex: 1, gap: 3 },
  roleTitle: { fontSize: 17, fontWeight: '800', color: colors.ink },
  roleSub: { fontSize: 14, color: colors.muted, lineHeight: 20 },
  arrow: { fontSize: 26, color: colors.muted, fontWeight: '300' },
  footnote: { fontSize: 12.5, color: colors.muted, textAlign: 'center', marginTop: 14 },
});
