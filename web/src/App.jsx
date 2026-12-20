import { useEffect, useMemo, useState } from "react";
import { BarChart3, Home, Settings, Users } from "lucide-react";
import {
  ackAlert as sendAlertAck,
  copyText,
  createContact,
  createFamily,
  createMember,
  dashboardLink,
  deleteContact as removeContactApi,
  deleteMember as removeMember,
  fetchDashboard,
  fetchFamily,
  parentViewLink,
  patchSettings,
  requestTestCheckin,
  telegramBotUrl,
  telegramConnectUrl,
  updateMember,
} from "./api.js";
import {
  applyTheme,
  buildMembersFromDashboard,
  contactsFromApi,
  defaultFamilyStore,
  loadFamilyStore,
  memberFromApi,
  normalizeMember,
  saveFamilyStore,
  settingsFromApi,
  settingsToApi,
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
    family = forceDemo ? "" : linkFamily || store.familyId,
    linkToken = forceDemo ? "" : token || store.dashToken,
    showUnlock = false,
    nextView = "dashboard",
    nextTab = "today",
    silent = false,
  } = {}) => {
    if (!silent) {
      setDashboard({ status: "loading", data: null, source: null, error: "" });
      if (showUnlock) setRoute({ view: "unlock", unlockMode: "loading" });
    }
    try {
      const result = await fetchDashboard(family, linkToken);
      let familyInfo = null;
      if (result.source === "live" && family) {
        try {
          familyInfo = await fetchFamily(family, linkToken);
        } catch {
          familyInfo = null;
        }
      }
      const data = familyInfo
        ? { ...result.data, members: familyInfo.members || result.data.members || [] }
        : result.data;
      setDashboard({ status: "ready", data, source: result.source, error: "" });
      setStore((current) => {
        if (familyInfo) {
          const remoteMembers = Array.isArray(familyInfo.members) ? familyInfo.members : [];
          const remoteContacts = Array.isArray(familyInfo.contacts) ? familyInfo.contacts : [];
          return {
            ...current,
            familyId: familyInfo.family_id || family,
            dashToken: linkToken || current.dashToken,
            familyName: familyInfo.family_name || current.familyName,
            welcomeName: familyInfo.welcome_name || current.welcomeName,
            contacts: remoteContacts.length > 0 ? contactsFromApi(remoteContacts) : current.contacts,
            settings: { ...current.settings, ...(settingsFromApi(familyInfo.settings) || {}) },
            members:
              remoteMembers.length > 0
                ? buildMembersFromDashboard({ members: remoteMembers, parent: result.data?.parent }, "live")
                : current.members.length > 0
                  ? current.members
                  : buildMembersFromDashboard({ members: [], parent: result.data?.parent }, "live"),
            membersSeeded: true,
          };
        }
        if (current.membersSeeded && current.members.length > 0) return current;
        return {
          ...current,
          members: buildMembersFromDashboard(result.data, result.source),
          membersSeeded: true,
        };
      });
      if (!silent) {
        setRoute({ view: nextView, unlockMode: "new" });
        setTab(nextTab);
      }
    } catch (error) {
      if (silent) return;
      setDashboard({ status: "error", data: null, source: null, error: error.message });
      setRoute({ view: "unlock", unlockMode: "expired" });
    }
  };

  useEffect(() => {
    const cached = loadFamilyStore();
    const routeOnLoad = initialRoute(params, cached);
    const shouldFetch =
      routeOnLoad.view === "dashboard" ||
      routeOnLoad.view === "parent" ||
      routeOnLoad.view === "report" ||
      routeOnLoad.unlockMode === "loading";
    if (shouldFetch) {
      loadDashboard({
        family: forceDemo ? "" : params.get("family") || cached.familyId,
        linkToken: forceDemo ? "" : params.get("k") || cached.dashToken,
        showUnlock: routeOnLoad.unlockMode === "loading",
        nextView: routeOnLoad.view === "parent" || routeOnLoad.view === "report" ? routeOnLoad.view : "dashboard",
        nextTab: allowedTabs.includes(params.get("tab")) ? params.get("tab") : "today",
      });
    }
    // Run once for the initial URL.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const demoSession = forceDemo || dashboard.source === "mock";
  const activeFamily = demoSession ? "" : linkFamily || store.familyId;
  const activeToken = demoSession ? "" : token || store.dashToken;

  useEffect(() => {
    if (!activeFamily) return undefined;
    if (!["dashboard", "parent", "report"].includes(route.view)) return undefined;
    const refresh = () => {
      if (document.visibilityState === "hidden") return;
      loadDashboard({ family: activeFamily, linkToken: activeToken, silent: true });
    };
    const timer = window.setInterval(refresh, 15000);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
    // Refresh the child dashboard while it is open so a parent reply appears.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeFamily, activeToken, route.view]);

  const updateStore = (updater) => {
    setStore((current) => (typeof updater === "function" ? updater(current) : { ...current, ...updater }));
  };

  const updateSettings = async (patch) => {
    const previous = store.settings;
    setStore((current) => ({
      ...current,
      settings: { ...current.settings, ...patch },
    }));
    if (!activeFamily || dashboard.source === "mock") {
      return true;
    }
    try {
      const result = await patchSettings(activeFamily, activeToken, {
        settings: settingsToApi(patch),
      });
      if (!result?.settings) {
        throw new Error("The server did not return the saved settings.");
      }
      setStore((current) => ({
        ...current,
        settings: { ...current.settings, ...(settingsFromApi(result.settings) || {}) },
      }));
      return true;
    } catch (error) {
      setStore((current) => ({ ...current, settings: previous }));
      setToast(error.message || "Could not save settings right now.");
      return false;
    }
  };

  const startDemo = () => {
    setStore((current) => ({ ...current, started: true }));
    loadDashboard({ family: "", linkToken: "", showUnlock: true });
  };

  const startSetup = () => {
    setRoute({ view: "onboarding", unlockMode: "new" });
  };

  const openTelegram = () => {
    try {
      const url = telegramBotUrl();
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (error) {
      setToast(error.message || "Telegram link is not configured.");
    }
  };

  const finishOnboarding = async (payload) => {
    let info;
    try {
      info = await createFamily({
        family_name: payload.familyName,
        welcome_name: payload.welcomeName,
        members: payload.members,
      });
    } catch (error) {
      setToast(error.message || "Could not save your family right now.");
      throw error;
    }
    if (!info?.family_id) {
      setToast("Family created but the server returned no id.");
      throw new Error("The server returned no family id.");
    }
    const nextFamilyId = info.family_id;
    const nextToken = info.dash_token;
    const nextMembers = buildMembersFromDashboard(
      { members: info.members || [], parent: { city: payload.primary?.city } },
      "live"
    );
    setStore((current) => ({
      ...current,
      started: true,
      onboarded: true,
      familyId: nextFamilyId,
      dashToken: nextToken,
      welcomeName: info.welcome_name || payload.welcomeName,
      familyName: info.family_name || payload.familyName,
      contacts: info.contacts ? contactsFromApi(info.contacts) : current.contacts,
      members: nextMembers,
      membersSeeded: true,
      settings: {
        ...current.settings,
        ...(settingsFromApi(info.settings) || {}),
        checkinTime: payload.primary?.time || current.settings.checkinTime,
        scheduleDays: payload.primary?.days || current.settings.scheduleDays,
      },
    }));
    window.history.replaceState(
      {},
      "",
      `${window.location.pathname}?family=${encodeURIComponent(nextFamilyId)}&k=${encodeURIComponent(nextToken)}`
    );
    setToast(`You’re all set, ${payload.welcomeName}. Connect Telegram to receive check-ins and alerts.`);
    loadDashboard({ family: nextFamilyId, linkToken: nextToken, showUnlock: true });
  };

  const saveMember = async (member) => {
    const nextMember = normalizeMember(member);
    const exists = store.members.some((item) => item.id === nextMember.id);
    const index = exists ? store.members.findIndex((item) => item.id === nextMember.id) : store.members.length;
    if (!activeFamily || dashboard.source === "mock") {
      const saved = memberFromApi({ ...nextMember, id: nextMember.id || `member_${Date.now()}` }, index) || nextMember;
      setStore((current) => {
        const found = current.members.some((item) => item.id === saved.id);
        return {
          ...current,
          members: found
            ? current.members.map((item) => (item.id === saved.id ? { ...item, ...saved } : item))
            : [...current.members, saved],
          membersSeeded: true,
        };
      });
      setToast("Family member saved in preview.");
      return true;
    }
    try {
      const result = exists
        ? await updateMember(activeFamily, activeToken, nextMember)
        : await createMember(activeFamily, activeToken, nextMember);
      if (!result?.member) {
        throw new Error("The server did not return the saved member.");
      }
      const saved = memberFromApi(result.member, index);
      if (!saved) {
        throw new Error("The server returned an invalid member.");
      }
      setStore((current) => {
        const found = current.members.some((item) => item.id === saved.id);
        return {
          ...current,
          members: found
            ? current.members.map((item) => (item.id === saved.id ? { ...item, ...saved } : item))
            : [...current.members, saved],
          membersSeeded: true,
        };
      });
      setToast(
        exists
          ? "Family member updated."
          : result.greeting_sent
            ? "Family member saved. Greeting sent on Telegram."
            : "Family member saved. Copy their Telegram invite so the bot can greet them."
      );
      return true;
    } catch (error) {
      setToast(error.message || "Could not save this member right now.");
      throw error;
    }
  };

  const deleteMember = async (id) => {
    if (!activeFamily || dashboard.source === "mock") {
      setStore((current) => {
        const remaining = current.members.filter((member) => member.id !== id);
        if (remaining.length > 0 && !remaining.some((member) => member.primary)) {
          remaining[0] = { ...remaining[0], primary: true };
        }
        return { ...current, members: remaining };
      });
      setToast("Family member removed from preview.");
      return true;
    }
    try {
      const result = await removeMember(activeFamily, activeToken, id);
      if (!result?.deleted) {
        throw new Error("The server did not confirm the member removal.");
      }
      setStore((current) => {
        const remaining = current.members.filter((member) => member.id !== id);
        if (remaining.length > 0 && !remaining.some((member) => member.primary)) {
          remaining[0] = { ...remaining[0], primary: true };
        }
        return { ...current, members: remaining };
      });
      setToast("Family member removed.");
      return true;
    } catch (error) {
      setToast(error.message || "Could not remove this member right now.");
      return false;
    }
  };

  const saveContact = async (contact) => {
    const nextContact = { ...contact, id: contact.id || `contact_${Date.now()}` };
    if (!activeFamily || dashboard.source === "mock") {
      setStore((current) => ({ ...current, contacts: [...(current.contacts || []), nextContact] }));
      setToast("Family member added in preview.");
      return true;
    }
    try {
      const result = await createContact(activeFamily, activeToken, nextContact);
      if (!result?.contact) {
        throw new Error("The server did not return the saved contact.");
      }
      const saved = contactsFromApi([result.contact])[0];
      setStore((current) => ({ ...current, contacts: [...(current.contacts || []), saved] }));
      setToast("Family member added.");
      return true;
    } catch (error) {
      setToast(error.message || "Could not add this family member right now.");
      return false;
    }
  };

  const deleteFamilyContact = async (id) => {
    if (!activeFamily || dashboard.source === "mock") {
      setStore((current) => ({
        ...current,
        contacts: (current.contacts || []).filter((contact) => contact.id !== id),
      }));
      setToast("Contact removed in preview.");
      return true;
    }
    try {
      const result = await removeContactApi(activeFamily, activeToken, id);
      if (!result?.deleted) {
        throw new Error("The server did not confirm the contact removal.");
      }
      setStore((current) => ({
        ...current,
        contacts: (current.contacts || []).filter((contact) => contact.id !== id),
      }));
      setToast("Contact removed.");
      return true;
    } catch (error) {
      setToast(error.message || "Could not remove this contact right now.");
      return false;
    }
  };

  const ackAlert = async (alert, key) => {
    const by = store.welcomeName || "Divyanshi";
    const alertId = alert.alert_id || alert.sk || key;
    const at = new Date().toISOString();
    if (activeFamily && dashboard.source !== "mock") {
      try {
        await sendAlertAck(activeFamily, activeToken, alertId, by);
      } catch (error) {
        setToast(error.message || "Could not acknowledge the alert right now.");
        return;
      }
    }
    setStore((current) => ({
      ...current,
      alertsAck: {
        ...current.alertsAck,
        [key]: { by, at },
        ...(alert.sk ? { [alert.sk]: { by, at } } : {}),
        ...(alert.alert_id ? { [alert.alert_id]: { by, at } } : {}),
      },
    }));
    setDashboard((current) => {
      if (!current.data) return current;
      const alerts = (current.data.alerts || []).map((item) => {
        const match =
          (alert.alert_id && item.alert_id === alert.alert_id) ||
          (alert.sk && item.sk === alert.sk) ||
          (!alert.alert_id && !item.alert_id && item.ts === alert.ts && item.level === alert.level);
        return match ? { ...item, acked_by: by, acked_at: at } : item;
      });
      return { ...current, data: { ...current.data, alerts } };
    });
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

  const sendTestCheckin = async () => {
    if (store.settings.paused) {
      setToast("Check-ins are paused. Resume them first.");
      return;
    }
    if (!activeFamily || dashboard.source === "mock") {
      setToast("Test check-ins are available on the live family dashboard.");
      return;
    }
    const primary = store.members.find((member) => member.primary) || store.members[0];
    if (!primary) {
      setToast("Add a family member first.");
      return;
    }
    try {
      const result = await requestTestCheckin(activeFamily, activeToken, primary.id);
      if (!result || result.queued !== true) {
        setToast("Test check-in could not be queued right now.");
        return;
      }
      setToast(`Test check-in queued for ${primary?.call || "your parent"}.`);
    } catch (error) {
      setToast(error.message || "Could not queue a test check-in right now.");
    }
  };

  const primaryMember = store.members.find((member) => member.primary) || store.members[0];
  const inviteCode = primaryMember?.invite_code || "";
  const childContact = (store.contacts || []).find((contact) => contact.role === "child");
  const telegramConnected = Boolean(childContact?.tg_chat_id);

  const copyFamilyLink = async () => {
    try {
      await copyText(dashboardLink(activeFamily, activeToken));
      setToast("Family dashboard link copied.");
    } catch {
      setToast("Could not copy the link from this browser.");
    }
  };

  const copyParentViewLink = async () => {
    try {
      await copyText(parentViewLink(activeFamily, activeToken));
      setToast("Parent view link copied.");
    } catch {
      setToast("Could not copy the link from this browser.");
    }
  };

  const connectTelegram = (role = "child") => {
    if (!inviteCode) {
      setToast("Telegram invite code is missing. Reload the live dashboard and try again.");
      return;
    }
    try {
      window.open(telegramConnectUrl(inviteCode, role), "_blank", "noopener,noreferrer");
    } catch (error) {
      setToast(error.message || "Telegram link is not configured.");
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
          onSettingsUpdate={updateSettings}
          onSaveMember={saveMember}
          onAddContact={saveContact}
          onRemoveContact={deleteFamilyContact}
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
            language={store.settings.childLanguage}
            ackMap={store.alertsAck}
            onAck={ackAlert}
            onReport={() => setRoute({ view: "report", unlockMode: "new" })}
            onToast={setToast}
            telegramConnected={telegramConnected}
            onConnectTelegram={() => connectTelegram("child")}
          />
        ) : null}

        {tab === "members" ? (
          <MembersView members={store.members} onSave={saveMember} onDelete={deleteMember} onToast={setToast} />
        ) : null}

        {tab === "settings" ? (
          <SettingsView
            settings={store.settings}
            familyName={store.familyName}
            onUpdate={updateSettings}
            onSendTest={sendTestCheckin}
            onCopyLink={copyFamilyLink}
            onCopyParentLink={copyParentViewLink}
            telegramConnected={telegramConnected}
            onConnectTelegram={() => connectTelegram("child")}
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
