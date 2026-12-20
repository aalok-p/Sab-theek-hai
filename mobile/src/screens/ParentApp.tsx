import { Button, Screen, Subtitle, Title } from '../components/ui';
import type { ParentSession } from '../storage';

export function ParentApp({ session, onLogout }: { session: ParentSession; onLogout: () => void }) {
  return (
    <Screen>
      <Title>Namaste {session.call}</Title>
      <Subtitle>Parent dashboard is being prepared.</Subtitle>
      <Button title="Switch profile" onPress={onLogout} variant="secondary" />
    </Screen>
  );
}
