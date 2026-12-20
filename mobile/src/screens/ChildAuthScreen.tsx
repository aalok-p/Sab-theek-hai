import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { previewMode, signInChild } from '../api';
import { googleConfigured, useGoogleIdTokenRequest } from '../googleAuth';
import { Card, ErrorText, Eyebrow, Screen, Subtitle } from '../components/ui';
import type { ChildSession } from '../storage';
import { colors } from '../theme';

type Props = {
  onBack: () => void;
  onSignedIn: (session: ChildSession, needsProfile: boolean) => void;
};

type AuthViewProps = {
  children?: ReactNode;
  onBack: () => void;
  onContinue?: () => void;
  busy?: boolean;
  disabled?: boolean;
  error?: string;
  notice?: string;
  setupHint?: boolean;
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
  notice,
  setupHint,
}: AuthViewProps) {
  return (
    <Screen>
      <Pressable onPress={onBack} style={styles.back} hitSlop={12}>
        <Text style={styles.backText}>‹ Back</Text>
      </Pressable>

      <View style={styles.hero}>
        <View style={styles.mark}>
          <Text style={styles.markText}>स</Text>
        </View>
        <Eyebrow>For children & caregivers</Eyebrow>
        <Text style={styles.title}>Your family, safe with your Google account.</Text>
        <Subtitle>
          Sign in to set up your parents or open your dashboard again on a new phone.
        </Subtitle>
      </View>

      <Card>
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
                <Text style={styles.googleText}>Continue with Google</Text>
              </>
            )}
          </Pressable>
        ) : (
          <View style={styles.setupBox}>
            <Text style={styles.setupTitle}>One setup step before Google sign-in</Text>
            <Text style={styles.setupText}>
              Add your Google OAuth client ID to mobile/.env, then rebuild the app.
            </Text>
            <Text style={styles.code}>EXPO_PUBLIC_GOOGLE_ANDROID_CLIENT_ID</Text>
            <Text style={styles.setupText}>
              Set the server GoogleClientIds parameter to the same client ID.
            </Text>
          </View>
        )}
        {notice ? <Text style={styles.notice}>{notice}</Text> : null}
        {setupHint ? (
          <Text style={styles.setupText}>
            Use a development or release build for real Google sign-in. Preview mode works in Expo Go.
          </Text>
        ) : null}
        <ErrorText>{error}</ErrorText>
        <View style={styles.divider} />
        <Text style={styles.small}>
          Parents don't need Google. They join with an invite code.
        </Text>
      </Card>

      <View style={styles.points}>
        <View style={styles.point}>
          <View style={[styles.dot, { backgroundColor: colors.teal }]} />
          <Text style={styles.pointText}>Restore your parents, reminders and chats on any phone</Text>
        </View>
        <View style={styles.point}>
          <View style={[styles.dot, { backgroundColor: colors.amber }]} />
          <Text style={styles.pointText}>No passwords to remember or reset</Text>
        </View>
        <View style={styles.point}>
          <View style={[styles.dot, { backgroundColor: colors.green }]} />
          <Text style={styles.pointText}>Your Google password is never shared with the app</Text>
        </View>
      </View>

      <Text style={styles.footnote}>
        We use Google only to confirm it is you. Your family's health summaries are kept in your dashboard.
      </Text>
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

  return (
    <AuthView
      onBack={onBack}
      onContinue={continueWithGoogle}
      busy={busy}
      error={error}
      notice="Preview mode: Google sign-in is simulated, so no Google account is needed."
    />
  );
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
        setError('Google sign-in did not return an ID token. Check the OAuth client configuration.');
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
      setError(
        response.error?.message ||
          response.params?.error_description ||
          'Google sign-in could not be completed.',
      );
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

  return (
    <AuthView
      onBack={onBack}
      onContinue={start}
      busy={busy}
      disabled={!request}
      error={error}
      setupHint={!previewMode}
    />
  );
}

export function ChildAuthScreen(props: Props) {
  if (previewMode) return <PreviewAuth {...props} />;
  if (!googleConfigured) return <AuthView {...props} setupHint />;
  return <LiveGoogleAuth {...props} />;
}

const styles = StyleSheet.create({
  back: { alignSelf: 'flex-start', paddingVertical: 4, paddingRight: 12 },
  backText: { fontSize: 15, fontWeight: '800', color: colors.teal, letterSpacing: 0.2 },
  hero: { gap: 10, marginTop: 2 },
  mark: {
    width: 56,
    height: 56,
    borderRadius: 19,
    backgroundColor: colors.teal,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 4,
    shadowColor: colors.tealDark,
    shadowOpacity: 0.2,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 6 },
    elevation: 4,
  },
  markText: { color: '#fff', fontSize: 29, fontWeight: '900' },
  title: { fontSize: 34, fontWeight: '900', color: colors.ink, letterSpacing: -0.9, lineHeight: 40 },
  googleButton: {
    minHeight: 56,
    borderRadius: 18,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.white,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 12,
    paddingHorizontal: 18,
    marginBottom: 4,
    shadowColor: '#6B5B45',
    shadowOpacity: 0.08,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 1,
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
  googleText: { fontSize: 17, fontWeight: '800', color: colors.ink },
  notice: {
    fontSize: 13,
    fontWeight: '700',
    color: colors.tealDark,
    backgroundColor: colors.tealSoft,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 9,
    lineHeight: 19,
    overflow: 'hidden',
  },
  setupBox: {
    backgroundColor: colors.amberSoft,
    borderRadius: 14,
    padding: 14,
    gap: 7,
    borderWidth: 1,
    borderColor: '#F2D29A',
  },
  setupTitle: { fontSize: 15, fontWeight: '800', color: colors.ink },
  setupText: { fontSize: 13.5, color: colors.inkSoft, lineHeight: 20 },
  code: {
    fontSize: 12.5,
    fontWeight: '800',
    color: colors.amber,
    backgroundColor: colors.white,
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 7,
    overflow: 'hidden',
  },
  divider: { height: 1, backgroundColor: colors.border, marginVertical: 2 },
  small: { fontSize: 13.5, color: colors.muted, lineHeight: 20 },
  points: { gap: 11, marginTop: 2 },
  point: { flexDirection: 'row', alignItems: 'center', gap: 11 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  pointText: { flex: 1, fontSize: 14.5, fontWeight: '600', color: colors.inkSoft, lineHeight: 21 },
  footnote: { fontSize: 12.5, color: colors.muted, lineHeight: 19, textAlign: 'center', marginTop: 4 },
  pressed: { opacity: 0.86, transform: [{ scale: 0.99 }] },
  disabled: { opacity: 0.55 },
});
