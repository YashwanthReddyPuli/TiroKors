import {
  ArrowRight,
  CalendarDays,
  Clock3,
  FileCheck2,
  Search,
  Bookmark,
  Compass,
  BriefcaseBusiness,
} from "lucide-react";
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

  const now = Date.now();
  const active = applications.filter(
    (a) => !["offer", "failed", "withdrawn", "rejected"].includes(a.status),
  );
  const interviews = active
    .filter(
      (a) =>
        a.status === "interview" &&
        a.interviewAt &&
        Date.parse(a.interviewAt) >= now,
    )
    .sort((a, b) => Date.parse(a.interviewAt!) - Date.parse(b.interviewAt!));
  const due = active.filter((a) =>
    a.followUpDueAt
      ? Date.parse(a.followUpDueAt) <= now
      : analytics?.due.includes(a.id),
  );
  const review = active.filter((a) =>
    ["prepared", "needs_review"].includes(a.status),
  );
  const tasks = [
    ...due.map((a) => ({
      a,
      icon: Clock3,
      label: "Follow up",
      time: a.followUpDueAt,
    })),
    ...review.map((a) => ({
      a,
      icon: FileCheck2,
      label: a.status === "prepared" ? "Review draft" : "Verify outcome",
      time: null,
    })),
    ...interviews.map((a) => ({
      a,
      icon: CalendarDays,
      label: "Interview",
      time: a.interviewAt,
    })),
  ];
  const deadlines = opportunities
    .filter((o) => o.deadline && Date.parse(o.deadline) >= now)
    .sort((a, b) => Date.parse(a.deadline!) - Date.parse(b.deadline!))
    .slice(0, 4);
  const statIcons = {
    discover: Compass,
    saved: Bookmark,
    applications: BriefcaseBusiness,
    interviews: CalendarDays,
  };
  const stats = [
    ["Discover", totalOpportunities, "discover"],
    [
      "Saved",
      opportunities.filter((o) => o.listing_status === "saved").length,
      "saved",
    ],
    ["Active applications", active.length, "applications"],
    ["Upcoming interviews", interviews.length, "interviews"],
  ] as const;
  const today = new Intl.DateTimeFormat("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone: "Asia/Kolkata",
  }).format(now);
  return (
    <div className="page-wrap daily">
      <header className="page-header">
        <h2 className="page-heading">{today}</h2>
        <button
          className="btn btn-primary"
          onClick={onRunDiscovery}
          disabled={runningDiscovery}
        >
          <Search size={15} />
          {runningDiscovery ? "Searching…" : "Run discovery"}
        </button>
      </header>
      <section className="kpi-strip" aria-label="Workspace summary">
        {stats.map(([label, count, page]) => {
          const Icon = statIcons[page];
          return (
            <button
              className="kpi-cell"
              key={label}
              onClick={() => onNavigate(page)}
            >
              <span className="kpi-label">
                <Icon size={15} />
                {label}
              </span>
              <strong className="kpi-value">{count}</strong>
            </button>
          );
        })}
      </section>
      <div className="daily-grid">
        <div>
          <div className="daily-heading">
            <h2>Recent internships</h2>
            <button
              className="btn btn-ghost"
              onClick={() => onNavigate("discover")}
            >
              View all <ArrowRight size={14} />
            </button>
          </div>
          {opportunities.length === 0 && (
            <EmptyState
              icon={<Search size={19} />}
              title="No internships yet"
              description="Run discovery to check your selected roles across India."
            />
          )}
          {opportunities.slice(0, 6).map((o) => (
            <button
              className="daily-job"
              key={o.id}
              onClick={() => o.id && onOpenOpportunity(o.id)}
            >
              <CompanyAvatar company={o.company} />
              <span>
                <strong>{o.title}</strong>
                <small>
                  {[o.company, o.location].filter(Boolean).join(" · ")}
                </small>
              </span>
              {o.listing_status === "saved" && (
                <Bookmark aria-label="Saved" size={14} fill="currentColor" />
              )}
              <span className="daily-amount">
                {formatCompactStipend(o) ||
                  formatIstShortDate(o.posted_at ?? o.first_seen_at)}
              </span>
            </button>
          ))}
        </div>
        <div className="agenda">
          <div className="daily-heading">
            <h2>Next actions</h2>
          </div>
          {!tasks.length && (
            <p className="quiet-note">
              No reviews, follow-ups or interviews pending.
            </p>
          )}
          {tasks.slice(0, 5).map(({ a, label, time, icon: Icon }) => (
            <button
              className="agenda-entry"
              key={a.id + label}
              onClick={() => onOpenApplication(a.id)}
            >
              <Icon size={17} />
              <span>
                <strong>
                  {label} · {a.company}
                </strong>
                <small>
                  {time ? formatIstDateTime(time) + " IST" : a.title}
                </small>
              </span>
            </button>
          ))}
          {tasks.length > 5 && (
            <button
              className="btn btn-ghost"
              onClick={() => onNavigate("applications")}
            >
              All applications
            </button>
          )}
          {!!deadlines.length && (
            <>
              <div className="daily-heading">
                <h2>Closing soon</h2>
              </div>
              {deadlines.map((o) => (
                <button
                  className="agenda-entry"
                  key={o.id}
                  onClick={() => o.id && onOpenOpportunity(o.id)}
                >
                  <time dateTime={o.deadline!}>
                    {formatIstShortDate(o.deadline)}
                  </time>
                  <span>
                    <strong>{o.company}</strong>
                    <small>{o.title}</small>
                  </span>
                </button>
              ))}
            </>
          )}
        </div>
      </div>
      {applications.length > 0 && (
        <section>
          <div className="daily-heading">
            <h2>Recent activity</h2>
          </div>
          {applications
            .slice()
            .sort((a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt))
            .slice(0, 4)
            .map((a) => (
              <button
                className="daily-job"
                key={a.id}
                onClick={() => onOpenApplication(a.id)}
              >
                <CompanyAvatar company={a.company} />
                <span>
                  <strong>{a.company}</strong>
                  <small>{a.title}</small>
                </span>
                <span className="daily-amount">
                  {a.status.replaceAll("_", " ")} ·{" "}
                  {formatIstShortDate(a.updatedAt)}
                </span>
              </button>
            ))}
        </section>
      )}
    </div>
  );
}
