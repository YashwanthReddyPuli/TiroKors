import { Calendar, Clock, Mail, ArrowRight } from "lucide-react";
import { CompanyAvatar } from "../components/ui/CompanyAvatar";
import { EmptyState } from "../components/ui/EmptyState";
import { PageSkeleton } from "../components/ui/Skeleton";
import type { BackendApplicationRow, NotificationsResponse } from "../types";
import { formatIstDateTime } from "../workspace";

interface InterviewsViewProps {
  applications: BackendApplicationRow[] | null;
  notifications: NotificationsResponse | null;
  onOpenApplication: (id: string) => void;
}

export function InterviewsView({
  applications,
  notifications,
  onOpenApplication,
}: InterviewsViewProps) {
  if (!applications) {
    return (
      <div className="page-wrap">
        <PageSkeleton rows={4} />
      </div>
    );
  }

  const nowMs = Date.now();
  const interviewApps = applications.filter(
    (a) => a.status === "interview" || Boolean(a.interviewAt),
  );

  const upcoming = interviewApps
    .filter((a) => !a.interviewAt || Date.parse(a.interviewAt) >= nowMs)
    .sort((a, b) => (a.interviewAt ?? "9999").localeCompare(b.interviewAt ?? "9999"));

  const completed = interviewApps
    .filter((a) => a.interviewAt && Date.parse(a.interviewAt) < nowMs)
    .sort((a, b) => (b.interviewAt ?? "").localeCompare(a.interviewAt ?? ""));

  const gmailSignals = (notifications?.items ?? []).filter((item) =>
    item.message.startsWith("Gmail ·"),
  );

  const followUps = applications.filter((a) => Boolean(a.followUpDueAt));

  return (
    <div className="page-wrap">
      <div className="page-header" style={{ alignItems: "center" }}>
        <p className="page-subheading" style={{ marginTop: 0 }}>
          Confirmed interview agenda in Asia/Kolkata (IST) and unconfirmed Gmail signals requiring review.
        </p>
        <a href="#applications" className="btn btn-secondary">
          Open Applications <ArrowRight size={13} />
        </a>
      </div>

      <div className="overview-grid">
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <section className="list-section" aria-label="Upcoming interviews">
            <div className="list-section-head">
              <span className="list-section-title">Upcoming interviews</span>
              <span className="nav-badge">{upcoming.length}</span>
            </div>
            {upcoming.length === 0 ? (
              <EmptyState
                icon={<Calendar size={18} />}
                title="No upcoming interviews"
                description="When an application moves to Interview or you schedule an interview timestamp in IST, it appears here."
              />
            ) : (
              upcoming.map((app) => (
                <button
                  key={app.id}
                  type="button"
                  className="compact-row"
                  onClick={() => onOpenApplication(app.id)}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
                    <CompanyAvatar company={app.company} />
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontSize: 13.5, fontWeight: 500 }}>{app.company}</div>
                      <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>{app.title}</div>
                      {app.followUpNote && (
                        <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 2 }}>
                          Note: {app.followUpNote}
                        </div>
                      )}
                    </div>
                  </div>
                  <div style={{ textAlign: "right", flexShrink: 0 }}>
                    <span className="badge badge-accent tabular">
                      {app.interviewAt ? `${formatIstDateTime(app.interviewAt)} IST` : "Time TBD"}
                    </span>
                  </div>
                </button>
              ))
            )}
          </section>

          {completed.length > 0 && (
            <section className="list-section" aria-label="Completed interviews">
              <div className="list-section-head">
                <span className="list-section-title">Completed interviews</span>
                <span className="nav-badge">{completed.length}</span>
              </div>
              {completed.map((app) => (
                <button
                  key={app.id}
                  type="button"
                  className="compact-row"
                  onClick={() => onOpenApplication(app.id)}
                >
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 13, fontWeight: 500 }}>
                      {app.company} · {app.title}
                    </div>
                    <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                      Status: {app.status}
                    </div>
                  </div>
                  <span className="badge tabular">
                    {app.interviewAt ? `${formatIstDateTime(app.interviewAt)} IST` : "Done"}
                  </span>
                </button>
              ))}
            </section>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <section className="list-section" aria-label="Gmail suggestions requiring review">
            <div className="list-section-head">
              <span className="list-section-title">Gmail signals (unconfirmed)</span>
              <Mail size={14} style={{ color: "var(--text-muted)" }} />
            </div>
            <div style={{ padding: "8px 16px", borderBottom: "1px solid var(--border-subtle)", fontSize: 12, color: "var(--text-muted)", background: "var(--sidebar)" }}>
              Read-only suggestions never mutate application state automatically. Verify inside Gmail before updating tracking.
            </div>
            {gmailSignals.length === 0 ? (
              <div style={{ padding: "18px 16px", fontSize: 13, color: "var(--text-muted)" }}>
                {notifications?.connected
                  ? "No recent Gmail recruitment signals detected."
                  : "Connect read-only Gmail in Settings to review interview signals here."}
              </div>
            ) : (
              gmailSignals.map((item, idx) => (
                <div key={idx} className="compact-row" style={{ flexDirection: "column", alignItems: "stretch", gap: 4 }}>
                  <div style={{ fontSize: 13, fontWeight: 500 }}>{item.message}</div>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "var(--text-muted)" }}>
                    <span className="tabular">{formatIstDateTime(item.at)} IST</span>
                    <span className="badge badge-warn">Needs owner review</span>
                  </div>
                </div>
              ))
            )}
          </section>

          <section className="list-section" aria-label="Follow-up reminders">
            <div className="list-section-head">
              <span className="list-section-title">Follow-up reminders</span>
              <Clock size={14} style={{ color: "var(--text-muted)" }} />
            </div>
            {followUps.length === 0 ? (
              <div style={{ padding: "18px 16px", fontSize: 13, color: "var(--text-muted)" }}>
                No follow-up reminders scheduled.
              </div>
            ) : (
              followUps.map((app) => (
                <button
                  key={`fu-${app.id}`}
                  type="button"
                  className="compact-row"
                  onClick={() => onOpenApplication(app.id)}
                >
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 13, fontWeight: 500 }}>{app.company}</div>
                    <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      {app.followUpNote || app.title}
                    </div>
                  </div>
                  <span className="badge tabular">{formatIstDateTime(app.followUpDueAt)} IST</span>
                </button>
              ))
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
