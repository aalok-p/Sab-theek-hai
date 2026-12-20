import { useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text } from 'react-native';
import { AudioModule, RecordingPresets, setAudioModeAsync, useAudioRecorder } from 'expo-audio';
import { File } from 'expo-file-system';
import { colors } from '../theme';

type Props = {
  onAudio: (base64: string) => Promise<void> | void;
  disabled?: boolean;
  label?: string;
};

export function VoiceButton({ onAudio, disabled, label }: Props) {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function start() {
    setError('');
    try {
      const permission = await AudioModule.requestRecordingPermissionsAsync();
      if (!permission.granted) {
        setError('Microphone permission is needed.');
        return;
      }
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true });
      await recorder.prepareToRecordAsync();
      recorder.record();
      setRecording(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start recording.');
    }
  }

  async function stop() {
    setBusy(true);
    setError('');
    try {
      await recorder.stop();
      setRecording(false);
      const uri = recorder.uri;
      if (!uri) {
        setError('No recording yet. Try again.');
        return;
      }
      const base64 = await new File(uri).base64();
      if (!base64) {
        setError('No recording yet. Try again.');
        return;
      }
      await onAudio(base64);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send the voice note.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Pressable
        onPress={recording ? stop : start}
        disabled={disabled || busy}
        style={[styles.button, recording && styles.recording, (disabled || busy) && styles.disabled]}
      >
        {busy ? (
          <ActivityIndicator color="#fff" />
        ) : (
          <Text style={styles.text}>{recording ? 'Stop & Send' : label || 'Record Voice'}</Text>
        )}
      </Pressable>
      {error ? <Text style={styles.error}>{error}</Text> : null}
    </>
  );
}

const styles = StyleSheet.create({
  button: {
    backgroundColor: colors.teal,
    borderRadius: 16,
    paddingVertical: 14,
    paddingHorizontal: 18,
    shadowColor: colors.tealDark,
    shadowOpacity: 0.15,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 2,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 54,
  },
  recording: {
    backgroundColor: colors.red,
  },
  disabled: {
    opacity: 0.6,
  },
  text: {
    color: '#fff',
    fontSize: 18,
    fontWeight: '700',
  },
  error: {
    color: colors.red,
    marginTop: 6,
    fontSize: 14,
  },
});
