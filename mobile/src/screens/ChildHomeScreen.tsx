import { Pressable, RefreshControl, ScrollView, Share, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Avatar, Button, Card, ErrorText, Eyebrow } from '../components/ui';
import type { ChildSession } from '../storage';
import { colors, levelBackground, levelColor } from '../theme';

type Props = {
  session: ChildSession;
  dashboard: any;
  activeParentId: string;
  onSelectParent: (id: string) => void;
  onRefresh: () => void;
  refreshing: boolean;
  error?: string;
  onAddParent: () => void;
};

function medLabel(value?: string) {
  if (value === 'yes') return 'Taken on time';
  if (value === 'partial') return 'Partly taken';
  if (value === 'no') return 'Not taken';
  return 'Not mentioned';
}

function moodLabel(value?: string) {
  const labels: Record<string, string> = {
    good: 'Good',
    neutral: 'Neutral',
    low: 'Low',
    anxious: 'Anxious',
    irritable: 'Irritable',
  };
  return labels[String(value || '')] || 'Not clear';
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.metric}>
      <Text style={styles.metricLabel}>{label}</Text>
      <Text style={styles.metricValue} numberOfLines={2}>{value}</Text>
    </View>
  );
}

export function ChildHomeScreen({
  session,
  dashboard,
  activeParentId,
  onSelectParent,
  onRefresh,
  refreshing,
  error,
  onAddParent,
}: Props) {
  const parents = dashboard?.parents || [];
  const active = parents.find((item: any) => item.parent_id === activeParentId) || parents[0];
  const today = active?.today || null;
  const day = today || active?.days?.[0] || null;
  const alerts = (dashboard?.alerts || []).filter((item: any) => !active || item.parent_id === active.parent_id);
  const dateText = new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'short' });

  async function shareInvite() {
    if (!active) return;
    await Share.share({
      message: `Join me on Sab Theek Hai. Install the app and enter invite code ${active.invite_code}, or tap ${active.invite_link}`,
    });
  }

  return (
    <SafeAreaView edges={['top', 'left', 'right']} style={styles.safe}>
      <ScrollView
        contentContainerStyle={styles.content}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.teal} />}
      >
        <View style={styles.header}>
          <View style={styles.grow}>
            <Eyebrow>Family dashboard</Eyebrow>
            <Text style={styles.greeting}>Hello, {session.name}</Text>
            <Text style={styles.date}>{dateText}</Text>
          </View>
          <Avatar label={session.name} size={48} />
        </View>

        <ErrorText>{error}</ErrorText>

        {parents.length > 1 ? (
          <View style={styles.parentSelector}>
            {parents.map((item: any) => {
              const selected = active?.parent_id === item.parent_id;
              return (
                <Pressable
                  key={item.parent_id}
                  onPress={() => onSelectParent(item.parent_id)}
                  style={[styles.parentPill, selected && styles.parentPillActive]}
                >
                  <Avatar label={item.call} size={28} />
                  <Text style={[styles.parentPillText, selected && styles.parentPillTextActive]}>{item.call}</Text>
                </Pressable>
              );
            })}
          </View>
        ) : null}

        {!active ? (
          <Card>
            <Text style={styles.emptyTitle}>Add your first parent</Text>
            <Text style={styles.muted}>Start with their name, city and daily medicine reminder. You can add more parents later.</Text>
            <Button title="Add parent" onPress={onAddParent} />
          </Card>
        ) : (
          <>
            <Card tone={day?.level === 'red' ? 'red' : day?.level === 'amber' ? 'amber' : 'plain'}>
              <View style={styles.parentRow}>
                <Avatar label={active.call} size={52} />
                <View style={styles.grow}>
                  <Text style={styles.parentName}>{active.call}</Text>
                  <Text style={styles.parentMeta}>{active.name} · {active.city || 'No city'}</Text>
                </View>
                <View style={[styles.badge, { backgroundColor: levelBackground(day?.level) }]}>
                  <Text style={[styles.badgeText, { color: levelColor(day?.level) }]}>
                    {(day?.level || 'no update').toUpperCase()}
                  </Text>
                </View>
              </View>

              {day ? (
                <>
                  <Text style={styles.summary}>{day.summary || 'No summary yet.'}</Text>
                  {!today ? (
                    <Text style={styles.muted}>No update today yet. Last update was {day.date}.</Text>
                  ) : null}
                  <View style={styles.metrics}>
                    <Metric label="Medicine" value={medLabel(day.meds_taken)} />
                    <Metric label="Mood" value={moodLabel(day.mood)} />
                    <Metric
                      label="Weather"
                      value={day.weather?.temp_c !== undefined && day.weather?.temp_c !== null
                        ? `${day.weather.temp_c}°C ${day.weather.summary || ''}`.trim()
                        : 'No data'}
                    />
                  </View>
                </>
              ) : (
                <Text style={styles.muted}>
                  No update from {active.call} yet. Share their invite code or open their dashboard together.
                </Text>
              )}
            </Card>

            <Card>
              <View style={styles.inviteRow}>
                <View style={styles.grow}>
                  <Text style={styles.section}>Parent invite</Text>
                  <Text style={styles.muted}>
                    {active.joined
                      ? `${active.call} has joined and can open their dashboard.`
                      : `${active.call} has not joined yet. Share this code.`}
                  </Text>
                </View>
                <View style={[styles.joinedDot, { backgroundColor: active.joined ? colors.green : colors.amber }]} />
              </View>
              <Text style={styles.code}>{active.invite_code}</Text>
              {!active.joined ? (
                <Button title="Share invite" onPress={shareInvite} variant="secondary" />
              ) : null}
            </Card>

            <View style={styles.sectionRow}>
              <Text style={styles.section}>Needs attention</Text>
              <Text style={styles.count}>{alerts.length}</Text>
            </View>
            {alerts.length === 0 ? (
              <Card>
                <Text style={styles.muted}>No alerts for {active.call}. Updates will appear here when something needs your attention.</Text>
              </Card>
            ) : (
              alerts.slice(0, 8).map((alert: any) => (
                <Card
                  key={alert.alert_id}
                  tone={alert.level === 'red' || alert.type === 'emergency' ? 'red' : alert.level === 'amber' ? 'amber' : 'plain'}
                >
                  <View style={styles.alertHead}>
                    <View style={[styles.alertDot, { backgroundColor: levelColor(alert.level) }]} />
                    <Text style={[styles.alertTitle, { color: levelColor(alert.level) }]}>
                      {alert.type === 'emergency' ? 'EMERGENCY ALERT' : `${String(alert.level || 'alert').toUpperCase()} UPDATE`}
                    </Text>
                  </View>
                  <Text style={styles.alertText}>{alert.text}</Text>
                </Card>
              ))
            )}

            <Button title="Add another parent" onPress={onAddParent} variant="secondary" />
          </>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  content: { padding: 20, gap: 16, paddingBottom: 36 },
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  greeting: { fontSize: 28, fontWeight: '900', color: colors.ink, letterSpacing: -0.5, marginTop: 2 },
  date: { fontSize: 14, color: colors.muted, marginTop: 3 },
  parentSelector: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  parentPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingRight: 14,
    paddingLeft: 6,
    paddingVertical: 6,
    borderRadius: 999,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.border,
  },
  parentPillActive: { backgroundColor: colors.teal, borderColor: colors.teal },
  parentPillText: { fontSize: 14, fontWeight: '800', color: colors.inkSoft },
  parentPillTextActive: { color: '#fff' },
  parentRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  parentName: { fontSize: 22, fontWeight: '900', color: colors.ink },
  parentMeta: { fontSize: 14, color: colors.muted, marginTop: 2 },
  badge: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 5 },
  badgeText: { fontSize: 11, fontWeight: '900', letterSpacing: 0.6 },
  summary: { fontSize: 19, lineHeight: 27, color: colors.ink, fontWeight: '600' },
  muted: { fontSize: 14.5, color: colors.muted, lineHeight: 21 },
  metrics: { flexDirection: 'row', gap: 8, marginTop: 4 },
  metric: { flex: 1, backgroundColor: colors.surface, borderRadius: 14, padding: 10, borderWidth: 1, borderColor: colors.border, minHeight: 74 },
  metricLabel: { fontSize: 10.5, fontWeight: '800', color: colors.muted, letterSpacing: 0.5, textTransform: 'uppercase' },
  metricValue: { fontSize: 13.5, fontWeight: '800', color: colors.ink, marginTop: 5, lineHeight: 18 },
  inviteRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 10 },
  joinedDot: { width: 10, height: 10, borderRadius: 5, marginTop: 5 },
  sectionRow: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 2 },
  section: { fontSize: 16, fontWeight: '800', color: colors.ink, flex: 1 },
  count: { fontSize: 12, fontWeight: '800', color: colors.muted, backgroundColor: colors.white, paddingHorizontal: 9, paddingVertical: 3, borderRadius: 999, overflow: 'hidden', borderWidth: 1, borderColor: colors.border },
  code: { fontSize: 32, fontWeight: '900', letterSpacing: 5, color: colors.teal },
  alertHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  alertDot: { width: 8, height: 8, borderRadius: 4 },
  alertTitle: { fontSize: 11.5, fontWeight: '900', letterSpacing: 0.7 },
  alertText: { fontSize: 15.5, color: colors.ink, lineHeight: 22, fontWeight: '600' },
  emptyTitle: { fontSize: 20, fontWeight: '800', color: colors.ink },
});
