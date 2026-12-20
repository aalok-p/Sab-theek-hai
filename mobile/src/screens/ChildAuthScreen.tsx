import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { previewMode, signInChild } from '../api';
import { googleConfigured, useGoogleIdTokenRequest } from '../googleAuth';
import { ErrorText, Screen } from '../components/ui';
import type { ChildSession } from '../storage';
import { colors } from '../theme';

type Props = {
  onBack: () => void;
  onSignedIn: (session: ChildSession, needsProfile: boolean) => void;
};

function sessionFromAuth(data: any): ChildSession {
  return {
    role: 'child',
    familyId: data.family_id,
    token: data.child_token,
    name: data.child?.name || 'Child',
    phone: data.child?.phone || '',
    email: data.child?.email || '',
  };
}

function AuthView({
  onBack,
  onContinue,
  busy,
  disabled,
  error,
}: {
  onBack: () => void;
  onContinue?: () => void;
  busy?: boolean;
  disabled?: boolean;
  error?: string;
}) {
  return (
    <Screen scroll={false}>
      <Pressable onPress={onBack} style={styles.back} hitSlop={12}>
        <Text style={styles.backText}>‹ Back</Text>
      </Pressable>

      <View style={styles.hero}>
        <View style={styles.heart}>
          <Text style={styles.heartText}>♥</Text>
        </View>
        <Text style={styles.title}>Sign in as Child</Text>
        <ErrorText>{error}</ErrorText>
      </View>

      <View style={styles.actions}>
        {onContinue ? (
          <Pressable
            onPress={onContinue}
            disabled={busy || disabled}
            style={({ pressed }) => [
              styles.googleButton,
              (busy || disabled) && styles.disabled,
              pressed && styles.pressed,
            ]}
          >
            {busy ? (
              <ActivityIndicator color={colors.ink} />
            ) : (
              <>
                <View style={styles.gBadge}>
                  <Text style={styles.gText}>G</Text>
                </View>
                <Text style={styles.googleText}>Sign in with Google</Text>
              </>
            )}
          </Pressable>
        ) : (
          <Text style={styles.setupText}>Google sign-in is not set up on this build.</Text>
        )}
      </View>
    </Screen>
  );
}

function PreviewAuth({ onBack, onSignedIn }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function continueWithGoogle() {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      const data = await signInChild('preview-google-id-token');
      onSignedIn(sessionFromAuth(data), Boolean(data.needs_profile));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not sign in.');
      setBusy(false);
    }
  }

  return <AuthView onBack={onBack} onContinue={continueWithGoogle} busy={busy} error={error} />;
}

function LiveGoogleAuth({ onBack, onSignedIn }: Props) {
  const [request, response, promptAsync] = useGoogleIdTokenRequest();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const handled = useRef<unknown>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (!response || handled.current === response) return;
    if (response.type === 'success') {
      const idToken = response.params?.id_token || response.authentication?.idToken || '';
      if (!idToken) {
        if (response.params?.code && !response.authentication) return;
        handled.current = response;
        setError('Google sign-in did not return an ID token.');
        setBusy(false);
        return;
      }
      handled.current = response;
      setBusy(true);
      setError('');
      (async () => {
        try {
          const data = await signInChild(idToken);
          if (mounted.current) onSignedIn(sessionFromAuth(data), Boolean(data.needs_profile));
        } catch (err) {
          if (!mounted.current) return;
          setError(err instanceof Error ? err.message : 'Could not sign in with Google.');
          setBusy(false);
        }
      })();
      return;
    }
    if (response.type === 'error') {
      handled.current = response;
      setError(response.error?.message || response.params?.error_description || 'Google sign-in failed.');
      setBusy(false);
      return;
    }
    if (response.type === 'cancel' || response.type === 'dismiss') {
      handled.current = response;
      setBusy(false);
    }
  }, [response]);

  async function start() {
    if (busy || !request) return;
    setError('');
    handled.current = null;
    setBusy(true);
    try {
      const result = await promptAsync();
      if (result.type === 'cancel' || result.type === 'dismiss') {
        setBusy(false);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not open Google sign-in.');
      setBusy(false);
    }
  }

  return <AuthView onBack={onBack} onContinue={start} busy={busy} disabled={!request} error={error} />;
}

export function ChildAuthScreen(props: Props) {
  if (previewMode) return <PreviewAuth {...props} />;
  if (!googleConfigured) return <AuthView onBack={props.onBack} />;
  return <LiveGoogleAuth {...props} />;
}

const styles = StyleSheet.create({
  back: { alignSelf: 'flex-start', paddingVertical: 4, paddingRight: 12 },
  backText: { fontSize: 16, fontWeight: '800', color: colors.teal },
  hero: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 14, paddingBottom: 20 },
  heart: {
    width: 84,
    height: 84,
    borderRadius: 42,
    backgroundColor: colors.redSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  heartText: { fontSize: 40, color: colors.red, marginTop: 2 },
  title: { fontSize: 28, fontWeight: '900', color: colors.ink },
  actions: { paddingBottom: 24 },
  googleButton: {
    minHeight: 58,
    borderRadius: 20,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.white,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 12,
    paddingHorizontal: 18,
  },
  gBadge: {
    width: 30,
    height: 30,
    borderRadius: 10,
    backgroundColor: colors.tealSoft,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: '#C6E4DC',
  },
  gText: { fontSize: 16, fontWeight: '900', color: colors.tealDark },
  googleText: { fontSize: 18, fontWeight: '800', color: colors.ink },
  setupText: { fontSize: 15, color: colors.muted, textAlign: 'center' },
  pressed: { opacity: 0.86, transform: [{ scale: 0.99 }] },
  disabled: { opacity: 0.55 },
});
