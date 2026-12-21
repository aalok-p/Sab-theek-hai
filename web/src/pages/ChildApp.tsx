import { useEffect, useState } from 'react';
import { childDashboard } from '../api';
import { Button, Page, Spinner } from '../ui';
import type { ChildSession } from '../storage';
import { AddParentPage } from './AddParentPage';
import { ChildHomePage } from './ChildHomePage';
import { ChildRemindPage } from './ChildRemindPage';
import { ChildSettingsPage } from './ChildSettingsPage';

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
      <AddParentPage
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
    return <Page><Spinner label="Loading family dashboard..." /></Page>;
  }

  const parents = dashboard?.parents || [];
  const active = parents.find((item: any) => item.parent_id === activeParentId) || parents[0];

  return (
    <Page>
      <div className="row-between">
        <div className="tabs">
          {(['home', 'remind', 'settings'] as Tab[]).map((key) => (
            <button key={key} type="button" className={`tab ${tab === key ? 'tab-active' : ''}`} onClick={() => setTab(key)}>
              {key === 'home' ? 'Home' : key === 'remind' ? 'Remind' : 'Settings'}
            </button>
          ))}
        </div>
        <Button variant="secondary" small onClick={onLogout}>Sign out</Button>
      </div>

      {tab === 'home' ? (
        <ChildHomePage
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
        <ChildRemindPage
          session={session}
          parentId={activeParentId}
          parentCall={active?.call || 'Parent'}
          parents={parents}
          onSelectParent={setActiveParentId}
          onChanged={() => refresh()}
        />
      ) : null}

      {tab === 'settings' ? (
        <ChildSettingsPage
          session={session}
          dashboard={dashboard}
          onRefresh={() => refresh()}
          onAddParent={() => setAdding(true)}
          onLogout={onLogout}
        />
      ) : null}
    </Page>
  );
}
