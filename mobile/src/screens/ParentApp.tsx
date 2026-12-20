import { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  KeyboardAvoidingView,
  Linking,
  Platform,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import {
  parentDashboard,
  parentEmergency,
  postParentChat,
  setReminderDone,
  updateParentProfile,
} from '../api';
import { VoiceButton } from '../components/VoiceButton';
import { Avatar, Button, Card, Chip, ErrorText, Eyebrow } from '../components/ui';
import type { ParentSession } from '../storage';
import { colors, languages } from '../theme';

type Props = {
  session: ParentSession;
  onLogout: () => void;
};

export function ParentApp({ session, onLogout }: Props) {
  const [dashboard, setDashboard] = useState<any>(null);
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [sending, setSending] = useState(false);
  const [languageBusy, setLanguageBusy] = useState(false);
  const [emergencyBusy, setEmergencyBusy] = useState(false);
  const [error, setError] = useState('');

  async function load(showSpinner = false) {
    if (showSpinner) setRefreshing(true);
    setError('');
    try {
      const data = await parentDashboard(session);
      setDashboard(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load dashboard.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function changeLanguage(language: string) {
    if (languageBusy || dashboard?.parent?.language === language) return;
    setLanguageBusy(true);
    setError('');
    try {
      await updateParentProfile(session, { language });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not change language.');
    } finally {
      setLanguageBusy(false);
    }
  }

  async function sendText() {
    const value = text.trim();
    if (!value || sending) return;
    setSending(true);
    setText('');
    setError('');
    try {
      await postParentChat(session, { text: value });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send message.');
    } finally {
      setSending(false);
    }
  }

  async function sendAudio(base64: string) {
    if (sending) return;
    setSending(true);
    setError('');
    try {
      await postParentChat(session, { audio_base64: base64, media_type: 'audio/m4a' });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send voice note.');
    } finally {
      setSending(false);
    }
  }

  async function toggleReminder(reminderId: string, done: boolean) {
    setError('');
    try {
      await setReminderDone(session, reminderId, done);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update reminder.');
    }
  }

  async function emergency() {
    if (emergencyBusy) return;
    setEmergencyBusy(true);
    setError('');
    try {
      const result = await parentEmergency(session);
      if (result.call_number) {
        await Linking.openURL(`tel:${result.call_number}`);
      } else {
        Alert.alert('Emergency alert sent', 'No family phone number is saved. Call 112 or 108 if urgent.');
      }
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send emergency alert.');
    } finally {
      setEmergencyBusy(false);
    }
  }

  if (loading || !dashboard) {
    return (
      <SafeAreaView style={styles.loading}>
        <ActivityIndicator color={colors.teal} size="large" />
        <Text style={styles.muted}>Loading your dashboard...</Text>
        <ErrorText>{error}</ErrorText>
      </SafeAreaView>
    );
  }

  const parent = dashboard.parent;
  const today = dashboard.today || {};
  const reminders = dashboard.reminders || [];
  const messages = dashboard.messages || [];
  const primaryContact = dashboard.emergency_contacts?.[0];
  const doneCount = reminders.filter((item: any) => item.done).length;

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'left', 'right']}>
      <KeyboardAvoidingView style={styles.safe} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => load(true)} tintColor={colors.teal} />}
        >
          <View style={styles.header}>
            <Avatar label={parent.call} size={50} />
            <View style={styles.grow}>
              <Eyebrow>Parent dashboard</Eyebrow>
              <Text style={styles.title}>Namaste, {parent.call}</Text>
            </View>
            <Pressable onPress={onLogout} style={styles.linkButton}>
              <Text style={styles.linkText}>Switch</Text>
            </Pressable>
          </View>

          <View style={styles.languageBlock}>
            <Text style={styles.languageLabel}>Assistant language</Text>
            <View style={styles.languageRow}>
              {languages.map((item) => (
                <Chip
                  key={item.code}
                  label={item.label}
                  selected={parent.language === item.code}
                  onPress={() => changeLanguage(item.code)}
                />
              ))}
            </View>
          </View>

          <Card tone={today.highlight ? 'red' : 'plain'}>
            <View style={styles.cardHead}>
              <Text style={styles.cardTitle}>Today for you</Text>
              {today.weather?.temp_c !== undefined && today.weather?.temp_c !== null ? (
                <View style={styles.weatherPill}>
                  <Text style={styles.weatherText}>{today.weather.temp_c}°C</Text>
                </View>
              ) : null}
            </View>
            <Text style={styles.morning}>{today.morning_message || 'Good morning. How are you feeling today?'}</Text>
            {today.weather?.temp_c !== undefined && today.weather?.temp_c !== null ? (
              <Text style={styles.weatherLine}>
                {parent.city || 'Your city'} · {today.weather.summary || 'clear'} morning
              </Text>
            ) : null}
            {today.summary ? (
              <>
                <View style={styles.divider} />
                <Text style={styles.summaryLabel}>SHARED WITH YOUR FAMILY</Text>
                <Text style={[styles.summary, today.highlight && styles.redText]}>{today.summary}</Text>
              </>
            ) : null}
            {today.highlight ? (
              <Text style={[styles.redText, styles.urgentNote]}>
                This update was marked urgent. Please call your family now.
              </Text>
            ) : null}
          </Card>

          <Card>
            <View style={styles.cardHead}>
              <Text style={styles.cardTitle}>Your reminders</Text>
              {reminders.length > 0 ? (
                <Text style={styles.progress}>{doneCount}/{reminders.length} done</Text>
              ) : null}
            </View>
            {reminders.length === 0 ? (
              <Text style={styles.muted}>No reminders yet.</Text>
            ) : (
              reminders.map((item: any, index: number) => (
                <Pressable
                  key={item.id}
                  onPress={() => toggleReminder(item.id, !item.done)}
                  style={[
                    styles.reminder,
                    index === 0 && styles.reminderFirst,
                    item.done && styles.reminderDone,
                  ]}
                >
                  <View style={[styles.check, item.done && styles.checkDone]}>
                    {item.done ? <Text style={styles.checkMark}>✓</Text> : null}
                  </View>
                  <View style={styles.grow}>
                    <Text style={[styles.reminderLabel, item.done && styles.doneText]}>
                      {item.label || 'Medicine reminder'}
                    </Text>
                    <Text style={styles.muted}>
                      {item.time} · {item.days}
                    </Text>
                  </View>
                  <Text style={styles.tapText}>{item.done ? 'Done' : 'Mark done'}</Text>
                </Pressable>
              ))
            )}
          </Card>

          <Card tone="red">
            <Text style={styles.cardTitle}>Need help right now?</Text>
            <Text style={styles.muted}>
              This alerts {primaryContact?.name || 'your family'} on their dashboard and opens the phone dialer.
            </Text>
            <Button
              title={emergencyBusy ? 'Sending emergency alert...' : `Emergency · call ${primaryContact?.name || 'family'}`}
              onPress={emergency}
              variant="danger"
              loading={emergencyBusy}
            />
          </Card>

          <Card>
            <Text style={styles.cardTitle}>Talk to your family assistant</Text>
            <Text style={styles.muted}>
              Tell us how you are doing by typing or sending a voice note. Your family gets a short summary, not your voice.
            </Text>
            {messages.length === 0 ? (
              <Text style={styles.muted}>Your morning check-in will appear here.</Text>
            ) : (
              <View style={styles.messages}>
                {messages.map((message: any) => (
                  <View
                    key={message.id}
                    style={[
                      styles.bubble,
                      message.role === 'parent' ? styles.parentBubble : styles.agentBubble,
                      message.level === 'red' && styles.redBubble,
                    ]}
                  >
                    {message.kind === 'emergency' ? <Text style={styles.emergencyTag}>EMERGENCY ALERT</Text> : null}
                    <Text style={message.role === 'parent' ? styles.parentText : styles.agentText}>
                      {message.text}
                    </Text>
                  </View>
                ))}
              </View>
            )}
          </Card>

          <ErrorText>{error}</ErrorText>
        </ScrollView>

        <View style={styles.composer}>
          <View style={styles.inputRow}>
            <TextInput
              style={styles.input}
              value={text}
              onChangeText={setText}
              placeholder="Type how you are feeling..."
              placeholderTextColor="#98A29C"
              editable={!sending}
            />
            <Pressable
              onPress={sendText}
              disabled={sending || !text.trim()}
              style={[styles.send, (sending || !text.trim()) && styles.disabled]}
            >
              <Text style={styles.sendText}>Send</Text>
            </Pressable>
          </View>
          <VoiceButton onAudio={sendAudio} disabled={sending} label="Tap to tell us about your day" />
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  loading: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, backgroundColor: colors.background },
  content: { padding: 20, gap: 16, paddingBottom: 30 },
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  title: { fontSize: 25, fontWeight: '900', color: colors.ink, letterSpacing: -0.4, marginTop: 2 },
  linkButton: { paddingVertical: 8, paddingHorizontal: 12, borderRadius: 999, backgroundColor: colors.white, borderWidth: 1, borderColor: colors.border },
  linkText: { color: colors.teal, fontWeight: '800', fontSize: 13 },
  languageBlock: { gap: 8 },
  languageLabel: { fontSize: 12, fontWeight: '800', color: colors.muted, letterSpacing: 0.4, textTransform: 'uppercase' },
  languageRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  cardHead: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  cardTitle: { fontSize: 18, fontWeight: '800', color: colors.ink, flex: 1 },
  weatherPill: { backgroundColor: colors.tealSoft, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4 },
  weatherText: { fontSize: 13, fontWeight: '800', color: colors.tealDark },
  morning: { fontSize: 19, lineHeight: 27, color: colors.ink, fontWeight: '600' },
  weatherLine: { fontSize: 13.5, color: colors.muted },
  divider: { height: 1, backgroundColor: colors.border, marginVertical: 4 },
  summaryLabel: { fontSize: 10.5, fontWeight: '900', color: colors.muted, letterSpacing: 0.9 },
  summary: { fontSize: 17, lineHeight: 24, color: colors.ink, fontWeight: '700' },
  progress: { fontSize: 12, fontWeight: '800', color: colors.teal, backgroundColor: colors.tealSoft, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, overflow: 'hidden' },
  muted: { fontSize: 14, color: colors.muted, lineHeight: 20.5 },
  redText: { color: colors.red, fontWeight: '800' },
  urgentNote: { fontSize: 14.5, lineHeight: 21 },
  reminder: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 12, borderTopWidth: 1, borderTopColor: colors.border },
  reminderFirst: { borderTopWidth: 0 },
  reminderDone: { opacity: 0.62 },
  check: { width: 30, height: 30, borderRadius: 10, borderWidth: 2, borderColor: colors.teal, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.white },
  checkDone: { backgroundColor: colors.teal, borderColor: colors.teal },
  checkMark: { color: '#fff', fontWeight: '900', fontSize: 17 },
  reminderLabel: { fontSize: 16.5, fontWeight: '700', color: colors.ink, lineHeight: 22 },
  doneText: { textDecorationLine: 'line-through' },
  tapText: { fontSize: 11.5, fontWeight: '800', color: colors.teal },
  messages: { gap: 8, marginTop: 4 },
  bubble: { borderRadius: 16, paddingHorizontal: 14, paddingVertical: 10, borderWidth: 1, borderColor: colors.border, maxWidth: '90%' },
  parentBubble: { alignSelf: 'flex-end', backgroundColor: colors.teal, borderColor: colors.teal },
  agentBubble: { alignSelf: 'flex-start', backgroundColor: colors.surface },
  redBubble: { backgroundColor: colors.redSoft, borderColor: '#F2B8B3' },
  parentText: { color: '#fff', fontSize: 15.5, lineHeight: 22 },
  agentText: { color: colors.ink, fontSize: 15.5, lineHeight: 22 },
  emergencyTag: { fontSize: 10.5, fontWeight: '900', color: colors.red, letterSpacing: 0.6, marginBottom: 4 },
  composer: { padding: 14, gap: 10, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.white },
  inputRow: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  input: { flex: 1, borderWidth: 1.5, borderColor: colors.border, borderRadius: 16, paddingHorizontal: 14, paddingVertical: 12, fontSize: 16, color: colors.ink, backgroundColor: colors.surface },
  send: { backgroundColor: colors.teal, borderRadius: 16, paddingHorizontal: 16, paddingVertical: 14 },
  sendText: { color: '#fff', fontSize: 15, fontWeight: '800' },
  disabled: { opacity: 0.45 },
});
