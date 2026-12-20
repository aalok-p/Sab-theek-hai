import { RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Button, Card, Chip, ErrorText, Subtitle, Title } from '../components/ui';
import { colors, levelBackground, levelColor } from '../theme';

type Props = {
  dashboard: any;
  activeParentId: string;
  onSelectParent: (id: string) => void;
  onRefresh: () => void;
  refreshing: boolean;
  error?: string;
  onAddParent: () => void;
};

function parentCall(dashboard: any, parentId: string) {
  return dashboard?.parents?.find((item: any) => item.parent_id === parentId)?.call || 'Parent';
}

export function ChildHomeScreen({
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

  return (
    <SafeAreaView edges={['top', 'left', 'right']} style={styles.safe}>
    <ScrollView
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
    >
      <Title>Family today</Title>
      <ErrorText>{error}</ErrorText>
      {parents.length > 1 ? (
        <View style={styles.chips}>
          {parents.map((item: any) => (
            <Chip
              key={item.parent_id}
              label={item.call}
              selected={active?.parent_id === item.parent_id}
              onPress={() => onSelectParent(item.parent_id)}
            />
          ))}
        </View>
      ) : null}

      {!active ? (
        <Card>
          <Subtitle>Add a parent to start seeing their daily updates.</Subtitle>
          <Button title="Add parent" onPress={onAddParent} />
        </Card>
      ) : (
        <>
          <Card tone={day?.level === 'red' ? 'red' : day?.level === 'amber' ? 'amber' : 'plain'}>
            <View style={styles.row}>
              <Text style={styles.parentName}>{active.call}</Text>
              <View style={[styles.badge, { backgroundColor: levelBackground(day?.level) }]}>
                <Text style={[styles.badgeText, { color: levelColor(day?.level) }]}>
                  {(day?.level || 'no update').toUpperCase()}
                </Text>
              </View>
            </View>
            {!today && day ? (
              <Text style={styles.muted}>No update today yet. Last update was {day.date}.</Text>
            ) : null}
            {day ? (
              <>
                <Text style={styles.summary}>{day.summary || 'No summary yet.'}</Text>
                <Text style={styles.detail}>
                  Medicine: {String(day.meds_taken || 'not_mentioned').replace('_', ' ')}
                </Text>
                <Text style={styles.detail}>Mood: {String(day.mood || 'not_clear').replace('_', ' ')}</Text>
                {day.weather?.temp_c !== undefined && day.weather?.temp_c !== null ? (
                  <Text style={styles.detail}>
                    Weather: {day.weather.temp_c} C, {day.weather.summary || 'clear'}
                  </Text>
                ) : null}
              </>
            ) : (
              <Text style={styles.muted}>
                No update from {active.call} yet. Open their dashboard or share their invite code again.
              </Text>
            )}
          </Card>

          <Card>
            <Text style={styles.section}>Invite code</Text>
            <Text style={styles.code}>{active.invite_code}</Text>
            <Text style={styles.muted}>
              {active.joined ? `${active.call} has joined.` : `${active.call} has not joined yet.`}
            </Text>
          </Card>

          <Text style={styles.section}>Updates that need attention</Text>
          {alerts.length === 0 ? (
            <Card>
              <Text style={styles.muted}>No alerts for {active.call}.</Text>
            </Card>
          ) : (
            alerts.slice(0, 8).map((alert: any) => (
              <Card
                key={alert.alert_id}
                tone={alert.level === 'red' || alert.type === 'emergency' ? 'red' : alert.level === 'amber' ? 'amber' : 'plain'}
              >
                <Text style={[styles.alertTitle, { color: levelColor(alert.level) }]}>
                  {alert.type === 'emergency' ? 'EMERGENCY' : alert.level.toUpperCase()}
                </Text>
                <Text style={styles.alertText}>{alert.text}</Text>
                <Text style={styles.muted}>{parentCall(dashboard, alert.parent_id)}</Text>
              </Card>
            ))
          )}
        </>
      )}
    </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  content: { padding: 18, gap: 14, paddingBottom: 30 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  parentName: { fontSize: 22, fontWeight: '800', color: colors.ink },
  badge: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4 },
  badgeText: { fontSize: 12, fontWeight: '800' },
  summary: { fontSize: 19, lineHeight: 26, color: colors.ink, fontWeight: '600' },
  detail: { fontSize: 15, color: colors.muted },
  muted: { fontSize: 15, color: colors.muted, lineHeight: 21 },
  section: { fontSize: 17, fontWeight: '800', color: colors.ink, marginTop: 4 },
  code: { fontSize: 34, fontWeight: '900', letterSpacing: 4, color: colors.teal },
  alertTitle: { fontSize: 13, fontWeight: '800' },
  alertText: { fontSize: 16, color: colors.ink, lineHeight: 22 },
});
