import { useState } from "react";
import { BarChart3, Download } from "lucide-react";
import { EmptyState } from "../components/ui/EmptyState";
import { PageSkeleton } from "../components/ui/Skeleton";
import type { AnalyticsSummaryResponse, BackendApplicationRow } from "../types";

interface AnalyticsViewProps {
  analytics: AnalyticsSummaryResponse | null;
  applications: BackendApplicationRow[] | null;
  error: string;
  onRetry: () => void;
}

export function AnalyticsView({
  analytics,
  applications,
  error,
  onRetry,
}: AnalyticsViewProps) {
  const [tabular, setTabular] = useState(false);

  if (!analytics && !error) {
    return (
      <div className="page-wrap">
        <PageSkeleton rows={4} />
      </div>
    );
  }

  const funnelEntries = analytics
    ? Object.entries(analytics.by_status).map(([stage, count]) => ({ stage, count }))
    : [];
  const activityEntries = analytics
    ? Object.entries(analytics.summary.applications_per_day).map(([date, count]) => ({
        date,
        count,
      }))
    : [];
  const maxFunnel = Math.max(1, ...funnelEntries.map((f) => f.count));
  const maxDay = Math.max(1, ...activityEntries.map((d) => d.count));

  return (
    <div className="page-wrap">
      <div className="page-header" style={{ alignItems: "center" }}>
        <p className="page-subheading" style={{ marginTop: 0 }}>
          Conversion rates, response timing, and source performance derived from recorded history.
        </p>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            aria-pressed={tabular}
            onClick={() => setTabular((v) => !v)}
          >
            {tabular ? "Visual bars" : "Accessible tables"}
          </button>
          <a className="btn btn-secondary btn-sm" href="/api/v1/analytics?format=csv" download>
            <Download size={13} /> Export CSV
          </a>
          <a className="btn btn-secondary btn-sm" href="/api/v1/analytics?format=json" download>
            <Download size={13} /> Export JSON
          </a>
        </div>
      </div>

      {error && (
        <div className="inline-alert err" role="alert">
          <span>{error}</span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
            Retry
          </button>
        </div>
      )}

      {!analytics || analytics.total === 0 ? (
        <div className="list-section">
          <EmptyState
            icon={<BarChart3 size={18} />}
            title="No application history yet"
            description="Track applications in TiroKors to see your conversion funnel, response rates, and source effectiveness."
            actions={
              <a href="#discover" className="btn btn-primary">
                Discover internships
              </a>
            }
          />
        </div>
      ) : (
        <>
          {analytics.summary.applied_denominator < 5 && (
            <div className="inline-alert warn" role="status">
              Small sample size ({analytics.summary.applied_denominator} submitted). Percentages stabilize once 5 or more submissions are recorded.
            </div>
          )}

          <section className="kpi-strip" aria-label="Application KPIs">
            <div className="kpi-cell">
              <span className="kpi-label">Submitted applications</span>
              <strong className="kpi-value">{analytics.summary.applied_denominator}</strong>
              <span className="kpi-sub">{analytics.total} total tracked</span>
            </div>
            <div className="kpi-cell">
              <span className="kpi-label">Response rate</span>
              <strong className="kpi-value">
                {Math.round(analytics.summary.response_rate * 100)}%
              </strong>
              <span className="kpi-sub">Excluding unsubmitted drafts</span>
            </div>
            <div className="kpi-cell">
              <span className="kpi-label">Interview conversion</span>
              <strong className="kpi-value">
                {Math.round(analytics.summary.interview_conversion_rate * 100)}%
              </strong>
              <span className="kpi-sub">{analytics.by_status.offer ?? 0} offers</span>
            </div>
            <div className="kpi-cell">
              <span className="kpi-label">Average response</span>
              <strong className="kpi-value">
                {analytics.summary.average_response_time_hours != null
                  ? `${analytics.summary.average_response_time_hours}h`
                  : "Unknown"}
              </strong>
              <span className="kpi-sub">From confirmed submission</span>
            </div>
          </section>

          <div className="overview-grid">
            <section className="surface-panel" aria-label="Application funnel">
              <span style={{ fontSize: 13.5, fontWeight: 600 }}>Application funnel</span>
              {tabular ? (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Stage</th>
                      <th scope="col">Count</th>
                    </tr>
                  </thead>
                  <tbody>
                    {funnelEntries.map((row) => (
                      <tr key={row.stage}>
                        <td>{row.stage.replace("_", " ")}</td>
                        <td className="tabular">{row.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {funnelEntries.map((row) => (
                    <div
                      key={row.stage}
                      style={{ display: "grid", gridTemplateColumns: "110px 1fr 36px", alignItems: "center", gap: 10 }}
                    >
                      <span style={{ fontSize: 12.5, color: "var(--text-secondary)", textTransform: "capitalize" }}>
                        {row.stage.replace("_", " ")}
                      </span>
                      <div
                        style={{
                          height: 8,
                          borderRadius: 4,
                          background: "var(--surface-elevated)",
                          overflow: "hidden",
                        }}
                      >
                        <div
                          style={{
                            width: `${Math.round((row.count / maxFunnel) * 100)}%`,
                            height: "100%",
                            background: "var(--accent)",
                            borderRadius: 4,
                          }}
                        />
                      </div>
                      <span style={{ fontSize: 12.5, textAlign: "right" }} className="tabular">
                        {row.count}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="surface-panel" aria-label="Application activity over time">
              <span style={{ fontSize: 13.5, fontWeight: 600 }}>Activity over time (IST)</span>
              {activityEntries.length === 0 ? (
                <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
                  No dated activity recorded yet.
                </p>
              ) : tabular ? (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Date (IST)</th>
                      <th scope="col">Events</th>
                    </tr>
                  </thead>
                  <tbody>
                    {activityEntries.map((d) => (
                      <tr key={d.date}>
                        <td className="tabular">{d.date}</td>
                        <td className="tabular">{d.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div
                  style={{
                    display: "flex",
                    alignItems: "flex-end",
                    gap: 14,
                    height: 140,
                    paddingTop: 12,
                    borderBottom: "1px solid var(--border)",
                    paddingBottom: 6,
                  }}
                >
                  {activityEntries.slice(-14).map((d) => {
                    const h = Math.max(12, Math.round((d.count / maxDay) * 88));
                    return (
                      <div
                        key={d.date}
                        title={`${d.date}: ${d.count} event(s)`}
                        style={{
                          width: 34,
                          display: "flex",
                          flexDirection: "column",
                          alignItems: "center",
                          gap: 4,
                        }}
                      >
                        <span style={{ fontSize: 11, color: "var(--text-muted)" }} className="tabular">
                          {d.count}
                        </span>
                        <div
                          style={{
                            width: 24,
                            height: h,
                            background: "var(--accent)",
                            borderRadius: "4px 4px 2px 2px",
                          }}
                        />
                        <span style={{ fontSize: 10.5, color: "var(--text-muted)" }} className="tabular">
                          {d.date.slice(5)}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </div>

          <div className="overview-grid">
            <section className="list-section" aria-label="Source effectiveness">
              <div className="list-section-head">
                <span className="list-section-title">Source effectiveness</span>
              </div>
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Source</th>
                    <th scope="col">Applied</th>
                    <th scope="col">Interviews</th>
                    <th scope="col">Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {analytics.summary.source_performance.length === 0 ? (
                    <tr>
                      <td colSpan={4} style={{ color: "var(--text-muted)" }}>
                        No source breakdown available yet.
                      </td>
                    </tr>
                  ) : (
                    analytics.summary.source_performance.map((s) => (
                      <tr key={s.key}>
                        <td>{s.key}</td>
                        <td className="tabular">{s.applied}</td>
                        <td className="tabular">{s.interviews}</td>
                        <td className="tabular">{Math.round(s.interview_rate * 100)}%</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </section>

            <section className="list-section" aria-label="Role & resume performance">
              <div className="list-section-head">
                <span className="list-section-title">Role & resume distribution</span>
              </div>
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Group</th>
                    <th scope="col">Applied</th>
                    <th scope="col">Interviews</th>
                    <th scope="col">Offers</th>
                  </tr>
                </thead>
                <tbody>
                  {analytics.summary.role_performance.map((r) => (
                    <tr key={`role-${r.key}`}>
                      <td>Role · {r.key}</td>
                      <td className="tabular">{r.applied}</td>
                      <td className="tabular">{r.interviews}</td>
                      <td className="tabular">{r.offers}</td>
                    </tr>
                  ))}
                  {analytics.summary.resume_version_performance.map((r) => {
                    const label =
                      applications?.find((a) => a.selectedResumeVersionId === r.key)
                        ?.selectedResumeLabel ?? r.key.slice(0, 6);
                    return (
                      <tr key={`res-${r.key}`}>
                        <td>Resume · {label}</td>
                        <td className="tabular">{r.applied}</td>
                        <td className="tabular">{r.interviews}</td>
                        <td className="tabular">{r.offers}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
