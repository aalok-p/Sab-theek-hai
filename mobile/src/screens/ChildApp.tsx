import { StyleSheet, Text, View } from 'react-native';
import { Button, Screen, Subtitle, Title } from '../components/ui';
import type { ChildSession } from '../storage';

export function ChildApp({ session, onLogout }: { session: ChildSession; onLogout: () => void }) {
  return (
    <Screen>
      <Title>Hello {session.name}</Title>
      <Subtitle>Child dashboard is being prepared.</Subtitle>
      <View style={styles.spacer} />
      <Button title="Switch profile" onPress={onLogout} variant="secondary" />
    </Screen>
  );
}

const styles = StyleSheet.create({
  spacer: { height: 12 },
});
