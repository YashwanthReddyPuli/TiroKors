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
    ? Object.entries(analytics.by_status).filter(([,count])=>count>0).map(([stage, count]) => ({ stage, count }))
    : [];
  const activityEntries = analytics
    ? Object.entries(analytics.summary.applications_per_day).sort(([a],[b])=>a.localeCompare(b)).map(([date, count]) => ({
        date,
        count,
      }))
    : [];
  const maxFunnel = Math.max(1, ...funnelEntries.map((f) => f.count));
  const recentDays = activityEntries.slice(-14);
  const maxDay = Math.max(1, ...recentDays.map((d) => d.count));
  const points = recentDays.map(({count}, index) =>
    [index + 0.5, 104 - (count / maxDay) * 104].join(",")
  ).join(" ");

  return (
    <div className="page-wrap">
      <div className="page-header" style={{ alignItems: "center" }}>
        <h2 className="page-heading">Application performance</h2>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            aria-pressed={tabular}
            onClick={() => setTabular((v) => !v)}
          >
            {tabular ? "Show charts" : "Show tables"}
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
            <div className="quiet-note" role="status">
              Based on {analytics.summary.applied_denominator} submitted. Rates may change quickly.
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
              <span className="kpi-sub">Of submissions</span>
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
                  : "—"}
              </strong>
              <span className="kpi-sub">After submission</span>
            </div>
          </section>

          <div className="overview-grid">
            <section className="surface-panel" aria-label="Current stages">
              <span style={{ fontSize: 13.5, fontWeight: 600 }}>Current stages</span>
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
              <span style={{ fontSize: 13.5, fontWeight: 600 }}>Submissions by day · IST</span>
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
                <div className="daily-chart" role="group" aria-label="Most recent 14 submission dates">
                  <div className="trend" style={{ minWidth: recentDays.length * 54 }}>
                    <svg viewBox={`0 0 ${recentDays.length} 104`} preserveAspectRatio="none" aria-hidden="true">
                      {[0, 52, 104].map(y => (
                        <line key={y} x1="0" x2={recentDays.length} y1={y} y2={y}
                          stroke="var(--border)" strokeDasharray="4 5" vectorEffect="non-scaling-stroke" />
                      ))}
                      <polygon points={`0.5,104 ${points} ${recentDays.length - 0.5},104`}
                        fill="currentColor" opacity=".1" />
                      <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2"
                        strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
                    </svg>
                    {recentDays.map(({date,count}) => (
                      <div key={date} className="trend-day" title={date+" · "+count}>
                        <b style={{bottom: 33 + count / maxDay * 104}}>{count}</b>
                        <time dateTime={date}>{new Date(date+"T00:00:00Z").toLocaleDateString("en-IN",{timeZone:"Asia/Kolkata",day:"numeric",month:"short"})}</time>
                      </div>
                    ))}
                  </div>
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
