import { useEffect, useState } from 'react';
import {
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
import { Button, Card, Chip, ErrorText } from '../components/ui';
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

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'left', 'right']}>
      <KeyboardAvoidingView style={styles.safe} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView
          contentContainerStyle={styles.content}
          keyboardShouldPersistTaps="handled"
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => load(true)} />}
        >
          <View style={styles.header}>
            <Text style={styles.title}>Namaste, {parent.call}</Text>
            <Pressable onPress={onLogout} style={styles.linkButton}>
              <Text style={styles.linkText}>Switch profile</Text>
            </Pressable>
          </View>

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

          <Card tone={today.highlight ? 'red' : 'plain'}>
            <Text style={styles.cardTitle}>Today for you</Text>
            <Text style={styles.morning}>{today.morning_message || 'Good morning. How are you feeling today?'}</Text>
            {today.weather?.temp_c !== undefined && today.weather?.temp_c !== null ? (
              <Text style={styles.muted}>
                {parent.city || 'Your city'}: {today.weather.temp_c} C, {today.weather.summary || 'clear'}
              </Text>
            ) : null}
            {today.summary ? (
              <Text style={[styles.summary, today.highlight && styles.redText]}>{today.summary}</Text>
            ) : null}
            {today.highlight ? (
              <Text style={styles.redText}>This update was marked urgent. Please call your family.</Text>
            ) : null}
          </Card>

          <Card>
            <Text style={styles.cardTitle}>Your reminders</Text>
            {reminders.length === 0 ? (
              <Text style={styles.muted}>No reminders yet.</Text>
            ) : (
              reminders.map((item: any) => (
                <Pressable
                  key={item.id}
                  onPress={() => toggleReminder(item.id, !item.done)}
                  style={[styles.reminder, item.done && styles.reminderDone]}
                >
                  <View style={[styles.check, item.done && styles.checkDone]}>
                    <Text style={styles.checkText}>{item.done ? '✓' : ''}</Text>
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

          <Button
            title={emergencyBusy ? 'Sending emergency alert...' : `Emergency - call ${primaryContact?.name || 'family'}`}
            onPress={emergency}
            variant="danger"
            loading={emergencyBusy}
          />

          <Card>
            <Text style={styles.cardTitle}>Talk to your family assistant</Text>
            <Text style={styles.muted}>
              Tell us how you are doing. Send a voice note or type. We share a short summary with your family, not your voice.
            </Text>
            {messages.map((message: any) => (
              <View
                key={message.id}
                style={[
                  styles.bubble,
                  message.role === 'parent' ? styles.parentBubble : styles.agentBubble,
                  message.level === 'red' && styles.redBubble,
                ]}
              >
                {message.kind === 'emergency' ? <Text style={styles.redText}>Emergency alert</Text> : null}
                <Text style={message.role === 'parent' ? styles.parentText : styles.agentText}>
                  {message.text}
                </Text>
              </View>
            ))}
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
              placeholderTextColor="#8a94a0"
              editable={!sending}
            />
            <Pressable onPress={sendText} disabled={sending || !text.trim()} style={[styles.send, (sending || !text.trim()) && styles.disabled]}>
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
  loading: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 10, backgroundColor: colors.background },
  content: { padding: 18, gap: 14, paddingBottom: 30 },
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  title: { fontSize: 28, fontWeight: '900', color: colors.ink, flex: 1 },
  linkButton: { paddingVertical: 8, paddingHorizontal: 10 },
  linkText: { color: colors.teal, fontWeight: '700', fontSize: 14 },
  languageRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  cardTitle: { fontSize: 18, fontWeight: '800', color: colors.ink },
  morning: { fontSize: 20, lineHeight: 28, color: colors.ink },
  summary: { fontSize: 18, lineHeight: 25, color: colors.ink, fontWeight: '600' },
  muted: { fontSize: 15, color: colors.muted, lineHeight: 21 },
  redText: { color: colors.red, fontWeight: '800' },
  reminder: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10, borderTopWidth: 1, borderTopColor: colors.border },
  reminderDone: { opacity: 0.65 },
  check: { width: 32, height: 32, borderRadius: 8, borderWidth: 2, borderColor: colors.teal, alignItems: 'center', justifyContent: 'center', backgroundColor: '#fff' },
  checkDone: { backgroundColor: colors.teal },
  checkText: { color: '#fff', fontWeight: '900', fontSize: 18 },
  grow: { flex: 1 },
  reminderLabel: { fontSize: 18, fontWeight: '700', color: colors.ink },
  doneText: { textDecorationLine: 'line-through' },
  tapText: { fontSize: 12, fontWeight: '700', color: colors.teal },
  bubble: { marginTop: 8, borderRadius: 14, paddingHorizontal: 12, paddingVertical: 9, borderWidth: 1, borderColor: colors.border, maxWidth: '90%' },
  parentBubble: { alignSelf: 'flex-end', backgroundColor: colors.teal, borderColor: colors.teal },
  agentBubble: { alignSelf: 'flex-start', backgroundColor: '#fff' },
  redBubble: { backgroundColor: colors.redSoft, borderColor: colors.red },
  parentText: { color: '#fff', fontSize: 16, lineHeight: 22 },
  agentText: { color: colors.ink, fontSize: 16, lineHeight: 22 },
  composer: { padding: 14, gap: 10, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: '#fff' },
  inputRow: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  input: { flex: 1, borderWidth: 1, borderColor: colors.border, borderRadius: 14, paddingHorizontal: 12, paddingVertical: 11, fontSize: 16, color: colors.ink, backgroundColor: '#fff' },
  send: { backgroundColor: colors.teal, borderRadius: 14, paddingHorizontal: 16, paddingVertical: 13 },
  sendText: { color: '#fff', fontSize: 16, fontWeight: '800' },
  disabled: { opacity: 0.5 },
});
