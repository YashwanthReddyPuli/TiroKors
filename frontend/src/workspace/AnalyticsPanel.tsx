import { useState } from "react";
import type { WorkspaceDataState } from "./types";
import { WorkspaceSkeleton } from "./WorkspaceSkeleton";
import { WorkspaceStateBanner } from "./WorkspaceStateBanner";
import "./workspace.css";

export interface FunnelStage {
  stage: string;
  count: number;
}

export interface GroupPerformanceRow {
  key: string;
  total: number;
  applied: number;
  interviews: number;
  offers: number;
  interviewRate: number;
}

export interface AnalyticsReportView {
  totalRecords: number;
  appliedDenominator: number;
  interviewConversionRate: number;
  rejectionRate: number;
  responseRate: number;
  averageResponseTimeHours: number | null;
  lowSampleWarning: boolean;
  funnel: FunnelStage[];
  activityByDayIst: { date: string; count: number }[];
  sourcePerformance: GroupPerformanceRow[];
  resumePerformance: GroupPerformanceRow[];
}

export interface AnalyticsPanelProps {
  report: AnalyticsReportView | null;
  state?: WorkspaceDataState;
  errorMessage?: string | null;
  onRetry?: () => void;
}

export function AnalyticsPanel({
  report,
  state = report ? (report.totalRecords === 0 ? "empty" : "ready") : "unavailable",
  errorMessage,
  onRetry,
}: AnalyticsPanelProps) {
  const [showTabular, setShowTabular] = useState(false);

  return (
    <section className="tk-ws-section" aria-label="Application analytics">
      <header className="tk-ws-header">
        <div>
          <h2 className="tk-ws-title">Analytics</h2>
          <p className="tk-ws-subtitle">
            Conversion funnel, IST activity, source comparison, and resume version performance.
          </p>
        </div>
        {state === "ready" && (
          <button
            type="button"
            className="tk-ws-btn tk-ws-btn-secondary"
            aria-pressed={showTabular}
            onClick={() => setShowTabular((prev) => !prev)}
          >
            {showTabular ? "Show visual bars" : "Show accessible tables"}
          </button>
        )}
      </header>

      {state === "loading" ? (
        <WorkspaceSkeleton rows={3} label="Loading analytics" />
      ) : state !== "ready" || !report ? (
        <WorkspaceStateBanner
          state={state === "ready" ? "empty" : state}
          title={
            state === "unavailable"
              ? "Analytics not connected"
              : state === "error"
                ? "Could not load analytics"
                : "No application history yet"
          }
          description={
            errorMessage ||
            (state === "unavailable"
              ? "Analytics endpoints are awaiting backend integration."
              : "Apply to or track opportunities to view conversion rates and response metrics.")
          }
          onRetry={onRetry}
        />
      ) : (
        <>
          {report.lowSampleWarning && (
            <div className="tk-ws-alert tk-ws-alert-warn" role="status">
              Small sample size ({report.appliedDenominator} applied). Percentages may fluctuate until
              at least 5 submitted applications are recorded.
            </div>
          )}

          <div className="tk-ws-kpi-grid" role="region" aria-label="Key metrics">
            <div className="tk-ws-card">
              <span className="tk-ws-card-label">Applied</span>
              <strong className="tk-ws-kpi">{report.appliedDenominator}</strong>
            </div>
            <div className="tk-ws-card">
              <span className="tk-ws-card-label">Interview rate</span>
              <strong className="tk-ws-kpi">{Math.round(report.interviewConversionRate * 100)}%</strong>
            </div>
            <div className="tk-ws-card">
              <span className="tk-ws-card-label">Response rate</span>
              <strong className="tk-ws-kpi">{Math.round(report.responseRate * 100)}%</strong>
            </div>
            <div className="tk-ws-card">
              <span className="tk-ws-card-label">Avg response</span>
              <strong className="tk-ws-kpi">
                {report.averageResponseTimeHours != null
                  ? `${report.averageResponseTimeHours}h`
                  : "Unknown"}
              </strong>
            </div>
          </div>

          <div className="tk-ws-two-col-even">
            <div className="tk-ws-card">
              <div className="tk-ws-card-label">Conversion funnel</div>
              {showTabular ? (
                <table className="tk-ws-table">
                  <thead>
                    <tr>
                      <th scope="col">Stage</th>
                      <th scope="col">Count</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.funnel.map((row) => (
                      <tr key={row.stage}>
                        <td>{row.stage}</td>
                        <td>{row.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <div className="tk-ws-bars" role="list" aria-label="Conversion funnel bars">
                  {report.funnel.map((row) => {
                    const max = Math.max(1, ...report.funnel.map((f) => f.count));
                    const pct = Math.round((row.count / max) * 100);
                    return (
                      <div key={row.stage} className="tk-ws-bar-row" role="listitem">
                        <span className="tk-ws-bar-label">{row.stage}</span>
                        <div className="tk-ws-bar-track" aria-hidden="true">
                          <div className="tk-ws-bar-fill" style={{ width: `${pct}%` }} />
                        </div>
                        <span className="tk-ws-bar-val">{row.count}</span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="tk-ws-card">
              <div className="tk-ws-card-label">Activity (Asia/Kolkata)</div>
              {report.activityByDayIst.length === 0 ? (
                <p className="tk-ws-muted tk-ws-small">No dated activity recorded yet.</p>
              ) : (
                <table className="tk-ws-table">
                  <thead>
                    <tr>
                      <th scope="col">Date (IST)</th>
                      <th scope="col">Events</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.activityByDayIst.map((d) => (
                      <tr key={d.date}>
                        <td>{d.date}</td>
                        <td>{d.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>

          <div className="tk-ws-two-col-even">
            <div className="tk-ws-card">
              <div className="tk-ws-card-label">Source comparison</div>
              <table className="tk-ws-table">
                <thead>
                  <tr>
                    <th scope="col">Source</th>
                    <th scope="col">Applied</th>
                    <th scope="col">Interviews</th>
                    <th scope="col">Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {report.sourcePerformance.map((s) => (
                    <tr key={s.key}>
                      <td>{s.key}</td>
                      <td>{s.applied}</td>
                      <td>{s.interviews}</td>
                      <td>{Math.round(s.interviewRate * 100)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="tk-ws-card">
              <div className="tk-ws-card-label">Resume performance</div>
              <table className="tk-ws-table">
                <thead>
                  <tr>
                    <th scope="col">Resume version</th>
                    <th scope="col">Applied</th>
                    <th scope="col">Interviews</th>
                    <th scope="col">Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {report.resumePerformance.map((r) => (
                    <tr key={r.key}>
                      <td>{r.key}</td>
                      <td>{r.applied}</td>
                      <td>{r.interviews}</td>
                      <td>{Math.round(r.interviewRate * 100)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
