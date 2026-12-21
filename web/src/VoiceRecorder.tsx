import { useRef, useState } from 'react';
import { Button, ErrorText } from './ui';

type Props = {
  onAudio: (audioBase64: string, mediaType: string) => Promise<void> | void;
  disabled?: boolean;
  label?: string;
};

function pickMimeType() {
  const types = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'];
  for (const type of types) {
    if (typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(type)) return type;
  }
  return '';
}

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = String(reader.result || '');
      const base64 = result.includes(',') ? result.split(',')[1] : result;
      if (!base64) {
        reject(new Error('Could not read audio.'));
        return;
      }
      resolve(base64);
    };
    reader.onerror = () => reject(new Error('Could not read audio.'));
    reader.readAsDataURL(blob);
  });
}

export function VoiceRecorder({ onAudio, disabled, label = 'Record voice note' }: Props) {
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);

  function cleanup() {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    recorderRef.current = null;
    chunksRef.current = [];
  }

  async function start() {
    if (disabled || busy || recording) return;
    setError('');
    if (typeof MediaRecorder === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
      setError('Voice recording is not supported in this browser.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = pickMimeType();
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      streamRef.current = stream;
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = async () => {
        const type = recorder.mimeType || mimeType || 'audio/webm';
        const blob = new Blob(chunksRef.current, { type });
        cleanup();
        if (blob.size === 0) {
          setBusy(false);
          setRecording(false);
          return;
        }
        setBusy(true);
        try {
          const base64 = await blobToBase64(blob);
          await onAudio(base64, type);
        } catch (err) {
          setError(err instanceof Error ? err.message : 'Could not send voice note.');
        } finally {
          setBusy(false);
          setRecording(false);
        }
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch (err) {
      cleanup();
      setError(err instanceof Error ? err.message : 'Microphone permission was not granted.');
    }
  }

  function stop() {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state !== 'recording') return;
    recorder.stop();
  }

  return (
    <div className="stack" style={{ gap: 8 }}>
      <Button type="button" variant={recording ? 'danger' : 'secondary'} onClick={recording ? stop : start} disabled={disabled || busy}>
        {busy ? 'Sending voice note...' : recording ? 'Stop recording' : label}
      </Button>
      <ErrorText message={error} />
    </div>
  );
}
