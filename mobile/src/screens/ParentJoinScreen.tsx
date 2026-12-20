import { useState } from 'react';
import { joinParent, previewMode } from '../api';
import { Button, ErrorText, Field, Screen, Subtitle, Title } from '../components/ui';
import type { ParentSession } from '../storage';

export function ParentJoinScreen({
  initialCode,
  onBack,
  onJoined,
}: {
  initialCode?: string;
  onBack: () => void;
  onJoined: (session: ParentSession) => void;
}) {
  const [code, setCode] = useState(initialCode || '');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit() {
    setError('');
    if (!code.trim()) {
      setError('Please enter the invite code shared by your child.');
      return;
    }
    setLoading(true);
    try {
      const data = await joinParent(code.trim());
      onJoined({
        role: 'parent',
        parentId: data.parent_id,
        familyId: data.family_id,
        token: data.parent_token,
        call: data.parent?.call || 'Parent',
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not join. Check the invite code.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Screen>
      <Title>Join your family</Title>
      <Subtitle>Enter the invite code your child shared with you.</Subtitle>
      <Field
        label="Invite code"
        value={code}
        onChangeText={setCode}
        placeholder={previewMode ? 'Any code works in preview' : 'e.g. A1B2C3'}
        autoCapitalize="characters"
      />
      <ErrorText>{error}</ErrorText>
      <Button title="Open my dashboard" onPress={submit} loading={loading} />
      <Button title="Back" onPress={onBack} variant="secondary" />
    </Screen>
  );
}
