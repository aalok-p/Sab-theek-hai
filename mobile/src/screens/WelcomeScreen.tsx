import { StyleSheet, Text, View } from 'react-native';
import { previewMode } from '../api';
import { Button, Screen, Subtitle, Title } from '../components/ui';
import { colors } from '../theme';

export function WelcomeScreen({ onChild, onParent }: { onChild: () => void; onParent: () => void }) {
  return (
    <Screen scroll={false}>
      <View style={styles.hero}>
        <Text style={styles.brand}>Sab Theek Hai</Text>
        <Subtitle>Hear how your parents are really doing, even when they say "sab theek hai".</Subtitle>
        {previewMode ? <Text style={styles.preview}>Preview mode: sample data, no backend needed.</Text> : null}
      </View>
      <View style={styles.actions}>
        <Text style={styles.section}>Choose how you want to start</Text>
        <Button title="I am a child / caregiver" onPress={onChild} />
        <Button title="I am a parent" onPress={onParent} variant="secondary" />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { flex: 1, justifyContent: 'center', gap: 14 },
  brand: { fontSize: 40, fontWeight: '900', color: colors.teal },
  section: { fontSize: 17, fontWeight: '700', color: colors.ink, textAlign: 'center' },
  preview: { fontSize: 14, fontWeight: '700', color: colors.teal, backgroundColor: colors.tealSoft, padding: 10, borderRadius: 10, textAlign: 'center' },
  actions: { gap: 12, paddingBottom: 30 },
});
