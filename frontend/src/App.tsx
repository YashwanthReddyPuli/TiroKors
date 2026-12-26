import { useEffect, useRef, useState } from "react";

type Section = "discover" | "applications" | "resumes" | "settings";
type Health = "checking" | "online" | "offline";

const sections: { id: Section; label: string; icon: string }[] = [
  { id: "discover", label: "Discover", icon: "⌕" },
  { id: "applications", label: "Applications", icon: "▤" },
  { id: "resumes", label: "Resumes", icon: "▧" },
  { id: "settings", label: "Settings", icon: "⚙" },
];

const content: Record<Section, { title: string; subtitle: string; empty: string; details: string }> = {
  discover: {
    title: "Discover",
    subtitle: "Find relevant AI and data internships in India.",
    empty: "Discovery isn't connected yet",
    details: "The foundation is ready for source connectors. No live listings are shown until discovery is implemented.",
  },
  applications: {
    title: "Applications",
    subtitle: "Review and track your internship applications.",
    empty: "Application tracking isn't available yet",
    details: "The application workflow and approval controls will be connected here.",
  },
  resumes: {
    title: "Resumes",
    subtitle: "Manage role-specific documents and resume versions.",
    empty: "Resume management isn't available yet",
    details: "Resume upload, analysis and tailoring will be connected here.",
  },
  settings: {
    title: "Settings",
    subtitle: "Manage source connections, preferences and integrations.",
    empty: "Preferences aren't connected yet",
    details: "Search preferences, AI providers and notification configuration will be enabled as their APIs are implemented.",
  },
};

const statusLabel: Record<Health, string> = {
  checking: "Checking API",
  online: "API online",
  offline: "API unavailable",
};

function currentSection(): Section {
  const candidate = window.location.hash.slice(1).toLowerCase();
  return sections.some((item) => item.id === candidate) ? candidate as Section : "discover";
}

export default function App() {
  const [section, setSection] = useState<Section>(currentSection);
  const [health, setHealth] = useState<Health>("checking");
  const [checkCount, setCheckCount] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const page = content[section];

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
    async function check() {
      try {
        const response = await fetch("/api/v1/health", { signal: controller.signal, cache: "no-store" });
        // Require JSON to avoid misreporting an SPA fallback as a successful API.
        if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
          throw new Error("API did not return a healthy JSON response");
        }
        const data: unknown = await response.json();
        if (!data || typeof data !== "object" || !("status" in data) || data.status !== "ok") {
          throw new Error("API status was not ok");
        }
        if (active) setHealth("online");
      } catch {
        if (active) setHealth("offline");
      } finally {
        window.clearTimeout(timeout);
      }
    }
    void check();
    return () => {
      active = false;
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [checkCount]);

  return (
    <div className="app">
      <a className="skip-link" href="#main" onClick={(event) => { event.preventDefault(); heading.current?.focus(); }}>Skip to content</a>
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark" aria-hidden="true">T</span><span>TiroKors</span></div>
        <nav aria-label="Workspace">
          {sections.map((item) => (
            <a key={item.id} href={"#" + item.id} className={"nav-item" + (item.id === section ? " active" : "")} aria-current={item.id === section ? "page" : undefined}>
              <span className="nav-icon" aria-hidden="true">{item.icon}</span><span>{item.label}</span>
            </a>
          ))}
        </nav>
        <div className="sidebar-footer">
          <span className="quiet">Local workspace</span>
          <span className="quiet version">Foundation · v0.1.0</span>
        </div>
      </aside>
      <main id="main" className="main">
        <header className="topbar">
          <span className="workspace-label">Workspace</span>
          <div className="connection">
            <span className={"status " + health} role="status" aria-live="polite"><span className="status-dot" />{statusLabel[health]}</span>
            <button className="secondary" disabled={health === "checking"} onClick={() => setCheckCount((value) => value + 1)}>Check API</button>
          </div>
        </header>
        <section className="page" aria-labelledby="page-title">
          <div className="page-head">
            <div>
              <h1 id="page-title" ref={heading} tabIndex={-1}>{page.title}</h1>
              <p>{page.subtitle}</p>
            </div>
            {section === "discover" && <span className="scope">India · Internships</span>}
          </div>
          {health === "offline" && (
            <div className="alert" role="alert">Cannot reach the backend API. Check that the local services are running, then check the API again.</div>
          )}
          <section className="panel" aria-label={page.title}>
            <header className="panel-header">
              <h2>{section === "discover" ? "Opportunity inbox" : page.title}</h2>
              <span className="tag">Not connected</span>
            </header>
            <div className="empty">
              <span className="empty-mark" aria-hidden="true">{sections.find((item) => item.id === section)?.icon}</span>
              <h3>{page.empty}</h3>
              <p>{page.details}</p>
            </div>
          </section>
        </section>
      </main>
    </div>
  );
}
