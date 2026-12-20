import { useEffect, useState } from 'react';
import { ActivityIndicator, Linking, StyleSheet, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import type { ChildSession, ParentSession, Session } from './src/storage';
import { clearSession, loadSession, saveSession } from './src/storage';
import { ChildAuthScreen } from './src/screens/ChildAuthScreen';
import { ChildSetupScreen } from './src/screens/ChildSetupScreen';
import { ParentJoinScreen } from './src/screens/ParentJoinScreen';
import { WelcomeScreen } from './src/screens/WelcomeScreen';
import { ChildApp } from './src/screens/ChildApp';
import { ParentApp } from './src/screens/ParentApp';
import { colors } from './src/theme';

type Mode = 'welcome' | 'child-auth' | 'child-profile' | 'parent';

function inviteCodeFromUrl(url: string | null | undefined) {
  if (!url) return '';
  if (/oauthredirect|\+expo-auth-session/i.test(url)) return '';
  if (!/^[a-z][a-z0-9+.-]*:\/\/join(?:[/?#]|$)/i.test(url)) return '';
  const match = url.match(/[?&]code=([^&#]+)/i);
  return match ? decodeURIComponent(match[1]) : '';
}

export default function App() {
  const [ready, setReady] = useState(false);
  const [session, setSession] = useState<Session | null>(null);
  const [mode, setMode] = useState<Mode>('welcome');
  const [initialCode, setInitialCode] = useState('');
  const [pendingChild, setPendingChild] = useState<ChildSession | null>(null);

  useEffect(() => {
    (async () => {
      const stored = await loadSession();
      const url = await Linking.getInitialURL();
      const code = inviteCodeFromUrl(url);
      if (stored) {
        setSession(stored);
      } else if (code) {
        setInitialCode(code);
        setMode('parent');
      }
      setReady(true);
    })();
    const sub = Linking.addEventListener('url', ({ url }) => {
      const code = inviteCodeFromUrl(url);
      if (code) {
        setInitialCode(code);
        setMode('parent');
      }
    });
    return () => sub.remove();
  }, []);

  async function persist(next: Session) {
    setSession(next);
    await saveSession(next);
  }

  async function logout() {
    setSession(null);
    setPendingChild(null);
    await clearSession();
    setMode('welcome');
  }

  function handleChildSignedIn(next: ChildSession, needsProfile: boolean) {
    if (needsProfile) {
      setPendingChild(next);
      setMode('child-profile');
      return;
    }
    setPendingChild(null);
    persist(next);
  }

  if (!ready) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={colors.teal} size="large" />
      </View>
    );
  }

  let content;
  if (session?.role === 'child') {
    content = <ChildApp session={session as ChildSession} onLogout={logout} />;
  } else if (session?.role === 'parent') {
    content = <ParentApp session={session as ParentSession} onLogout={logout} />;
  } else if (mode === 'child-auth') {
    content = (
      <ChildAuthScreen
        onBack={() => setMode('welcome')}
        onSignedIn={handleChildSignedIn}
      />
    );
  } else if (mode === 'child-profile' && pendingChild) {
    content = (
      <ChildSetupScreen
        session={pendingChild}
        onBack={() => {
          setPendingChild(null);
          setMode('child-auth');
        }}
        onCreated={(next) => {
          setPendingChild(null);
          persist(next);
        }}
      />
    );
  } else if (mode === 'parent') {
    content = (
      <ParentJoinScreen
        initialCode={initialCode}
        onBack={() => {
          setInitialCode('');
          setMode('welcome');
        }}
        onJoined={(next) => persist(next)}
      />
    );
  } else {
    content = <WelcomeScreen onChild={() => setMode('child-auth')} onParent={() => setMode('parent')} />;
  }

  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      {content}
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.background },
});
