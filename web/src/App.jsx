import { useEffect, useMemo, useState } from "react";
import { BarChart3, Home, Settings, Users } from "lucide-react";
import { copyText, fetchDashboard, telegramBotUrl } from "./api.js";
import {
  applyTheme,
  buildMembersFromDashboard,
  defaultFamilyStore,
  loadFamilyStore,
  normalizeMember,
  saveFamilyStore,
  todayFromData,
} from "./lib/family.js";
import { SegmentedControl, SkeletonCard, StatusBadge, Toast } from "./components/ui.jsx";
import UnlockScreen from "./components/UnlockScreen.jsx";
import OnboardingWizard from "./components/OnboardingWizard.jsx";
import TodayView from "./components/TodayView.jsx";
import MembersView from "./components/MembersView.jsx";
import SettingsView from "./components/SettingsView.jsx";
import WeeklyReport from "./components/WeeklyReport.jsx";
import ParentView from "./components/ParentView.jsx";

const TABS = [
  { id: "today", label: "Today", subtitle: "Today’s check-in", icon: Home },
  { id: "members", label: "Members", subtitle: "Family members & schedules", icon: Users },
  { id: "settings", label: "Settings", subtitle: "Preferences & privacy", icon: Settings },
];

function initialRoute(params, store) {
  if (params.get("flow") === "onboarding") return { view: "onboarding", unlockMode: "new" };
  if (params.get("view") === "parent") return { view: "parent", unlockMode: "new" };
  if (params.get("view") === "report") return { view: "report", unlockMode: "new" };
  if (params.get("family") || params.get("demo") === "1") return { view: "unlock", unlockMode: "loading" };
  if (store.started) return { view: "dashboard", unlockMode: "new" };
  return { view: "unlock", unlockMode: "new" };
}

function DashboardLoading() {
  return (
    <div className="mx-auto flex min-h-screen w-full max-w-md flex-col gap-lg px-lg py-lg">
      <div className="flex items-center justify-between">
        <div className="flex flex-col gap-1">
          <div className="skeleton h-6 w-36 rounded-sm" />
          <div className="skeleton h-4 w-28 rounded-sm" />
        </div>
        <div className="skeleton h-8 w-24 rounded-full" />
      </div>
      <SkeletonCard className="h-44" />
      <SkeletonCard className="h-36" />
      <div className="grid grid-cols-2 gap-sm">
        <SkeletonCard className="h-20" />
        <SkeletonCard className="h-20" />
      </div>
      <p className="text-center font-label text-label-sm text-muted">Loading the calm view…</p>
    </div>
  );
}

export default function App() {
  const params = useMemo(() => new URLSearchParams(window.location.search), []);
  const linkFamily = params.get("family");
  const token = params.get("k");
  const forcedFlow = params.get("flow");
  const forcedView = params.get("view");
  const forceDemo = params.get("demo") === "1";

  const [store, setStore] = useState(loadFamilyStore);
  const [route, setRoute] = useState(() => initialRoute(params, loadFamilyStore()));
  const [dashboard, setDashboard] = useState({ status: "idle", data: null, source: null, error: "" });
  const allowedTabs = ["today", "members", "settings"];
  const initialTabParam = params.get("tab");
  const [tab, setTab] = useState(allowedTabs.includes(initialTabParam) ? initialTabParam : "today");
  const [toast, setToast] = useState("");

  const { view, unlockMode } = route;

  useEffect(() => {
    saveFamilyStore(store);
  }, [store]);

  useEffect(() => {
    applyTheme(store.settings.theme);
  }, [store.settings.theme]);

  const loadDashboard = async ({
    family = linkFamily,
    linkToken = token,
    showUnlock = false,
    nextView = "dashboard",
    nextTab = "today",
  } = {}) => {
    setDashboard({ status: "loading", data: null, source: null, error: "" });
    if (showUnlock) setRoute({ view: "unlock", unlockMode: "loading" });
    try {
      const result = await fetchDashboard(family, linkToken);
      setDashboard({ status: "ready", data: result.data, source: result.source, error: "" });
      setStore((current) => {
        if (current.membersSeeded && current.members.length > 0) return current;
        return {
          ...current,
          members: buildMembersFromDashboard(result.data, result.source),
          membersSeeded: true,
        };
      });
      setRoute({ view: nextView, unlockMode: "new" });
      setTab(nextTab);
    } catch (error) {
      setDashboard({ status: "error", data: null, source: null, error: error.message });
      setRoute({ view: "unlock", unlockMode: "expired" });
    }
  };

  useEffect(() => {
    const routeOnLoad = initialRoute(params, loadFamilyStore());
    const shouldFetch =
      routeOnLoad.view === "dashboard" ||
      routeOnLoad.view === "parent" ||
      routeOnLoad.view === "report" ||
      routeOnLoad.unlockMode === "loading";
    if (shouldFetch) {
      loadDashboard({
        family: params.get("family"),
        linkToken: params.get("k"),
        showUnlock: routeOnLoad.unlockMode === "loading",
        nextView: routeOnLoad.view === "parent" || routeOnLoad.view === "report" ? routeOnLoad.view : "dashboard",
        nextTab: allowedTabs.includes(params.get("tab")) ? params.get("tab") : "today",
      });
    }
    // Run once for the initial URL.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const updateStore = (updater) => {
    setStore((current) => (typeof updater === "function" ? updater(current) : { ...current, ...updater }));
  };

  const updateSettings = (patch) => {
    setStore((current) => ({
      ...current,
      settings: { ...current.settings, ...patch },
    }));
  };

  const startDemo = () => {
    setStore((current) => ({ ...current, started: true }));
    loadDashboard({ showUnlock: true });
  };

  const startSetup = () => {
    setRoute({ view: "onboarding", unlockMode: "new" });
  };

  const openTelegram = () => {
    const url = telegramBotUrl();
    if (url) {
      window.open(url, "_blank", "noopener,noreferrer");
    } else {
      startDemo();
    }
  };

  const finishOnboarding = (payload) => {
    setStore((current) => ({
      ...current,
      started: true,
      onboarded: true,
      welcomeName: payload.welcomeName,
      familyName: payload.familyName,
      members: (payload.members || []).map(normalizeMember),
      membersSeeded: true,
      settings: {
        ...current.settings,
        checkinTime: payload.primary?.time || current.settings.checkinTime,
        scheduleDays: payload.primary?.days || current.settings.scheduleDays,
      },
    }));
    setToast(`You’re all set, ${payload.welcomeName}.`);
    loadDashboard({ showUnlock: true });
  };

  const saveMember = (member) => {
    const nextMember = normalizeMember(member);
    setStore((current) => {
      const exists = current.members.some((item) => item.id === nextMember.id);
      return {
        ...current,
        members: exists
          ? current.members.map((item) => (item.id === nextMember.id ? { ...item, ...nextMember } : item))
          : [...current.members, nextMember],
        membersSeeded: true,
      };
    });
    setToast("Family member saved.");
  };

  const deleteMember = (id) => {
    setStore((current) => {
      const removed = current.members.find((member) => member.id === id);
      const remaining = current.members.filter((member) => member.id !== id);
      if (remaining.length > 0 && !remaining.some((member) => member.primary)) {
        remaining[0] = { ...remaining[0], primary: true };
      }
      return { ...current, members: remaining };
    });
    setToast("Family member removed.");
  };

  const ackAlert = (alert, key) => {
    setStore((current) => ({
      ...current,
      alertsAck: {
        ...current.alertsAck,
        [key]: { by: current.welcomeName || "Divyanshi", at: new Date().toISOString() },
        ...(alert.sk ? { [alert.sk]: { by: current.welcomeName || "Divyanshi", at: new Date().toISOString() } } : {}),
      },
    }));
    setToast("Alert acknowledged. The family knows you’ve got it.");
  };

  const addQuestion = (memberId, question) => {
    setStore((current) => ({
      ...current,
      questions: {
        ...current.questions,
        [memberId]: [...(current.questions?.[memberId] || []), question],
      },
    }));
    setToast("Question added for the next visit.");
  };

  const sendTestCheckin = () => {
    if (store.settings.paused) {
      setToast("Check-ins are paused. Resume them first.");
      return;
    }
    const primary = store.members.find((member) => member.primary) || store.members[0];
    setToast(`Test check-in queued for ${primary?.call || "your parent"}.`);
  };

  const copyFamilyLink = async () => {
    const live = linkFamily ? `${window.location.origin}${window.location.pathname}?family=${encodeURIComponent(linkFamily)}&k=${encodeURIComponent(token || "")}` : "";
    const value = live || `${window.location.origin}${window.location.pathname}?demo=1`;
    try {
      await copyText(value);
      setToast("Family dashboard link copied.");
    } catch {
      setToast("Could not copy the link from this browser.");
    }
  };

  const lockDashboard = () => {
    setStore((current) => ({ ...current, started: false }));
    setDashboard({ status: "idle", data: null, source: null, error: "" });
    window.history.replaceState({}, "", window.location.pathname);
    setRoute({ view: "unlock", unlockMode: "new" });
    setTab("today");
  };

  const resetDemo = () => {
    const fresh = defaultFamilyStore();
    setStore(fresh);
    applyTheme("teal");
    setDashboard({ status: "idle", data: null, source: null, error: "" });
    window.history.replaceState({}, "", window.location.pathname);
    setRoute({ view: "unlock", unlockMode: "new" });
    setTab("today");
    setToast("Demo data reset.");
  };

  if (view === "unlock") {
    return (
      <>
        <UnlockScreen
          mode={unlockMode}
          familyName={store.familyName}
          city={dashboard.data?.parent?.city || "Belagavi"}
          message={dashboard.error}
          onDemo={startDemo}
          onSetup={startSetup}
          onExpired={() => setRoute({ view: "unlock", unlockMode: "expired" })}
          onBack={() => setRoute({ view: "unlock", unlockMode: "new" })}
          onTelegram={openTelegram}
        />
        <Toast message={toast} onClose={() => setToast("")} />
      </>
    );
  }

  if (view === "onboarding") {
    return (
      <>
        <OnboardingWizard
          store={store}
          onBack={() => setRoute({ view: "unlock", unlockMode: "new" })}
          onComplete={finishOnboarding}
        />
        <Toast message={toast} onClose={() => setToast("")} />
      </>
    );
  }

  const ready = dashboard.status === "ready" && dashboard.data;

  if (!ready) {
    return (
      <>
        <DashboardLoading />
        <Toast message={toast} onClose={() => setToast("")} />
      </>
    );
  }

  if (view === "report") {
    return (
      <>
        <WeeklyReport
          members={store.members}
          data={dashboard.data}
          questions={store.questions}
          onAddQuestion={addQuestion}
          onBack={() => setRoute({ view: "dashboard", unlockMode: "new" })}
          onToast={setToast}
        />
        <Toast message={toast} onClose={() => setToast("")} />
      </>
    );
  }

  if (view === "parent") {
    return (
      <>
        <ParentView
          data={dashboard.data}
          store={store}
          onUpdate={updateStore}
          onBack={() => setRoute({ view: "dashboard", unlockMode: "new" })}
          onToast={setToast}
        />
        <Toast message={toast} onClose={() => setToast("")} />
      </>
    );
  }

  const today = todayFromData(dashboard.data);
  const meta = TABS.find((item) => item.id === tab) || TABS[0];

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-md flex-col pb-24">
      <header className="sticky top-0 z-20 flex items-center justify-between gap-sm border-b border-outline bg-surface px-lg py-md">
        <div className="flex min-w-0 flex-col">
          <span className="font-headline text-headline-md text-on-surface">Sab Theek Hai</span>
          <span className="truncate font-label text-label-md text-muted">
            {tab === "today" ? `${store.familyName} · ${meta.subtitle}` : meta.subtitle}
          </span>
        </div>
        <StatusBadge
          level={today.level || "green"}
          label={today.level === "red" ? "Needs attention" : today.level === "amber" ? "Something changed" : "All okay"}
          className="shrink-0"
        />
      </header>

      <main className="flex flex-1 flex-col px-lg pt-lg">
        {tab === "today" ? (
          <TodayView
            data={dashboard.data}
            source={dashboard.source}
            members={store.members}
            welcomeName={store.welcomeName}
            ackMap={store.alertsAck}
            onAck={ackAlert}
            onReport={() => setRoute({ view: "report", unlockMode: "new" })}
            onToast={setToast}
          />
        ) : null}

        {tab === "members" ? (
          <MembersView members={store.members} onSave={saveMember} onDelete={deleteMember} />
        ) : null}

        {tab === "settings" ? (
          <SettingsView
            settings={store.settings}
            familyName={store.familyName}
            onUpdate={updateSettings}
            onSendTest={sendTestCheckin}
            onCopyLink={copyFamilyLink}
            onParentView={() => setRoute({ view: "parent", unlockMode: "new" })}
            onOpenReport={() => setRoute({ view: "report", unlockMode: "new" })}
            onLock={lockDashboard}
            onReset={resetDemo}
            onToast={setToast}
          />
        ) : null}
      </main>

      <nav
        aria-label="Home sections"
        className="fixed inset-x-0 bottom-0 z-30 mx-auto grid max-w-md grid-cols-3 border-t border-outline bg-surface-card px-sm py-xs"
        style={{ paddingBottom: "max(4px, env(safe-area-inset-bottom))" }}
      >
        {TABS.map((item) => {
          const Icon = item.icon;
          const active = tab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                setTab(item.id);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              aria-current={active ? "page" : undefined}
              className={`flex min-h-[48px] flex-col items-center justify-center gap-0.5 font-label text-label-sm transition-colors ${
                active ? "text-primary" : "text-muted hover:text-on-surface"
              }`}
            >
              <Icon className="h-[22px] w-[22px]" aria-hidden="true" />
              {item.label}
            </button>
          );
        })}
      </nav>

      <Toast message={toast} onClose={() => setToast("")} />
    </div>
  );
}
