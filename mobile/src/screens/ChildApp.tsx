import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { childDashboard } from '../api';
import type { ChildSession } from '../storage';
import { AddParentScreen } from './AddParentScreen';
import { ChildHomeScreen } from './ChildHomeScreen';
import { ChildRemindScreen } from './ChildRemindScreen';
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
        <ActivityIndicator color={colors.teal} size="large" />
        <Text style={styles.loadingText}>Loading family dashboard...</Text>
      </SafeAreaView>
    );
  }

  return (
    <View style={styles.root}>
      <View style={styles.body}>
        {tab === 'home' ? (
          <ChildHomeScreen
            session={session}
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
          <ChildRemindScreen
            session={session}
            parentId={activeParentId}
            parentCall={dashboard?.parents?.find((item: any) => item.parent_id === activeParentId)?.call || 'Parent'}
            parents={dashboard?.parents || []}
            onSelectParent={setActiveParentId}
            onChanged={() => refresh()}
          />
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
        ).map(([key, label]) => {
          const active = tab === key;
          return (
            <Pressable key={key} onPress={() => setTab(key)} style={styles.tab}>
              <View style={[styles.tabPill, active && styles.tabPillActive]}>
                <View style={[styles.tabDot, active && styles.tabDotActive]} />
                <Text style={[styles.tabText, active && styles.tabTextActive]}>{label}</Text>
              </View>
            </Pressable>
          );
        })}
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.background },
  body: { flex: 1 },
  loading: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, backgroundColor: colors.background },
  loadingText: { fontSize: 15, color: colors.muted, fontWeight: '600' },
  tabs: {
    flexDirection: 'row',
    borderTopWidth: 1,
    borderTopColor: colors.border,
    backgroundColor: colors.white,
    paddingHorizontal: 8,
    paddingTop: 8,
  },
  tab: { flex: 1, alignItems: 'center', paddingVertical: 6 },
  tabPill: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 14, paddingVertical: 9, borderRadius: 999 },
  tabPillActive: { backgroundColor: colors.tealSoft },
  tabDot: { width: 6, height: 6, borderRadius: 3, backgroundColor: '#C9C1B5' },
  tabDotActive: { backgroundColor: colors.teal },
  tabText: { fontSize: 14, color: colors.muted, fontWeight: '800' },
  tabTextActive: { color: colors.tealDark },
});
