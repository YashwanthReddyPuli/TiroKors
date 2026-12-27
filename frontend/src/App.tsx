import { useCallback, useEffect, useRef, useState } from "react";
import {
  checkHealth, login, logout, session,
  fetchOpportunities,
  fetchSources,
  triggerDiscoveryRun,
  updateOpportunityLifecycle,
} from "./api";
import { DiscoverView } from "./components/DiscoverView";
import { ManualImportModal } from "./components/ManualImportModal";
import { SettingsView } from "./components/SettingsView";
import { SourceHealthDrawer } from "./components/SourceHealthDrawer";
import type {
  ConnectorHealth,
  DiscoveryRunResult,
  ListingStatus,
  NormalizedOpportunity,
  OpportunityFilters,
} from "./types";

type Section = "discover" | "applications" | "resumes" | "settings";
type Health = "checking" | "online" | "offline";
type Theme = "light" | "dark";

const sections: { id: Section; label: string; icon: string }[] = [
  { id: "discover", label: "Discover", icon: "⌕" },
  { id: "applications", label: "Applications", icon: "▤" },
  { id: "resumes", label: "Resumes", icon: "▧" },
  { id: "settings", label: "Settings", icon: "⚙" },
];

const statusLabel: Record<Health, string> = {
  checking: "Checking API",
  online: "API online",
  offline: "API unavailable",
};

function currentSection(): Section {
  const candidate = window.location.hash.slice(1).toLowerCase();
  return sections.some((item) => item.id === candidate) ? (candidate as Section) : "discover";
}

function initialTheme(): Theme {
  try {
    const stored = window.localStorage.getItem("tirokors-theme");
    if (stored === "dark" || stored === "light") return stored;
    if (window.matchMedia?.("(prefers-color-scheme: dark)").matches) return "dark";
  } catch {
    // Ignore storage access issues.
  }
  return "light";
}

export default function App() {
  const [state, setState] = useState<"checking" | "locked" | "open">("checking");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const lock = () => setState("locked");
    window.addEventListener("session-ended", lock);
    session(controller.signal).then(() => {
      if (!controller.signal.aborted) setState("open");
    }).catch(() => { if (!controller.signal.aborted) lock(); });
    return () => {
      controller.abort();
      window.removeEventListener("session-ended", lock);
    };
  }, []);
  if (state === "checking") return <p role="status">Checking session…</p>;
  if (state === "open") return <Dashboard onLogout={async () => {
    try { await logout(); setState("locked"); }
    catch { window.alert("Could not confirm sign out. Check your connection."); }
  }} />;
  return <main className="owner-gate">
    <form onSubmit={async event => {
      event.preventDefault();
      const form = event.currentTarget;
      const token = String(new FormData(form).get("token") ?? "").trim();
      form.reset();
      setBusy(true);
      setError("");
      try { await login(token); setState("open"); }
      catch (e) { setError(e instanceof Error ? e.message : "Sign in failed"); }
      finally { setBusy(false); }
    }}>
      <strong>TiroKors</strong>
      <h1>Open your workspace</h1>
      <label htmlFor="token">Owner token</label>
      <input id="token" type="password" name="token" required autoComplete="off" />
      <small>Use the OWNER_TOKEN configured in your local .env file.</small>
      {error && <p role="alert">{error}</p>}
      <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
    </form>
  </main>;
}

function Dashboard({onLogout}: {onLogout: () => void}) {
  const [section, setSection] = useState<Section>(currentSection);
  const [theme, setTheme] = useState<Theme>(initialTheme);
  const [health, setHealth] = useState<Health>("checking");
  const [checkCount, setCheckCount] = useState(0);

  const [filters, setFilters] = useState<OpportunityFilters>({
    q: "",
    role: "",
    location: "",
    work_mode: "",
    source: "",
    status: "",
    india_only: true,
    sort: "newest",
  });

  const [opportunities, setOpportunities] = useState<NormalizedOpportunity[]>([]);
  const [totalOpportunities, setTotalOpportunities] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [oppsLoading, setOppsLoading] = useState(false);
  const [oppsError, setOppsError] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  const [sources, setSources] = useState<ConnectorHealth[]>([]);
  const [lastRun, setLastRun] = useState<DiscoveryRunResult | null>(null);
  const [sourcesLoading, setSourcesLoading] = useState(false);
  const [runningDiscovery, setRunningDiscovery] = useState(false);
  const [lastRunBanner, setLastRunBanner] = useState<DiscoveryRunResult | null>(null);

  const [importOpen, setImportOpen] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);

  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem("tirokors-theme", theme);
    } catch {
      // Ignore storage access issues.
    }
  }, [theme]);

  useEffect(() => {
    const onHashChange = () => {
      setSection(currentSection());
      requestAnimationFrame(() => heading.current?.focus());
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timeout = window.setTimeout(() => controller.abort(), 5000);
    setHealth("checking");

    checkHealth(controller.signal)
      .then(() => {
        if (active) setHealth("online");
      })
      .catch(() => {
        if (active) setHealth("offline");
      })
      .finally(() => {
        window.clearTimeout(timeout);
      });

    return () => {
      active = false;
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [checkCount]);

  const loadSources = useCallback(async (signal?: AbortSignal) => {
    setSourcesLoading(true);
    try {
      const data = await fetchSources(signal);
      setSources(data.items);
      setLastRun(data.last_run);
    } catch (err) {
      if (!(err instanceof DOMException && err.name === "AbortError")) {
        // Keep existing sources if transient error.
      }
    } finally {
      setSourcesLoading(false);
    }
  }, []);

  const loadOpportunities = useCallback(
    async (activeFilters: OpportunityFilters, signal?: AbortSignal) => {
      setOppsLoading(true);
      setOppsError(null);
      try {
        const data = await fetchOpportunities(activeFilters, signal);
        setOpportunities(data.items);
        setTotalOpportunities(data.total);
        setSelectedId((prev) => {
          if (prev && data.items.some((item) => item.id === prev)) return prev;
          return data.items[0]?.id ?? null;
        });
      } catch (err) {
        if (!(err instanceof DOMException && err.name === "AbortError")) {
          setOppsError(
            err instanceof Error ? err.message : "Failed to load opportunities.",
          );
        }
      } finally {
        setOppsLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    if (section !== "discover") return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void loadOpportunities(filters, controller.signal);
    }, filters.q ? 180 : 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [section, filters, loadOpportunities, checkCount]);

  useEffect(() => {
    const controller = new AbortController();
    void loadSources(controller.signal);
    return () => controller.abort();
  }, [loadSources, checkCount]);

  const handleRunDiscovery = async () => {
    setRunningDiscovery(true);
    setOppsError(null);
    try {
      const result = await triggerDiscoveryRun();
      setLastRun(result);
      setLastRunBanner(result);
      await Promise.all([loadOpportunities(filters), loadSources()]);
    } catch (err) {
      setOppsError(err instanceof Error ? err.message : "Discovery run failed.");
    } finally {
      setRunningDiscovery(false);
    }
  };

  const handleUpdateLifecycle = async (
    id: string,
    status: Extract<ListingStatus, "active" | "saved" | "dismissed">,
  ) => {
    setUpdatingId(id);
    setOppsError(null);
    try {
      const updated = await updateOpportunityLifecycle(id, status);
      setOpportunities((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      );
      if (filters.status && filters.status !== updated.listing_status) {
        await loadOpportunities(filters);
      }
    } catch (err) {
      setOppsError(
        err instanceof Error ? err.message : "Failed to update listing status.",
      );
    } finally {
      setUpdatingId(null);
    }
  };

  const handleImported = async (created: NormalizedOpportunity) => {
    await loadOpportunities(filters);
    if (created.id) setSelectedId(created.id);
    void loadSources();
  };

  const verifiedCount = sources.filter((s) => s.policy_status === "verified").length;

  return (
    <div className="app">
      <a
        className="skip-link"
        href="#main"
        onClick={(event) => {
          event.preventDefault();
          heading.current?.focus();
        }}
      >
        Skip to content
      </a>

      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            T
          </span>
          <span>TiroKors</span>
        </div>

        <nav aria-label="Workspace">
          {sections.map((item) => (
            <a
              key={item.id}
              href={"#" + item.id}
              className={"nav-item" + (item.id === section ? " active" : "")}
              aria-current={item.id === section ? "page" : undefined}
            >
              <span className="nav-icon" aria-hidden="true">
                {item.icon}
              </span>
              <span>{item.label}</span>
            </a>
          ))}
        </nav>

        <div className="sidebar-footer">
          <span className="quiet">India · AI & Data Internships</span>
          <span className="quiet version">Local workspace · v0.2.0</span>
        </div>
      </aside>

      <main id="main" className="main">
        <header className="topbar">
          <div className="topbar-left">
            <h1 id="page-title" ref={heading} tabIndex={-1} className="topbar-title">
              {sections.find((s) => s.id === section)?.label}
            </h1>
            {section === "discover" && (
              <span className="scope">
                {filters.india_only ? "India-eligible" : "All regions"}
              </span>
            )}
          </div>

          <div className="topbar-actions">
            {section === "discover" && (
              <>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => {
                    setSourcesOpen(true);
                    void loadSources();
                  }}
                >
                  Sources ({verifiedCount}/{sources.length})
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => setImportOpen(true)}
                >
                  + Import
                </button>
                <button
                  type="button"
                  className="primary"
                  disabled={runningDiscovery || health === "offline"}
                  onClick={handleRunDiscovery}
                >
                  {runningDiscovery ? "Running..." : "Run discovery"}
                </button>
              </>
            )}

            <div className="connection">
              <span className={"status " + health} role="status" aria-live="polite">
                <span className="status-dot" />
                {statusLabel[health]}
              </span>
              <button
                type="button"
                className="secondary"
                disabled={health === "checking"}
                onClick={() => setCheckCount((value) => value + 1)}
              >
                Check API
              </button>
            </div>

            <button
              type="button"
              className="secondary"
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
              onClick={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
            >
              {theme === "light" ? "☾ Dark" : "☀ Light"}
            </button>
            <button className="secondary" onClick={onLogout}>Sign out</button>
          </div>
        </header>

        {health === "offline" && (
          <div className="page-alert-wrap">
            <div className="alert" role="alert">
              Cannot reach the backend API. Check that local services are running, then click Check
              API.
            </div>
          </div>
        )}

        {section === "discover" && (
          <DiscoverView
            opportunities={opportunities}
            total={totalOpportunities}
            selectedId={selectedId}
            onSelect={setSelectedId}
            filters={filters}
            onFiltersChange={setFilters}
            sources={sources}
            loading={oppsLoading}
            error={oppsError}
            updatingId={updatingId}
            lastRunBanner={lastRunBanner}
            onDismissBanner={() => setLastRunBanner(null)}
            onUpdateLifecycle={handleUpdateLifecycle}
            onOpenImport={() => setImportOpen(true)}
            onRunDiscovery={handleRunDiscovery}
            runningDiscovery={runningDiscovery}
          />
        )}

        {section === "applications" && (
          <section className="page" aria-label="Applications">
            <section className="panel">
              <header className="panel-header">
                <h2>Application tracker</h2>
                <span className="tag">Awaiting TK-07</span>
              </header>
              <div className="empty">
                <span className="empty-mark" aria-hidden="true">
                  ▤
                </span>
                <h3>Application workflow is not connected yet</h3>
                <p>
                  Human-approved application packets, one-time submission confirmation, and status
                  tracking will appear here once the application backend workflow (TK-07) is
                  implemented.
                </p>
              </div>
            </section>
          </section>
        )}

        {section === "resumes" && (
          <section className="page" aria-label="Resumes">
            <section className="panel">
              <header className="panel-header">
                <h2>Resumes & role matching</h2>
                <span className="tag">Awaiting TK-06 / TK-08</span>
              </header>
              <div className="empty">
                <span className="empty-mark" aria-hidden="true">
                  ▧
                </span>
                <h3>Resume management is not connected yet</h3>
                <p>
                  Base resume upload, role-specific tailoring, and match scoring will appear here
                  once the resume & matching backend endpoints (TK-06 / TK-08) are implemented.
                </p>
              </div>
            </section>
          </section>
        )}

        {section === "settings" && (
          <section className="page" aria-label="Settings">
            <SettingsView apiOnline={health === "online"} />
          </section>
        )}
      </main>

      <ManualImportModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onImported={handleImported}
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
    </div>
  );
}
