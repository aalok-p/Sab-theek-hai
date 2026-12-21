import { useEffect, useRef, useState } from 'react';
import { getChildChat, postChildChat } from '../api';
import { Button, ErrorText } from '../ui';
import { VoiceRecorder } from '../VoiceRecorder';
import type { ChildSession } from '../storage';

type Props = {
  session: ChildSession;
  parentId: string;
  parentCall: string;
  parents: any[];
  onSelectParent: (id: string) => void;
  onChanged: () => void;
};

export function ChildRemindPage({ session, parentId, parentCall, parents, onSelectParent, onChanged }: Props) {
  const [messages, setMessages] = useState<any[]>([]);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement | null>(null);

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

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length]);

  async function sendText() {
    const value = text.trim();
    if (!value || sending || !parentId) return;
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

  async function sendAudio(audioBase64: string, mediaType: string) {
    if (sending || !parentId) return;
    setSending(true);
    setError('');
    try {
      await postChildChat(session, parentId, { audio_base64: audioBase64, media_type: mediaType });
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
    <div className="stack">
      <div>
        <p className="eyebrow">Family assistant</p>
        <h2 className="title" style={{ fontSize: 28 }}>Remind {parentCall}</h2>
      </div>

      {parents.length > 1 ? (
        <div className="row wrap">
          {parents.map((item: any) => (
            <button
              key={item.parent_id}
              type="button"
              className={`chip ${item.parent_id === parentId ? 'chip-selected' : ''}`}
              onClick={() => onSelectParent(item.parent_id)}
            >
              {item.call}
            </button>
          ))}
        </div>
      ) : null}

      <div className="card stack">
        <p className="muted">Add a reminder for {parentCall}, or ask how they are doing. Voice notes are summarized, not stored.</p>
        <div className="chat-list">
          {loading ? <p className="muted">Loading...</p> : null}
          {messages.map((message) => (
            <div
              key={message.id}
              className={[
                'bubble',
                message.role === 'child' ? 'bubble-child' : 'bubble-agent',
                message.level === 'red' ? 'bubble-red' : '',
              ].join(' ').trim()}
            >
              {message.kind === 'reminder' ? <div className="bubble-tag">REMINDER ADDED</div> : null}
              <div>{message.text}</div>
            </div>
          ))}
          <div ref={endRef} />
        </div>
      </div>

      <div className="row wrap">
        {prompts.map((prompt) => (
          <button key={prompt} type="button" className="chip" onClick={() => setText(prompt)}>
            {prompt}
          </button>
        ))}
      </div>

      <ErrorText message={error} />

      <div className="composer">
        <input
          className="input"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={`Message about ${parentCall}`}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              sendText();
            }
          }}
          disabled={sending}
        />
        <Button type="button" onClick={sendText} disabled={sending || !text.trim()}>Send</Button>
      </div>

      <VoiceRecorder onAudio={sendAudio} disabled={sending || !parentId} label={`Record about ${parentCall}`} />
    </div>
  );
}
