import { useEffect, useRef, useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { getChildChat, postChildChat } from '../api';
import { VoiceButton } from '../components/VoiceButton';
import { ErrorText } from '../components/ui';
import type { ChildSession } from '../storage';
import { colors } from '../theme';

type Props = {
  session: ChildSession;
  parentId: string;
  parentCall: string;
  parents: any[];
  onSelectParent: (id: string) => void;
  onChanged: () => void;
};

export function ChildRemindScreen({
  session,
  parentId,
  parentCall,
  parents,
  onSelectParent,
  onChanged,
}: Props) {
  const [messages, setMessages] = useState<any[]>([]);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const scrollRef = useRef<ScrollView>(null);

  async function loadChat(showSpinner = false) {
    if (!parentId) return;
    if (showSpinner) setLoading(true);
    setError('');
    try {
      const data = await getChildChat(session, parentId);
      setMessages(data.messages || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load chat.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setMessages([]);
    loadChat(true);
  }, [parentId]);

  async function sendText() {
    const value = text.trim();
    if (!value || sending) return;
    setSending(true);
    setError('');
    setText('');
    try {
      await postChildChat(session, parentId, { text: value });
      await loadChat();
      onChanged();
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
      await postChildChat(session, parentId, { audio_base64: base64, media_type: 'audio/m4a' });
      await loadChat();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send voice note.');
    } finally {
      setSending(false);
    }
  }

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'left', 'right']}>
      <KeyboardAvoidingView style={styles.safe} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <View style={styles.header}>
          <Text style={styles.title}>Remind {parentCall}</Text>
          {parents.length > 1 ? (
            <View style={styles.chips}>
              {parents.map((item: any) => (
                <Pressable
                  key={item.parent_id}
                  onPress={() => onSelectParent(item.parent_id)}
                  style={[styles.chip, item.parent_id === parentId && styles.chipActive]}
                >
                  <Text style={[styles.chipText, item.parent_id === parentId && styles.chipTextActive]}>
                    {item.call}
                  </Text>
                </Pressable>
              ))}
            </View>
          ) : null}
        </View>
        <ScrollView
          ref={scrollRef}
          style={styles.messages}
          contentContainerStyle={styles.messagesContent}
          onContentSizeChange={() => scrollRef.current?.scrollToEnd({ animated: true })}
        >
          <Text style={styles.hint}>
            Try: "remind {parentCall} to take BP medicine at 8:00 am" or ask "how is {parentCall} doing?"
          </Text>
          {loading ? <Text style={styles.muted}>Loading...</Text> : null}
          {messages.map((message) => (
            <View
              key={message.id}
              style={[
                styles.bubble,
                message.role === 'child' ? styles.childBubble : styles.agentBubble,
                message.level === 'red' && styles.redBubble,
              ]}
            >
              {message.kind === 'reminder' ? <Text style={styles.reminderTag}>Reminder added</Text> : null}
              <Text style={message.role === 'child' ? styles.childText : styles.agentText}>
                {message.text}
              </Text>
            </View>
          ))}
        </ScrollView>
        <View style={styles.composer}>
          <ErrorText>{error}</ErrorText>
          <View style={styles.inputRow}>
            <TextInput
              style={styles.input}
              value={text}
              onChangeText={setText}
              placeholder={`Message about ${parentCall}`}
              placeholderTextColor="#8a94a0"
              editable={!sending}
            />
            <Pressable onPress={sendText} disabled={sending || !text.trim()} style={[styles.send, (sending || !text.trim()) && styles.disabled]}>
              <Text style={styles.sendText}>Send</Text>
            </Pressable>
          </View>
          <VoiceButton onAudio={sendAudio} disabled={sending || !parentId} label={`Speak about ${parentCall}`} />
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  header: { paddingHorizontal: 18, paddingTop: 8, gap: 8 },
  title: { fontSize: 24, fontWeight: '800', color: colors.ink },
  chips: { flexDirection: 'row', gap: 8 },
  chip: { borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6, borderWidth: 1, borderColor: colors.border, backgroundColor: '#fff' },
  chipActive: { backgroundColor: colors.teal, borderColor: colors.teal },
  chipText: { color: colors.ink, fontWeight: '700' },
  chipTextActive: { color: '#fff' },
  messages: { flex: 1 },
  messagesContent: { padding: 18, gap: 10 },
  hint: { fontSize: 14, color: colors.muted, lineHeight: 20, textAlign: 'center' },
  muted: { color: colors.muted, textAlign: 'center' },
  bubble: { maxWidth: '86%', borderRadius: 16, paddingHorizontal: 14, paddingVertical: 10, borderWidth: 1, borderColor: colors.border },
  childBubble: { alignSelf: 'flex-end', backgroundColor: colors.teal, borderColor: colors.teal },
  agentBubble: { alignSelf: 'flex-start', backgroundColor: '#fff' },
  redBubble: { backgroundColor: colors.redSoft, borderColor: colors.red },
  childText: { color: '#fff', fontSize: 16, lineHeight: 22 },
  agentText: { color: colors.ink, fontSize: 16, lineHeight: 22 },
  reminderTag: { fontSize: 12, fontWeight: '800', color: colors.green, marginBottom: 3 },
  composer: { padding: 14, gap: 10, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: '#fff' },
  inputRow: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  input: {
    flex: 1,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 14,
    paddingHorizontal: 12,
    paddingVertical: 11,
    fontSize: 16,
    color: colors.ink,
    backgroundColor: '#fff',
  },
  send: { backgroundColor: colors.teal, borderRadius: 14, paddingHorizontal: 16, paddingVertical: 13 },
  sendText: { color: '#fff', fontSize: 16, fontWeight: '800' },
  disabled: { opacity: 0.5 },
});
