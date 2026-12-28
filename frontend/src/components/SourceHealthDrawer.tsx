import { useEffect, useRef, useState } from "react";
import { RefreshCw, Play, X } from "lucide-react";
import type { ConnectorHealth, DiscoveryRunResult, PolicyStatus } from "../types";
import { formatIstTimestamp } from "../utils";

const rejectionLabels: Record<string, string> = {
  non_internship: "Not an internship",
  expired: "Expired",
  role: "Role or exclusion filter",
  ineligible: "Outside India",
  needs_review: "Unclear India eligibility",
  keywords: "Missing include keywords",
  required_skills: "Required skills missing",
  location: "Location preference",
  work_mode: "Work mode preference",
  duration: "Duration preference",
  stipend: "Pay below minimum or unclear",
  malformed: "Incomplete listing",
};

interface SourceHealthDrawerProps {
  open: boolean;
  sources: ConnectorHealth[];
  lastRun: DiscoveryRunResult | null;
  loading: boolean;
  runningDiscovery: boolean;
  onClose: () => void;
  onRefresh: () => void;
  onRunDiscovery: () => void;
}

const policyLabels: Record<PolicyStatus, string> = {
  verified: "Verified",
  manual_only: "Manual only",
  unverified: "Unverified",
  unsupported: "Unsupported",
};

const policyOrder: PolicyStatus[] = ["verified", "manual_only", "unverified", "unsupported"];

export function SourceHealthDrawer({
  open,
  sources,
  lastRun,
  loading,
  runningDiscovery,
  onClose,
  onRefresh,
  onRunDiscovery,
}: SourceHealthDrawerProps) {
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const [filterQuery, setFilterQuery] = useState("");

  useEffect(() => {
    if (!open) return;
    requestAnimationFrame(() => closeButtonRef.current?.focus());
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const q = filterQuery.trim().toLowerCase();
  const visibleSources = q
    ? sources.filter(
        (s) =>
          s.display_name.toLowerCase().includes(q) ||
          s.provider.toLowerCase().includes(q) ||
          s.external_key.toLowerCase().includes(q),
      )
    : sources;

  const grouped = policyOrder
    .map((policy) => ({
      policy,
      items: visibleSources.filter((item) => item.policy_status === policy),
    }))
    .filter((group) => group.items.length > 0);

  return (
    <div
      className="backdrop drawer-host"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <aside
        className="drawer-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="sources-drawer-title"
      >
        <div className="panel-head">
          <div>
            <h2 id="sources-drawer-title" style={{ fontSize: 16, fontWeight: 600 }}>
              Source health
            </h2>
            <p style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 2 }}>
              {sources.length} configured {sources.length === 1 ? "source" : "sources"}
            </p>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={loading}
              onClick={onRefresh}
            >
              <RefreshCw size={13} />
              {loading ? "Refreshing..." : "Refresh"}
            </button>
            <button
              ref={closeButtonRef}
              type="button"
              className="icon-btn sm"
              aria-label="Close source health drawer"
              onClick={onClose}
            >
              <X size={16} />
            </button>
          </div>
        </div>

        <div className="panel-body">
          <div className="surface-panel" aria-label="Last discovery run">
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
              <span style={{ fontSize: 13.5, fontWeight: 600 }}>Last discovery run</span>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={runningDiscovery}
                onClick={onRunDiscovery}
              >
                <Play size={12} />
                {runningDiscovery ? "Running..." : "Run discovery"}
              </button>
            </div>
            {lastRun ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  Finished {formatIstTimestamp(lastRun.finished_at)}
                </span>
                <div className="detail-facts" style={{ padding: "8px 0 0", borderBottom: 0 }}>
                  <div className="fact-cell">
                    <span className="fact-label">Boards</span>
                    <span className="fact-value tabular">
                      {lastRun.sources_succeeded}/{lastRun.sources_checked} ok
                    </span>
                  </div>
                  <div className="fact-cell">
                    <span className="fact-label">Internships</span>
                    <span className="fact-value tabular">{lastRun.internships_kept}</span>
                  </div>
                  <div className="fact-cell">
                    <span className="fact-label">India-eligible</span>
                    <span className="fact-value tabular">{lastRun.india_eligible_kept}</span>
                  </div>
                  <div className="fact-cell">
                    <span className="fact-label">New / Deduped</span>
                    <span className="fact-value tabular">
                      {lastRun.created_count} / {lastRun.deduplicated_count}
                    </span>
                  </div>
                </div>
                {lastRun.rejection_counts && (
                  <details style={{ fontSize: 12.5 }}>
                    <summary style={{ cursor: "pointer", color: "var(--text-secondary)", fontWeight: 500 }}>
                      Filtering breakdown · {lastRun.raw_fetched.toLocaleString("en-IN")} raw listings
                    </summary>
                    <div
                      style={{
                        display: "grid",
                        gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
                        gap: "6px 12px",
                        marginTop: 10,
                      }}
                    >
                      {Object.entries(lastRun.rejection_counts)
                        .sort((a, b) => b[1] - a[1])
                        .map(([code, n]) => (
                          <div
                            key={code}
                            style={{
                              display: "flex",
                              justifyContent: "space-between",
                              fontSize: 12,
                              borderBottom: "1px solid var(--border-subtle)",
                              paddingBottom: 4,
                            }}
                          >
                            <span style={{ color: "var(--text-secondary)" }}>
                              {rejectionLabels[code] ?? code}
                            </span>
                            <span className="tabular">{n.toLocaleString("en-IN")}</span>
                          </div>
                        ))}
                    </div>
                  </details>
                )}
                {lastRun.errors.length > 0 && (
                  <div className="inline-alert err" role="alert">
                    <div>
                      <strong>{lastRun.errors.length} source error(s)</strong>
                      <ul style={{ paddingLeft: 16, marginTop: 4, fontSize: 12 }}>
                        {lastRun.errors.map((err, idx) => (
                          <li key={`${err.provider}-${err.external_key}-${idx}`}>
                            <code>
                              {err.provider}:{err.external_key}
                            </code>{" "}
                            — {err.message}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
                No discovery run has been executed in this session yet.
              </p>
            )}
          </div>

          <input
            type="search"
            className="input"
            aria-label="Filter sources"
            placeholder="Filter boards by name or provider..."
            value={filterQuery}
            onChange={(e) => setFilterQuery(e.target.value)}
          />

          {visibleSources.length === 0 ? (
            <p style={{ fontSize: 13, color: "var(--text-muted)", textAlign: "center", padding: 16 }}>
              No matching sources.
            </p>
          ) : (
            grouped.map(({ policy, items }) => (
              <section key={policy} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                  <span className="section-label">{policyLabels[policy]}</span>
                  <span style={{ fontSize: 12, color: "var(--text-muted)" }} className="tabular">
                    {items.length}
                  </span>
                </div>
                <div className="list-section">
                  {items.map((source) => (
                    <div
                      key={`${source.provider}:${source.external_key}`}
                      className="compact-row"
                      style={{ flexDirection: "column", alignItems: "stretch", gap: 4 }}
                    >
                      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                        <div style={{ minWidth: 0 }}>
                          <span style={{ fontWeight: 500, fontSize: 13 }}>{source.display_name}</span>
                          <span style={{ color: "var(--text-muted)", fontSize: 12, marginLeft: 8 }}>
                            {source.provider}/{source.external_key}
                          </span>
                        </div>
                        <span
                          className={`badge ${
                            source.status === "operational"
                              ? "badge-ok"
                              : source.status === "degraded"
                                ? "badge-warn"
                                : ""
                          }`}
                        >
                          {source.status}
                        </span>
                      </div>
                      <div style={{ display: "flex", gap: 12, fontSize: 12, color: "var(--text-muted)" }}>
                        <span className="tabular">{source.listings_count} listings</span>
                        <span>{source.enabled ? "Enabled" : "Disabled"}</span>
                        {source.last_success_at && <span>Synced {formatIstTimestamp(source.last_success_at)}</span>}
                      </div>
                      {source.last_error && (
                        <div style={{ fontSize: 12, color: "var(--err-fg)" }}>{source.last_error}</div>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            ))
          )}
        </div>
      </aside>
    </div>
  );
}
