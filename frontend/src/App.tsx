import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  BarChart3,
  Bell,
  Bookmark,
  Briefcase,
  Calendar,
  Compass,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Plus,
  Radio,
  Search,
  Settings,
  Sun,
} from "lucide-react";
import {
  checkHealth,
  fetchAnalytics,
  fetchApplications,
  fetchNotifications,
  fetchOpportunities,
  fetchPreferences,
  fetchSources,
  logout,
  session,
  triggerDiscoveryRun,
  updateOpportunityLifecycle,
  type SessionStatus,
} from "./api";
import { ManualImportModal } from "./components/ManualImportModal";
import { PrepareWorkflowModal } from "./components/PrepareWorkflowModal";
import { SourceHealthDrawer } from "./components/SourceHealthDrawer";
import { BrandMark } from "./components/ui/BrandMark";
import { CommandPalette, type CommandItem } from "./components/ui/CommandPalette";
import { ToastHost, type ToastMessage } from "./components/ui/ToastHost";
import type {
  AnalyticsSummaryResponse,
  BackendApplicationRow,
  ConnectorHealth,
  DiscoveryRunResult,
  ListingStatus,
  NormalizedOpportunity,
  NotificationsResponse,
  OpportunityFilters,
  Preferences,
  SectionId,
  ThemePreference,
} from "./types";
import { AnalyticsView } from "./views/AnalyticsView";
import { ApplicationsView } from "./views/ApplicationsView";
import { DiscoverView } from "./views/DiscoverView";
import { InterviewsView } from "./views/InterviewsView";
import { LoginView } from "./views/LoginView";
import { NotificationsView } from "./views/NotificationsView";
import { OverviewView } from "./views/OverviewView";
import { ResumesView } from "./views/ResumesView";
import { SavedView } from "./views/SavedView";
import { SettingsView } from "./views/SettingsView";

const PRIMARY_NAV: { id: SectionId; label: string; icon: typeof Compass }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "discover", label: "Discover", icon: Compass },
  { id: "saved", label: "Saved", icon: Bookmark },
  { id: "applications", label: "Applications", icon: Briefcase },
  { id: "interviews", label: "Interviews", icon: Calendar },
  { id: "resumes", label: "Resumes", icon: FileText },
  { id: "analytics", label: "Analytics", icon: BarChart3 },
];

const SECONDARY_NAV: { id: SectionId; label: string; icon: typeof Bell }[] = [
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "settings", label: "Settings", icon: Settings },
];

const ALL_SECTIONS = [...PRIMARY_NAV, ...SECONDARY_NAV];

const initialFilters: OpportunityFilters = {
    q: "",
    role: "",
    location: "",
    work_mode: "",
    source: "",
    status: "",
    india_only: true,
    sort: "match",
    stipend_min: "",
    posted_window: "all",
  };

function parseHash(): { section: SectionId; subRoute: string } {
  const raw = window.location.hash.replace(/^#/, "").trim();
  const [head = "", ...rest] = raw.split("/");
  const candidate = head.toLowerCase();
  const section = ALL_SECTIONS.some((item) => item.id === candidate)
    ? (candidate as SectionId)
    : "discover";
  return { section, subRoute: rest.join("/").toLowerCase() };
}

function currentSection(): SectionId {
  return parseHash().section;
}

function currentSettingsSubRoute(): string | undefined {
  const parsed = parseHash();
  return parsed.section === "settings" && parsed.subRoute ? parsed.subRoute : undefined;
}

function initialThemePreference(): ThemePreference {
  try {
    const stored = window.localStorage.getItem("tirokors-theme");
    if (stored === "dark" || stored === "light" || stored === "system") return stored;
  } catch {
    // Ignore storage errors.
  }
  return "light";
}

function resolveTheme(pref: ThemePreference): "dark" | "light" {
  if (pref === "dark" || pref === "light") return pref;
  return window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark";
}

// Apply the saved palette before rendering the session check and sign-in screen.
document.documentElement.dataset.theme = resolveTheme(initialThemePreference());

export default function App() {
  const [authState, setAuthState] = useState<"checking" | "locked" | "open">("checking");
  const [sessionInfo, setSessionInfo] = useState<SessionStatus | null>(null);

  const refreshSession = useCallback(async (signal?: AbortSignal) => {
    try {
      const data = await session(signal);
      if (signal?.aborted) return;
      setSessionInfo(data);
      setAuthState(data.authenticated ? "open" : "locked");
    } catch {
      if (!signal?.aborted) setAuthState("locked");
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const lock = () => {
      void refreshSession();
    };
    window.addEventListener("session-ended", lock);
    void refreshSession(controller.signal);
    return () => {
      controller.abort();
      window.removeEventListener("session-ended", lock);
    };
  }, [refreshSession]);

  if (authState === "checking") {
    return (
      <div className="session-checking" role="status">
        Checking session...
      </div>
    );
  }

  if (authState === "locked") {
    return (
      <LoginView
        sessionStatus={sessionInfo}
        onSuccess={() => {
          void refreshSession();
        }}
      />
    );
  }

  return (
    <WorkspaceShell
      onLogout={async () => {
        try {
          await logout();
          await refreshSession();
        } catch {
          window.alert("Could not confirm sign out. Check your connection.");
        }
      }}
      onSessionRevoked={() => {
        void refreshSession();
      }}
    />
  );
}

function WorkspaceShell({
  onLogout,
  onSessionRevoked,
}: {
  onLogout: () => void;
  onSessionRevoked: () => void;
}) {
  const [section, setSection] = useState<SectionId>(currentSection);
  const [settingsSubRoute, setSettingsSubRoute] = useState<string | undefined>(
    currentSettingsSubRoute,
  );
  const [themePref, setThemePref] = useState<ThemePreference>(initialThemePreference);
  const [resolvedTheme, setResolvedTheme] = useState<"dark" | "light">(() =>
    resolveTheme(initialThemePreference()),
  );
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const [apiOnline, setApiOnline] = useState(true);
  const [healthTick, setHealthTick] = useState(0);

  const [defaults, setDefaults] = useState(initialFilters);
  const [filters, setFilters] = useState<OpportunityFilters>(initialFilters);
  const applyMatchDefaults = useCallback((prefs: Preferences) => {
    const next = {
      ...initialFilters,
      sort: prefs.match_sort ?? "match",
      min_score: prefs.match_minimum ?? 0,
      hide_applied: prefs.hide_applied ?? false,
    };
    setDefaults(next);
    setFilters(current => ({ ...current, sort: next.sort, min_score: next.min_score, hide_applied: next.hide_applied }));
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    fetchPreferences(controller.signal).then(prefs => {
      if (!controller.signal.aborted) applyMatchDefaults(prefs);
    }).catch(() => {});
    return () => controller.abort();
  }, [applyMatchDefaults]);

  const [opportunities, setOpportunities] = useState<NormalizedOpportunity[]>([]);
  const [totalOpportunities, setTotalOpportunities] = useState(0);
  const [openDetail, setOpenDetail] = useState(false);
  const [selectedOppId, setSelectedOppId] = useState<string | null>(null);
  const [oppsLoading, setOppsLoading] = useState(false);
  const [oppsError, setOppsError] = useState<string | null>(null);
  const [updatingOppId, setUpdatingOppId] = useState<string | null>(null);

  const [sources, setSources] = useState<ConnectorHealth[]>([]);
  const [lastRun, setLastRun] = useState<DiscoveryRunResult | null>(null);
  const [sourcesLoading, setSourcesLoading] = useState(false);
  const [regularSearch, setRegularSearch] = useState(false);
  const [fullSyncStatus, setFullSyncStatus] = useState("");
  const runningDiscovery = regularSearch || Boolean(fullSyncStatus);
  const [lastRunBanner, setLastRunBanner] = useState<DiscoveryRunResult | null>(null);

  const [applications, setApplications] = useState<BackendApplicationRow[] | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsSummaryResponse | null>(null);
  const [appsError, setAppsError] = useState("");
  const [selectedAppId, setSelectedAppId] = useState<string | null>(null);

  const [notifications, setNotifications] = useState<NotificationsResponse | null>(null);
  const [notificationsError, setNotificationsError] = useState("");

  const [importOpen, setImportOpen] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [resumesRefreshKey, setResumesRefreshKey] = useState(0);
  const [prepareState, setPrepareState] = useState<{
    opp: NormalizedOpportunity;
    existing?: BackendApplicationRow;
    resumeId?: string;
  } | null>(null);

  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const headingRef = useRef<HTMLHeadingElement>(null);

  const pushToast = useCallback(
    (text: string, tone: ToastMessage["tone"] = "info") => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { id, tone, text }]);
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4000);
    },
    [],
  );

  // Apply resolved theme and update meta theme-color without half-transitioned controls
  useEffect(() => {
    const root = document.documentElement;
    root.classList.add("theme-switching");
    const nextResolved = resolveTheme(themePref);
    setResolvedTheme(nextResolved);
    root.dataset.theme = nextResolved;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", nextResolved === "dark" ? "#101522" : "#FFFFFF");
    void root.offsetHeight;
    root.classList.remove("theme-switching");
    try {
      window.localStorage.setItem("tirokors-theme", themePref);
    } catch {
      // Ignore storage errors.
    }

    if (themePref === "system" && window.matchMedia) {
      const mq = window.matchMedia("(prefers-color-scheme: light)");
      const onChange = () => {
        const updated = resolveTheme("system");
        setResolvedTheme(updated);
        document.documentElement.dataset.theme = updated;
        meta?.setAttribute("content", updated === "dark" ? "#101522" : "#FFFFFF");
      };
      mq.addEventListener("change", onChange);
      return () => mq.removeEventListener("change", onChange);
    }
  }, [themePref]);

  const navigate = useCallback((next: SectionId, subRoute?: string) => {
    const targetHash = subRoute ? `${next}/${subRoute}` : next;
    if (window.location.hash.slice(1).toLowerCase() !== targetHash) {
      window.location.hash = targetHash;
    } else {
      setSection(next);
      setSettingsSubRoute(next === "settings" ? subRoute : undefined);
    }
    setMobileNavOpen(false);
  }, []);

  useEffect(() => {
    const onHashChange = () => {
      const parsed = parseHash();
      if (parsed.section !== "discover") setOpenDetail(false);
      setSection(parsed.section);
      setSettingsSubRoute(
        parsed.section === "settings" && parsed.subRoute ? parsed.subRoute : undefined,
      );
      setMobileNavOpen(false);
      requestAnimationFrame(() => { headingRef.current?.focus(); document.getElementById("main-content")?.scrollTo(0,0); });
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  // Global Ctrl K / Cmd+K command palette shortcut
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCmdOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  // Quiet background health verification
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timer = window.setTimeout(() => controller.abort(), 5000);
    checkHealth(controller.signal)
      .then(() => {
        if (active) setApiOnline(true);
      })
      .catch(() => {
        if (active) setApiOnline(false);
      })
      .finally(() => window.clearTimeout(timer));
    return () => {
      active = false;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [healthTick]);

  const loadSources = useCallback(async (signal?: AbortSignal) => {
    setSourcesLoading(true);
    try {
      const data = await fetchSources(signal);
      setSources(data.items);
      setLastRun(data.last_run);
    } catch {
      // Preserve last known sources cleanly.
    } finally {
      setSourcesLoading(false);
    }
  }, []);

  const loadOpportunities = useCallback(
    async (activeFilters: OpportunityFilters, signal?: AbortSignal) => {
      setOppsLoading(true);
      setOppsError(null);
      try {
        const effectiveFilters =
          section === "saved" ? { ...activeFilters, status: "saved" }
          : section === "discover" ? activeFilters : { ...initialFilters, sort: "newest" as const };
        const data = await fetchOpportunities(effectiveFilters, signal);
        setOpportunities(data.items);
        setTotalOpportunities(data.total);
        setSelectedOppId((prev) => {
          if (prev && data.items.some((item) => item.id === prev)) return prev;
          return data.items[0]?.id ?? null;
        });
      } catch (err) {
        if (!(err instanceof DOMException && err.name === "AbortError")) {
          setOppsError(err instanceof Error ? err.message : "Failed to load opportunities.");
        }
      } finally {
        if (!signal?.aborted) setOppsLoading(false);
      }
    },
    [section],
  );

  const refreshAppsAndAnalytics = useCallback(async () => {
    try {
      const [appsRes, analyticsRes] = await Promise.all([fetchApplications(), fetchAnalytics()]);
      setApplications(appsRes);
      setAnalytics(analyticsRes);
      setAppsError("");
    } catch (err) {
      setAppsError(err instanceof Error ? err.message : "Could not load application records.");
    }
  }, []);

  const refreshNotifications = useCallback(async () => {
    try {
      setNotifications(await fetchNotifications());
      setNotificationsError("");
    } catch (err) {
      setNotificationsError(
        err instanceof Error ? err.message : "Could not load notifications.",
      );
    }
  }, []);

  useEffect(() => {
    if (!["discover", "saved", "overview", "resumes"].includes(section)) return;
    const controller = new AbortController();
    const timer = window.setTimeout(
      () => void loadOpportunities(filters, controller.signal),
      filters.q ? 180 : 0,
    );
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [section, filters, loadOpportunities, healthTick, resumesRefreshKey]);

  useEffect(() => {
    const controller = new AbortController();
    void loadSources(controller.signal);
    void refreshAppsAndAnalytics();
    void refreshNotifications();
    return () => controller.abort();
  }, [loadSources, refreshAppsAndAnalytics, refreshNotifications, healthTick]);

  async function handleRunDiscovery(fullSync = false) {
    if (fullSyncStatus || (regularSearch && !fullSync)) return;
    if (fullSync) setFullSyncStatus("Requesting full sync…");
    else setRegularSearch(true);
    setOppsError(null);
    try {
      const result = await triggerDiscoveryRun(fullSync, fullSync ? setFullSyncStatus : undefined);
      setLastRun(result);
      setLastRunBanner(result);
      pushToast(
        `Discovery finished: ${result.india_eligible_kept} India-eligible (${result.created_count} new).`,
        "success",
      );
      await Promise.all([loadOpportunities(filters), loadSources()]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Discovery run failed.";
      setOppsError(msg);
      pushToast(msg, "error");
    } finally {
      if (fullSync) setFullSyncStatus("");
      else setRegularSearch(false);
    }
  }

  async function handleUpdateLifecycle(
    id: string,
    status: Extract<ListingStatus, "active" | "saved" | "dismissed">,
  ) {
    setUpdatingOppId(id);
    setOppsError(null);
    try {
      const updated = await updateOpportunityLifecycle(id, status);
      setOpportunities((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      pushToast(
        status === "saved"
          ? "Saved to shortlist."
          : status === "dismissed"
            ? "Listing dismissed."
            : "Restored to active.",
        "info",
      );
      if (section === "saved" || (filters.status && filters.status !== updated.listing_status)) {
        await loadOpportunities(filters);
      }
    } catch (err) {
      setOppsError(err instanceof Error ? err.message : "Failed to update listing status.");
    } finally {
      setUpdatingOppId(null);
    }
  }

  async function handleImported(created: NormalizedOpportunity) {
    await loadOpportunities(filters);
    if (created.id) setSelectedOppId(created.id);
    pushToast(`Imported ${created.title} at ${created.company}.`, "success");
    void loadSources();
  }

  const verifiedCount = sources.filter((s) => s.policy_status === "verified").length;

  const currentTitle = ALL_SECTIONS.find((s) => s.id === section)?.label ?? "Discover";

  const commands: CommandItem[] = useMemo(
    () => [
      ...ALL_SECTIONS.map((s) => ({
        id: `nav-${s.id}`,
        label: s.label,
        group: "Go to",
        onSelect: () => navigate(s.id),
      })),
      {
        id: "act-discovery",
        label: "Run internship discovery",
        group: "Action",
        keywords: "scan search boards",
        onSelect: () => void handleRunDiscovery(),
      },
      {
        id: "act-import",
        label: "Import manual internship",
        group: "Action",
        keywords: "add manual",
        onSelect: () => setImportOpen(true),
      },
      {
        id: "act-sources",
        label: "Inspect source health",
        group: "Action",
        keywords: "connectors boards",
        onSelect: () => {
          setSourcesOpen(true);
          void loadSources();
        },
      },
      {
        id: "act-theme",
        label: `Switch to ${resolvedTheme === "dark" ? "light" : "dark"} theme`,
        group: "Appearance",
        onSelect: () => setThemePref(resolvedTheme === "dark" ? "light" : "dark"),
      },
      {
        id: "act-logout",
        label: "Sign out",
        group: "Account",
        onSelect: onLogout,
      },
    ],
    [navigate, resolvedTheme, loadSources, onLogout],
  );

  return (
    <div
      className={`app-shell ${mobileNavOpen ? "mobile-nav-open" : ""}`}
    >
      <a
        className="skip-link"
        href="#main-content"
        onClick={(e) => {
          e.preventDefault();
          headingRef.current?.focus();
        }}
      >
        Skip to content
      </a>

      <div
        className="mobile-nav-backdrop"
        onClick={() => setMobileNavOpen(false)}
        aria-hidden="true"
      />

      <aside className="sidebar" aria-label="Primary navigation">
        <div className="sidebar-top">
          <div className="sidebar-brand-row">
            <a href="#discover" aria-label="TiroKors home" className="brand-lockup" onClick={() => setMobileNavOpen(false)}>
              <BrandMark size={26} />
              <span className="brand-wordmark">TiroKors</span>
            </a>
          </div>

          <button
            type="button"
            className="cmd-trigger"
            aria-label="Open command palette"
            onClick={() => setCmdOpen(true)}
          >
            <span className="cmd-trigger-left">
              <Search size={14} />
              <span className="cmd-trigger-text">Search…</span>
            </span>
            <span className="kbd">Ctrl K</span>
          </button>

          <nav className="sidebar-nav" aria-label="Workspace">
            {PRIMARY_NAV.map((item) => {
              const Icon = item.icon;
              const isActive = section === item.id;
              const badge =
                item.id === "applications" && applications?.length
                    ? applications.length
                    : undefined;
              return (
                <a
                  key={item.id}
                  href={`#${item.id}`}
                  aria-label={item.label}
                  className={`nav-item ${isActive ? "active" : ""}`}
                  aria-current={isActive ? "page" : undefined}
                  title={item.label}
                >
                  <span className="nav-item-main">
                    <Icon size={16} strokeWidth={1.75} />
                    <span className="nav-label">{item.label}</span>
                  </span>
                  {badge !== undefined && <span className="nav-badge">{badge}</span>}
                </a>
              );
            })}
          </nav>
        </div>

        <div className="sidebar-bottom">
          <nav className="sidebar-nav" aria-label="Workspace utilities">
            {SECONDARY_NAV.map((item) => {
              const Icon = item.icon;
              const isActive = section === item.id;
              const badge =
                item.id === "notifications" && notifications?.items.length
                  ? notifications.items.length
                  : undefined;
              return (
                <a
                  key={item.id}
                  href={`#${item.id}`}
                  aria-label={item.label}
                  className={`nav-item ${isActive ? "active" : ""}`}
                  aria-current={isActive ? "page" : undefined}
                  title={item.label}
                >
                  <span className="nav-item-main">
                    <Icon size={16} strokeWidth={1.75} />
                    <span className="nav-label">{item.label}</span>
                  </span>
                  {badge !== undefined && <span className="nav-badge">{badge}</span>}
                </a>
              );
            })}
          </nav>

          <div className="sidebar-account-row">
            <div className="sidebar-user-chip">
              <span className="user-dot" aria-hidden="true">
                O
              </span>
              <span className="sidebar-user-label">Owner</span>
            </div>
            <div className="sidebar-account-actions">
              <button
                type="button"
                className="icon-btn sm"
                aria-label={`Switch to ${resolvedTheme === "light" ? "dark" : "light"} mode`}
                title={`Switch to ${resolvedTheme === "light" ? "dark" : "light"} mode`}
                onClick={() => setThemePref(resolvedTheme === "light" ? "dark" : "light")}
              >
                {resolvedTheme === "light" ? <Moon size={15} /> : <Sun size={15} />}
              </button>
              <button
                type="button"
                className="icon-btn sm"
                aria-label="Sign out"
                title="Sign out"
                onClick={onLogout}
              >
                <LogOut size={15} />
              </button>
            </div>
          </div>
        </div>
      </aside>

      <div className="workspace-main">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="icon-btn sm mobile-menu-btn"
              aria-label="Open navigation menu"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu size={16} />
            </button>
            <h1 id="page-title" ref={headingRef} tabIndex={-1} className="topbar-title">
              {currentTitle}
            </h1>
            {(section === "discover" || section === "saved") && (
              <span className="topbar-meta">
                {filters.india_only ? "India-eligible" : "All regions"}
              </span>
            )}
          </div>

          <div className="topbar-actions">
            {(section === "discover" || section === "saved") && (
              <>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => {
                    setSourcesOpen(true);
                    void loadSources();
                  }}
                >
                  <Radio size={13} />
                  Sources ({verifiedCount}/{sources.length})
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setImportOpen(true)}
                >
                  <Plus size={13} />
                  Import
                </button>
                {sources.some(s => s.provider === "aicte" && s.enabled) && (
                  <button type="button" className="btn btn-secondary btn-sm"
                    disabled={Boolean(fullSyncStatus) || !apiOnline}
                    onClick={() => void handleRunDiscovery(true)}>
                    {fullSyncStatus || "Full sync"}
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={runningDiscovery || !apiOnline}
                  onClick={() => void handleRunDiscovery()}
                >
                  {regularSearch ? "Running..." : "Run discovery"}
                </button>
              </>
            )}

            <button
              type="button"
              className="icon-btn sm mobile-notices"
              aria-label="Notifications"
              title="Notifications"
              onClick={() => navigate("notifications")}
            >
              <Bell size={15} />
            </button>
          </div>
        </header>

        {!apiOnline && (
          <div style={{ padding: "8px 20px", borderBottom: "1px solid var(--border)" }}>
            <div className="inline-alert err" role="alert">
              <span>Cannot reach the backend API. Check local services, then retry.</span>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setHealthTick((t) => t + 1)}
              >
                Retry connection
              </button>
            </div>
          </div>
        )}

        <main id="main-content" className={`main-scroll view-${section}`}>
          {section === "overview" && (
            <OverviewView
              loading={oppsLoading}
              opportunities={opportunities}
              totalOpportunities={totalOpportunities}
              applications={applications ?? []}
              analytics={analytics}
              onNavigate={(next) => {
                if (next === "discover" || next === "saved") setFilters(defaults);
                navigate(next);
              }}
              onOpenOpportunity={(id) => {
                setFilters(defaults);
                setOpenDetail(true);
                setSelectedOppId(id);
                navigate("discover");
              }}
              onOpenApplication={(id) => {
                setSelectedAppId(id);
                navigate("applications");
              }}
              onRunDiscovery={() => void handleRunDiscovery()}
              runningDiscovery={runningDiscovery}
            />
          )}

          {section === "discover" && (
            <DiscoverView
              mode="discover"
              initialShowDetail={openDetail}
              opportunities={opportunities}
              total={totalOpportunities}
              selectedId={selectedOppId}
              onSelect={setSelectedOppId}
              filters={filters}
              onFiltersChange={setFilters}
              sources={sources}
              resumesRefreshKey={resumesRefreshKey}
              loading={oppsLoading}
              error={oppsError}
              updatingId={updatingOppId}
              lastRunBanner={lastRunBanner}
              onDismissBanner={() => setLastRunBanner(null)}
              onUpdateLifecycle={(id, status) => void handleUpdateLifecycle(id, status)}
              onOpenImport={() => setImportOpen(true)}
              onRunDiscovery={() => void handleRunDiscovery()}
              runningDiscovery={runningDiscovery}
              onPrepareApplication={(opp, resumeId) =>
                setPrepareState({
                  opp,
                  existing: applications?.find((a) => a.opportunityId === opp.id),
                  resumeId,
                })
              }
            />
          )}

          {section === "saved" && (
            <SavedView
              opportunities={opportunities}
              total={totalOpportunities}
              selectedId={selectedOppId}
              onSelect={setSelectedOppId}
              filters={filters}
              onFiltersChange={setFilters}
              sources={sources}
              resumesRefreshKey={resumesRefreshKey}
              loading={oppsLoading}
              error={oppsError}
              updatingId={updatingOppId}
              onUpdateLifecycle={(id, status) => void handleUpdateLifecycle(id, status)}
              onOpenImport={() => setImportOpen(true)}
              onRunDiscovery={() => void handleRunDiscovery()}
              runningDiscovery={runningDiscovery}
              onPrepareApplication={(opp, resumeId) =>
                setPrepareState({
                  opp,
                  existing: applications?.find((a) => a.opportunityId === opp.id),
                  resumeId,
                })
              }
            />
          )}

          {section === "applications" && (
            <ApplicationsView
              applications={applications}
              analytics={analytics}
              selectedId={selectedAppId}
              onSelect={setSelectedAppId}
              onRefresh={refreshAppsAndAnalytics}
              opportunities={opportunities}
              error={appsError}
              onEditDraft={(app, opp) =>
                setPrepareState({
                  opp: opp ?? {
                    id: app.opportunityId,
                    external_id: app.opportunityId,
                    title: app.title,
                    company: app.company,
                    company_domain: null,
                    location: app.location ?? null,
                    country_code: "IN",
                    work_mode: app.workMode ?? "unknown",
                    employment_type: "Intern",
                    internship_duration: null,
                    stipend_min: app.stipendMin ?? null,
                    stipend_max: app.stipendMax ?? null,
                    currency: app.currency ?? "INR",
                    stipend_period: app.stipendPeriod ?? "month",
                    description: null,
                    required_skills: [],
                    preferred_skills: [],
                    role_category: null,
                    review_warnings: app.reviewWarnings,
                    eligibility_status: "eligible",
                    eligibility_reason: null,
                    apply_url: app.applyUrl ?? null,
                    source_url: app.applyUrl ?? null,
                    source_name: "Application draft",
                    source_provider: "manual",
                    source_key: "manual",
                    posted_at: null,
                    deadline: null,
                    first_seen_at: null,
                    last_seen_at: null,
                    listing_status: "active",
                    provenance: [],
                  },
                  existing: app,
                })
              }
            />
          )}

          {section === "interviews" && (
            <InterviewsView
              applications={applications}
              notifications={notifications}
              onOpenApplication={(id) => {
                setSelectedAppId(id);
                navigate("applications");
              }}
            />
          )}

          {section === "resumes" && <ResumesView opportunities={opportunities} />}

          {section === "analytics" && (
            <AnalyticsView
              analytics={analytics}
              applications={applications}
              error={appsError}
              onRetry={() => void refreshAppsAndAnalytics()}
            />
          )}

          {section === "notifications" && (
            <NotificationsView
              notifications={notifications}
              error={notificationsError}
              onRefresh={() => void refreshNotifications()}
            />
          )}

          {section === "settings" && (
            <SettingsView
              onPreferencesSaved={applyMatchDefaults}
              apiOnline={apiOnline}
              requestedTab={settingsSubRoute}
              themePreference={themePref}
              onChangeTheme={setThemePref}
              onToast={pushToast}
              onSessionRevoked={onSessionRevoked}
            />
          )}
        </main>
      </div>

      <ManualImportModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onImported={(opp) => void handleImported(opp)}
      />

      <SourceHealthDrawer
        open={sourcesOpen}
        sources={sources}
        lastRun={lastRun}
        loading={sourcesLoading}
        runningDiscovery={runningDiscovery}
        onClose={() => setSourcesOpen(false)}
        onRefresh={() => void loadSources()}
        onRunDiscovery={() => void handleRunDiscovery()}
      />

      <PrepareWorkflowModal
        open={Boolean(prepareState)}
        opportunity={prepareState?.opp ?? null}
        existingApplication={prepareState?.existing}
        initialResumeId={prepareState?.resumeId}
        onClose={() => {
          setPrepareState(null);
          setResumesRefreshKey((k) => k + 1);
        }}
        onSaved={(app) => {
          setSelectedAppId(app.id);
          setResumesRefreshKey((k) => k + 1);
          void refreshAppsAndAnalytics();
        }}
      />

      <CommandPalette
        open={cmdOpen}
        commands={commands}
        onClose={() => setCmdOpen(false)}
      />

      <ToastHost
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((t) => t.id !== id))}
      />
    </div>
  );
}
