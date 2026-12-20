import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Screen } from '../components/ui';
import { colors } from '../theme';

export function WelcomeScreen({ onChild, onParent }: { onChild: () => void; onParent: () => void }) {
  return (
    <Screen scroll={false}>
      <View style={styles.hero}>
        <View style={styles.heart}>
          <Text style={styles.heartText}>♥</Text>
        </View>
        <Text style={styles.title}>Hushiee</Text>
        <Text style={styles.tagline}>Care for the ones you love.</Text>
      </View>

      <View style={styles.actions}>
        <Pressable onPress={onParent} style={({ pressed }) => [styles.button, styles.primary, pressed && styles.pressed]}>
          <Text style={[styles.buttonText, styles.primaryText]}>Sign in as Parent</Text>
        </Pressable>
        <Pressable onPress={onChild} style={({ pressed }) => [styles.button, styles.secondary, pressed && styles.pressed]}>
          <Text style={[styles.buttonText, styles.secondaryText]}>Sign in as Child</Text>
        </Pressable>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  hero: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 8, paddingBottom: 20 },
  heart: {
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: colors.redSoft,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 12,
    shadowColor: colors.red,
    shadowOpacity: 0.15,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 6 },
    elevation: 3,
  },
  heartText: { fontSize: 46, color: colors.red, marginTop: 2 },
  title: { fontSize: 40, fontWeight: '900', color: colors.ink, letterSpacing: -1 },
  tagline: { fontSize: 17, color: colors.muted, fontWeight: '600' },
  actions: { gap: 12, paddingBottom: 24 },
  button: {
    minHeight: 60,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 20,
  },
  primary: { backgroundColor: colors.teal },
  secondary: { backgroundColor: colors.white, borderWidth: 1.5, borderColor: colors.teal },
  pressed: { opacity: 0.86, transform: [{ scale: 0.99 }] },
  buttonText: { fontSize: 19, fontWeight: '800' },
  primaryText: { color: '#fff' },
  secondaryText: { color: colors.teal },
});
