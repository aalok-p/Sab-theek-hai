import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { childDashboard } from '../api';
import type { ChildSession } from '../storage';
import { AddParentScreen } from './AddParentScreen';
import { ChildHomeScreen } from './ChildHomeScreen';
import { ChildSettingsScreen } from './ChildSettingsScreen';
import { colors } from '../theme';

type Tab = 'home' | 'remind' | 'settings';

export function ChildApp({ session, onLogout }: { session: ChildSession; onLogout: () => void }) {
  const [tab, setTab] = useState<Tab>('home');
  const [dashboard, setDashboard] = useState<any>(null);
  const [activeParentId, setActiveParentId] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [adding, setAdding] = useState(false);

  async function refresh(showSpinner = false) {
    if (showSpinner) setRefreshing(true);
    setError('');
    try {
      const data = await childDashboard(session);
      setDashboard(data);
      const parents = data.parents || [];
      setActiveParentId((current) => {
        if (current && parents.some((item: any) => item.parent_id === current)) return current;
        return parents[0]?.parent_id || '';
      });
      if (parents.length === 0) setAdding(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load dashboard.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  if (adding) {
    return (
      <AddParentScreen
        session={session}
        onCancel={dashboard?.parents?.length ? () => setAdding(false) : undefined}
        onDone={() => {
          setAdding(false);
          refresh();
        }}
      />
    );
  }

  if (loading) {
    return (
      <SafeAreaView style={styles.loading}>
        <Text style={styles.loadingText}>Loading family dashboard...</Text>
      </SafeAreaView>
    );
  }

  return (
    <View style={styles.root}>
      <View style={styles.body}>
        {tab === 'home' ? (
          <ChildHomeScreen
            dashboard={dashboard}
            activeParentId={activeParentId}
            onSelectParent={setActiveParentId}
            onRefresh={() => refresh(true)}
            refreshing={refreshing}
            error={error}
            onAddParent={() => setAdding(true)}
          />
        ) : null}
        {tab === 'remind' ? (
          <View style={styles.placeholder}>
            <Text style={styles.placeholderTitle}>Remind {dashboard?.parents?.find((item: any) => item.parent_id === activeParentId)?.call || 'your parent'}</Text>
            <Text style={styles.placeholderText}>Chat and voice reminders are coming next.</Text>
          </View>
        ) : null}
        {tab === 'settings' ? (
          <ChildSettingsScreen
            session={session}
            dashboard={dashboard}
            onRefresh={() => refresh()}
            onAddParent={() => setAdding(true)}
            onLogout={onLogout}
          />
        ) : null}
      </View>
      <SafeAreaView edges={['bottom']} style={styles.tabs}>
        {(
          [
            ['home', 'Home'],
            ['remind', 'Remind'],
            ['settings', 'Settings'],
          ] as [Tab, string][]
        ).map(([key, label]) => (
          <Pressable key={key} onPress={() => setTab(key)} style={styles.tab}>
            <Text style={[styles.tabText, tab === key && styles.tabTextActive]}>{label}</Text>
          </Pressable>
        ))}
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.background },
  body: { flex: 1 },
  loading: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.background },
  loadingText: { fontSize: 18, color: colors.muted },
  tabs: {
    flexDirection: 'row',
    borderTopWidth: 1,
    borderTopColor: colors.border,
    backgroundColor: '#fff',
  },
  tab: { flex: 1, alignItems: 'center', paddingVertical: 14 },
  tabText: { fontSize: 16, color: colors.muted, fontWeight: '700' },
  tabTextActive: { color: colors.teal },
  placeholder: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 8 },
  placeholderTitle: { fontSize: 22, fontWeight: '800', color: colors.ink },
  placeholderText: { fontSize: 16, color: colors.muted },
});
