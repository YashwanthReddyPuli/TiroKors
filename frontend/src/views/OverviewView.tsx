import { ArrowRight, Calendar, Clock, Compass, Sparkles } from "lucide-react";
import { CompanyAvatar } from "../components/ui/CompanyAvatar";
import { EmptyState } from "../components/ui/EmptyState";
import { PageSkeleton } from "../components/ui/Skeleton";
import type {
  AnalyticsSummaryResponse,
  BackendApplicationRow,
  NormalizedOpportunity,
  SectionId,
} from "../types";
import { formatCompactStipend, formatIstShortDate } from "../utils";
import { formatIstDateTime } from "../workspace";

interface OverviewViewProps {
  loading: boolean;
  opportunities: NormalizedOpportunity[];
  totalOpportunities: number;
  applications: BackendApplicationRow[];
  analytics: AnalyticsSummaryResponse | null;
  onNavigate: (section: SectionId) => void;
  onOpenOpportunity: (id: string) => void;
  onOpenApplication: (id: string) => void;
  onRunDiscovery: () => void;
  runningDiscovery: boolean;
}

export function OverviewView({
  loading,
  opportunities,
  totalOpportunities,
  applications,
  analytics,
  onNavigate,
  onOpenOpportunity,
  onOpenApplication,
  onRunDiscovery,
  runningDiscovery,
}: OverviewViewProps) {
  if (loading && opportunities.length === 0 && applications.length === 0) {
    return (
      <div className="page-wrap">
        <PageSkeleton rows={4} />
      </div>
    );
  }

  const activeApps = applications.filter(
    (a) => !["rejected", "withdrawn", "failed"].includes(a.status),
  );
  const upcomingInterviews = applications
    .filter((a) => a.status === "interview" || Boolean(a.interviewAt))
    .sort((a, b) => (a.interviewAt ?? "").localeCompare(b.interviewAt ?? ""));
  const dueFollowUps = applications.filter(
    (a) => analytics?.due.includes(a.id) || Boolean(a.followUpDueAt),
  );
  const needsApproval = applications.filter(
    (a) => a.status === "prepared" || a.status === "needs_review",
  );
  const recentOpps = opportunities.slice(0, 5);
  const upcomingDeadlines = opportunities
    .filter((o) => Boolean(o.deadline))
    .sort((a, b) => (a.deadline ?? "").localeCompare(b.deadline ?? ""))
    .slice(0, 4);
  const recentApps = applications.slice(0, 5);

  const hasAnyData = opportunities.length > 0 || applications.length > 0;

  return (
    <div className="page-wrap">
      <div className="page-header" style={{ alignItems: "center" }}>
        <p className="page-subheading" style={{ marginTop: 0 }}>
          Daily summary of relevant internships, approvals, interviews, and follow-ups.
        </p>
        <div style={{ display: "flex", gap: 8 }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => onNavigate("discover")}
          >
            Open Discover
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={runningDiscovery}
            onClick={onRunDiscovery}
          >
            {runningDiscovery ? "Running..." : "Run discovery"}
          </button>
        </div>
      </div>

      <section className="kpi-strip" aria-label="Workspace summary">
        <div className="kpi-cell">
          <span className="kpi-label">Eligible internships</span>
          <strong className="kpi-value">{totalOpportunities}</strong>
          <span className="kpi-sub">
            {opportunities.filter((o) => o.listing_status === "saved").length} saved in shortlist
          </span>
        </div>
        <div className="kpi-cell">
          <span className="kpi-label">Active applications</span>
          <strong className="kpi-value">{activeApps.length}</strong>
          <span className="kpi-sub">{needsApproval.length} awaiting review or approval</span>
        </div>
        <div className="kpi-cell">
          <span className="kpi-label">Upcoming interviews</span>
          <strong className="kpi-value">{upcomingInterviews.length}</strong>
          <span className="kpi-sub">All times in IST</span>
        </div>
        <div className="kpi-cell">
          <span className="kpi-label">Pending follow-ups</span>
          <strong className="kpi-value">{dueFollowUps.length}</strong>
          <span className="kpi-sub">
            {analytics?.due.length ?? 0} currently due
          </span>
        </div>
      </section>

      {!hasAnyData ? (
        <div className="list-section">
          <EmptyState
            icon={<Compass size={18} />}
            title="Your workspace is ready"
            description="Run your first India-eligible internship scan or import a listing manually to start matching your resume."
            actions={
              <button
                type="button"
                className="btn btn-primary"
                disabled={runningDiscovery}
                onClick={onRunDiscovery}
              >
                {runningDiscovery ? "Running..." : "Run discovery"}
              </button>
            }
          />
        </div>
      ) : (
        <div className="overview-grid">
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <section className="list-section" aria-label="Today's priorities">
              <div className="list-section-head">
                <span className="list-section-title">Today's priorities</span>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }} className="tabular">
                  {needsApproval.length + upcomingInterviews.length + dueFollowUps.length} items
                </span>
              </div>
              {needsApproval.length === 0 && upcomingInterviews.length === 0 && dueFollowUps.length === 0 ? (
                <div style={{ padding: "18px 16px", fontSize: 13, color: "var(--text-muted)" }}>
                  No urgent approvals, interviews, or follow-ups due today.
                </div>
              ) : (
                <>
                  {needsApproval.slice(0, 3).map((app) => (
                    <button
                      key={`review-${app.id}`}
                      type="button"
                      className="compact-row"
                      onClick={() => onOpenApplication(app.id)}
                    >
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontSize: 13, fontWeight: 500 }}>
                          {app.status === "needs_review" ? "Verify outcome" : "Approve payload"} · {app.company}
                        </div>
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{app.title}</div>
                      </div>
                      <span className="badge badge-warn">
                        {app.status === "needs_review" ? "Needs review" : "Prepared"}
                      </span>
                    </button>
                  ))}
                  {upcomingInterviews.slice(0, 3).map((app) => (
                    <button
                      key={`int-${app.id}`}
                      type="button"
                      className="compact-row"
                      onClick={() => onNavigate("interviews")}
                    >
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontSize: 13, fontWeight: 500 }}>
                          Interview · {app.company}
                        </div>
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                          {app.interviewAt ? `${formatIstDateTime(app.interviewAt)} IST` : app.title}
                        </div>
                      </div>
                      <span className="badge badge-accent">Interview</span>
                    </button>
                  ))}
                  {dueFollowUps.slice(0, 3).map((app) => (
                    <button
                      key={`due-${app.id}`}
                      type="button"
                      className="compact-row"
                      onClick={() => onOpenApplication(app.id)}
                    >
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontSize: 13, fontWeight: 500 }}>
                          Follow-up · {app.company}
                        </div>
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                          {app.followUpDueAt ? `${formatIstDateTime(app.followUpDueAt)} IST` : app.title}
                        </div>
                      </div>
                      <span className="badge">
                        <Clock size={11} />
                        Due
                      </span>
                    </button>
                  ))}
                </>
              )}
            </section>

            <section className="list-section" aria-label="Recent relevant opportunities">
              <div className="list-section-head">
                <span className="list-section-title">Recent relevant opportunities</span>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => onNavigate("discover")}
                >
                  View all <ArrowRight size={13} />
                </button>
              </div>
              {recentOpps.length === 0 ? (
                <div style={{ padding: "18px 16px", fontSize: 13, color: "var(--text-muted)" }}>
                  No opportunities loaded yet.
                </div>
              ) : (
                recentOpps.map((opp) => {
                  const stipend = formatCompactStipend(opp);
                  return (
                    <button
                      key={opp.id ?? opp.external_id}
                      type="button"
                      className="compact-row"
                      onClick={() => opp.id && onOpenOpportunity(opp.id)}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
                        <CompanyAvatar company={opp.company} />
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontSize: 13, fontWeight: 500, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                            {opp.title}
                          </div>
                          <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                            {opp.company}
                            {opp.location ? ` · ${opp.location}` : ""}
                          </div>
                        </div>
                      </div>
                      <div style={{ textAlign: "right", flexShrink: 0, fontSize: 12, color: "var(--text-muted)" }} className="tabular">
                        {stipend ?? formatIstShortDate(opp.posted_at ?? opp.first_seen_at)}
                      </div>
                    </button>
                  );
                })
              )}
            </section>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <section className="list-section" aria-label="Upcoming deadlines">
              <div className="list-section-head">
                <span className="list-section-title">Upcoming deadlines</span>
                <Calendar size={14} style={{ color: "var(--text-muted)" }} />
              </div>
              {upcomingDeadlines.length === 0 ? (
                <div style={{ padding: "18px 16px", fontSize: 13, color: "var(--text-muted)" }}>
                  No explicit listing deadlines recorded yet.
                </div>
              ) : (
                upcomingDeadlines.map((opp) => (
                  <button
                    key={`dl-${opp.id ?? opp.external_id}`}
                    type="button"
                    className="compact-row"
                    onClick={() => opp.id && onOpenOpportunity(opp.id)}
                  >
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontSize: 13, fontWeight: 500 }}>{opp.title}</div>
                      <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{opp.company}</div>
                    </div>
                    <span className="badge tabular">{formatIstShortDate(opp.deadline)}</span>
                  </button>
                ))
              )}
            </section>

            <section className="list-section" aria-label="Recent application activity">
              <div className="list-section-head">
                <span className="list-section-title">Recent application activity</span>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => onNavigate("applications")}
                >
                  Tracker <ArrowRight size={13} />
                </button>
              </div>
              {recentApps.length === 0 ? (
                <div style={{ padding: "18px 16px", fontSize: 13, color: "var(--text-muted)" }}>
                  No application drafts yet. Select a listing in Discover to prepare one.
                </div>
              ) : (
                recentApps.map((app) => (
                  <button
                    key={app.id}
                    type="button"
                    className="compact-row"
                    onClick={() => onOpenApplication(app.id)}
                  >
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontSize: 13, fontWeight: 500 }}>{app.company}</div>
                      <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{app.title}</div>
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
                      <span className="badge">{app.status.replace("_", " ")}</span>
                      <span style={{ fontSize: 11.5, color: "var(--text-muted)" }} className="tabular">
                        {formatIstShortDate(app.updatedAt)}
                      </span>
                    </div>
                  </button>
                ))
              )}
            </section>

            <div className="surface-panel" style={{ padding: 14 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, fontWeight: 500 }}>
                <Sparkles size={14} style={{ color: "var(--accent)" }} />
                Keyboard shortcuts
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "6px 14px", fontSize: 12, color: "var(--text-secondary)" }}>
                <span><span className="kbd">Ctrl+K</span> Command palette</span>
                <span><span className="kbd">↑</span> <span className="kbd">↓</span> Navigate listings</span>
                <span><span className="kbd">S</span> Save</span>
                <span><span className="kbd">D</span> Dismiss</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
