import { useEffect, useRef } from "react";
import type { ConnectorHealth, DiscoveryRunResult, PolicyStatus } from "../types";
import { formatIstTimestamp } from "../utils";

const rejectionLabels:Record<string,string> = {
  non_internship:"Not an internship", expired:"Expired", role:"Role or exclusion filter",
  ineligible:"Outside India", needs_review:"Unclear India eligibility", keywords:"Missing include keywords",
  required_skills:"Required skills missing", location:"Location preference", work_mode:"Work mode preference",
  duration:"Duration preference", stipend:"Pay below minimum or unclear", malformed:"Incomplete listing"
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
  unverified: "Unverified",
  manual_only: "Manual only",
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

  const grouped = policyOrder
    .map((policy) => ({
      policy,
      items: sources.filter((item) => item.policy_status === policy),
    }))
    .filter((group) => group.items.length > 0);

  return (
    <div
      className="drawer-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <aside
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="sources-drawer-title"
      >
        <header className="drawer-header">
          <div>
            <h2 id="sources-drawer-title">Source health & policy</h2>
            <p className="quiet">
              {sources.length} configured {sources.length === 1 ? "source" : "sources"}
            </p>
          </div>
          <div className="drawer-actions">
            <button type="button" className="secondary" disabled={loading} onClick={onRefresh}>
              {loading ? "Refreshing..." : "Refresh"}
            </button>
            <button
              ref={closeButtonRef}
              type="button"
              className="icon-button"
              aria-label="Close source health drawer"
              onClick={onClose}
            >
              ✕
            </button>
          </div>
        </header>

        <div className="drawer-body">
          <section className="run-summary-card" aria-label="Last discovery run">
            <div className="run-summary-head">
              <h3>Last discovery run</h3>
              <button
                type="button"
                className="primary small"
                disabled={runningDiscovery}
                onClick={onRunDiscovery}
              >
                {runningDiscovery ? "Running..." : "Run discovery"}
              </button>
            </div>
            {lastRun ? (
              <div className="run-metrics">
                <p className="quiet">Finished {formatIstTimestamp(lastRun.finished_at)}</p>
                <dl className="metric-grid">
                  <div>
                    <dt>Sources</dt>
                    <dd>
                      {lastRun.sources_succeeded}/{lastRun.sources_checked} ok
                    </dd>
                  </div>
                  <div>
                    <dt>Internships</dt>
                    <dd>{lastRun.internships_kept}</dd>
                  </div>
                  <div>
                    <dt>India-eligible</dt>
                    <dd>{lastRun.india_eligible_kept}</dd>
                  </div>
                  <div>
                    <dt>Created / Deduped</dt>
                    <dd>
                      {lastRun.created_count} / {lastRun.deduplicated_count}
                    </dd>
                  </div>
                </dl>
                {lastRun.rejection_counts && <details>
                  <summary>Why listings were filtered · {lastRun.raw_fetched.toLocaleString("en-IN")} checked</summary>
                  <dl className="metric-grid">
                    {Object.entries(lastRun.rejection_counts).sort((a,b)=>b[1]-a[1]).map(([code,n]) =>
                      <div key={code}><dt>{rejectionLabels[code] ?? code}</dt><dd>{n.toLocaleString("en-IN")}</dd></div>
                    )}
                  </dl>
                  <small>Counts show the first filter that excluded each posting. Matches are deduplicated afterwards.</small>
                </details>}
                {lastRun.errors.length > 0 && (
                  <div className="run-errors" role="alert">
                    <strong>{lastRun.errors.length} source error(s):</strong>
                    <ul>
                      {lastRun.errors.map((err, idx) => (
                        <li key={`${err.provider}-${err.external_key}-${idx}`}>
                          <code>{err.provider}:{err.external_key}</code> — {err.message}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ) : (
              <p className="quiet">No discovery run has been executed in this session yet.</p>
            )}
          </section>

          {sources.length === 0 ? (
            <div className="empty compact">
              <p>No source telemetry available. Check that the backend API is online.</p>
            </div>
          ) : (
            grouped.map(({ policy, items }) => (
              <section key={policy} className="source-group">
                <header className="source-group-head">
                  <span className={`pill policy-${policy}`}>{policyLabels[policy]}</span>
                  <span className="quiet">{items.length}</span>
                </header>
                <ul className="source-list">
                  {items.map((source) => (
                    <li
                      key={`${source.provider}:${source.external_key}`}
                      className="source-card"
                    >
                      <div className="source-card-top">
                        <div>
                          <strong>{source.display_name}</strong>
                          <span className="source-key">
                            {source.provider} · {source.external_key}
                          </span>
                        </div>
                        <span className={`pill health-${source.status}`}>{source.status}</span>
                      </div>
                      <div className="source-meta">
                        <span>Method: {source.integration_method}</span>
                        <span>Listings: {source.listings_count}</span>
                        <span>{source.enabled ? "Enabled" : "Disabled"}</span>
                      </div>
                      <p className="quiet small-note">{source.rate_limit_note}</p>
                      {source.last_success_at && (
                        <p className="quiet small-note">
                          Last success: {formatIstTimestamp(source.last_success_at)}
                        </p>
                      )}
                      {source.last_error && (
                        <p className="source-error">{source.last_error}</p>
                      )}
                    </li>
                  ))}
                </ul>
              </section>
            ))
          )}
        </div>
      </aside>
    </div>
  );
}
