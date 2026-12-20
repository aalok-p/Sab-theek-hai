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
import { Avatar, ErrorText, Eyebrow } from '../components/ui';
import { VoiceButton } from '../components/VoiceButton';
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
  const scrollRef = useRef<any>(null);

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

  const prompts = [
    `Remind ${parentCall} to take BP medicine at 8:00 am`,
    `How is ${parentCall} doing?`,
  ];

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'left', 'right']}>
      <KeyboardAvoidingView style={styles.safe} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <View style={styles.header}>
          <Eyebrow>Family assistant</Eyebrow>
          <Text style={styles.title}>Remind {parentCall}</Text>
          {parents.length > 1 ? (
            <View style={styles.chips}>
              {parents.map((item: any) => {
                const selected = item.parent_id === parentId;
                return (
                  <Pressable
                    key={item.parent_id}
                    onPress={() => onSelectParent(item.parent_id)}
                    style={[styles.chip, selected && styles.chipActive]}
                  >
                    <Avatar label={item.call} size={24} />
                    <Text style={[styles.chipText, selected && styles.chipTextActive]}>{item.call}</Text>
                  </Pressable>
                );
              })}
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
            Add a reminder for {parentCall}, or ask how they are doing. Voice notes are summarized, not stored.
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
              {message.kind === 'reminder' ? <Text style={styles.reminderTag}>REMINDER ADDED</Text> : null}
              <Text style={message.role === 'child' ? styles.childText : styles.agentText}>
                {message.text}
              </Text>
            </View>
          ))}
        </ScrollView>
        <View style={styles.composer}>
          <View style={styles.promptRow}>
            {prompts.map((prompt) => (
              <Pressable key={prompt} onPress={() => setText(prompt)} style={styles.prompt}>
                <Text style={styles.promptText} numberOfLines={1}>{prompt}</Text>
              </Pressable>
            ))}
          </View>
          <ErrorText>{error}</ErrorText>
          <View style={styles.inputRow}>
            <TextInput
              style={styles.input}
              value={text}
              onChangeText={setText}
              placeholder={`Message about ${parentCall}`}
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
          <VoiceButton onAudio={sendAudio} disabled={sending || !parentId} label={`Speak about ${parentCall}`} />
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  header: { paddingHorizontal: 20, paddingTop: 12, gap: 6 },
  title: { fontSize: 26, fontWeight: '900', color: colors.ink, letterSpacing: -0.5 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 4 },
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    borderRadius: 999,
    paddingRight: 12,
    paddingLeft: 5,
    paddingVertical: 5,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.white,
  },
  chipActive: { backgroundColor: colors.teal, borderColor: colors.teal },
  chipText: { color: colors.inkSoft, fontWeight: '800', fontSize: 13 },
  chipTextActive: { color: '#fff' },
  messages: { flex: 1 },
  messagesContent: { padding: 20, gap: 10 },
  hint: { fontSize: 13.5, color: colors.muted, lineHeight: 20, textAlign: 'center' },
  muted: { color: colors.muted, textAlign: 'center' },
  bubble: {
    maxWidth: '86%',
    borderRadius: 18,
    paddingHorizontal: 14,
    paddingVertical: 11,
    borderWidth: 1,
    borderColor: colors.border,
    shadowColor: '#6B5B45',
    shadowOpacity: 0.05,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 1,
  },
  childBubble: { alignSelf: 'flex-end', backgroundColor: colors.teal, borderColor: colors.teal },
  agentBubble: { alignSelf: 'flex-start', backgroundColor: colors.white },
  redBubble: { backgroundColor: colors.redSoft, borderColor: '#F2B8B3' },
  childText: { color: '#fff', fontSize: 15.5, lineHeight: 22 },
  agentText: { color: colors.ink, fontSize: 15.5, lineHeight: 22 },
  reminderTag: { fontSize: 10.5, fontWeight: '900', color: colors.green, letterSpacing: 0.7, marginBottom: 4 },
  composer: { padding: 14, gap: 10, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.white },
  promptRow: { flexDirection: 'row', gap: 8 },
  prompt: { flex: 1, backgroundColor: colors.tealSoft, borderRadius: 12, paddingHorizontal: 10, paddingVertical: 8 },
  promptText: { fontSize: 12, fontWeight: '700', color: colors.tealDark },
  inputRow: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  input: {
    flex: 1,
    borderWidth: 1.5,
    borderColor: colors.border,
    borderRadius: 16,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 16,
    color: colors.ink,
    backgroundColor: colors.surface,
  },
  send: { backgroundColor: colors.teal, borderRadius: 16, paddingHorizontal: 16, paddingVertical: 14 },
  sendText: { color: '#fff', fontSize: 15, fontWeight: '800' },
  disabled: { opacity: 0.45 },
});
