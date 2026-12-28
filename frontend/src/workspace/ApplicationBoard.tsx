import { useMemo, useState } from "react";
import { formatInrStipend, formatIstDateTime } from "./format";
import type { ApplicationRecord, ApplicationStatus, WorkspaceDataState } from "./types";
import { WorkspaceStateBanner } from "./WorkspaceStateBanner";
import "./workspace.css";

const BOARD_STATUSES: { id: ApplicationStatus; label: string }[] = [
  { id: "needs_review", label: "Needs review" },
  { id: "failed", label: "Not submitted" },
  { id: "prepared", label: "Prepared" },
  { id: "approved", label: "Approved" },
  { id: "applied", label: "Applied" },
  { id: "interview", label: "Interview" },
  { id: "offer", label: "Offer" },
  { id: "rejected", label: "Rejected" },
  { id: "withdrawn", label: "Withdrawn" },
];

export interface ApplicationBoardProps {
  applications: ApplicationRecord[];
  state?: WorkspaceDataState;
  errorMessage?: string | null;
  selectedApplicationId?: string | null;
  onSelectApplication?: (applicationId: string) => void;
  onRetry?: () => void;
}

export function ApplicationBoard({
  applications,
  state = applications.length === 0 ? "empty" : "ready",
  errorMessage,
  selectedApplicationId,
  onSelectApplication,
  onRetry,
}: ApplicationBoardProps) {
  const [viewMode, setViewMode] = useState<"list" | "kanban">("list");
  const [statusFilter, setStatusFilter] = useState<ApplicationStatus | "all">("all");

  const filtered = useMemo(
    () =>
      statusFilter === "all"
        ? applications
        : applications.filter((app) => app.status === statusFilter),
    [applications, statusFilter],
  );

  function handleListKeyDown(event: React.KeyboardEvent, index: number) {
    if (filtered.length === 0) return;
    if (event.key === "ArrowDown" || event.key === "j") {
      event.preventDefault();
      const next = filtered[Math.min(index + 1, filtered.length - 1)];
      if (next) onSelectApplication?.(next.id);
    } else if (event.key === "ArrowUp" || event.key === "k") {
      event.preventDefault();
      const prev = filtered[Math.max(index - 1, 0)];
      if (prev) onSelectApplication?.(prev.id);
    }
  }

  return (
    <section className="tk-ws-section" aria-label="Application board">
      <header className="tk-ws-header">
        <div>
          <h2 className="tk-ws-title">Applications</h2>
          <p className="tk-ws-subtitle">
            Track prepared drafts, explicit approvals, interview dates (IST), and follow-up reminders.
          </p>
        </div>
        <div className="tk-ws-actions">
          <label className="tk-ws-inline-label">
            <span className="tk-ws-sr-only">Filter by status</span>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as ApplicationStatus | "all")}
            >
              <option value="all">All statuses ({applications.length})</option>
              {BOARD_STATUSES.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
          <div className="tk-ws-segmented" role="group" aria-label="Board layout">
            <button
              type="button"
              className={`tk-ws-btn ${viewMode === "list" ? "tk-ws-btn-primary" : "tk-ws-btn-secondary"}`}
              aria-pressed={viewMode === "list"}
              onClick={() => setViewMode("list")}
            >
              List
            </button>
            <button
              type="button"
              className={`tk-ws-btn ${viewMode === "kanban" ? "tk-ws-btn-primary" : "tk-ws-btn-secondary"}`}
              aria-pressed={viewMode === "kanban"}
              onClick={() => setViewMode("kanban")}
            >
              Kanban
            </button>
          </div>
        </div>
      </header>

      {state !== "ready" ? (
        <WorkspaceStateBanner
          state={state}
          title={
            state === "loading"
              ? "Loading applications"
              : state === "unavailable"
                ? "Application tracking not connected"
                : state === "error"
                  ? "Could not load applications"
                  : "No applications yet"
          }
          description={
            errorMessage ||
            (state === "unavailable"
              ? "Application approval and tracking endpoints (TK-08) are not yet wired."
              : state === "empty"
                ? "Prepare an application from Discover to review drafts, approve payloads, and track outcomes."
                : "Please wait or retry.")
          }
          onRetry={onRetry}
        />
      ) : viewMode === "list" ? (
        <div className="tk-ws-list" role="listbox" aria-label="Application list">
          {filtered.map((app, index) => {
            const isSelected = app.id === selectedApplicationId;
            return (
              <button
                key={app.id}
                type="button"
                role="option"
                aria-selected={isSelected}
                className={`tk-ws-list-item ${isSelected ? "is-selected" : ""}`}
                onClick={() => onSelectApplication?.(app.id)}
                onKeyDown={(e) => handleListKeyDown(e, index)}
              >
                <div className="tk-ws-row-between">
                  <div>
                    <strong>{app.title}</strong>
                    <span className="tk-ws-muted"> · {app.company}</span>
                  </div>
                  <span className="tk-ws-pill">{app.status}</span>
                </div>
                <div className="tk-ws-meta">
                  <span>{formatInrStipend(app.stipendMin, app.stipendMax, app.currency, app.stipendPeriod)}</span>
                  {app.interviewAt && <span>· Interview: {formatIstDateTime(app.interviewAt)}</span>}
                  {app.followUpDueAt && <span>· Follow-up: {formatIstDateTime(app.followUpDueAt)}</span>}
                </div>
              </button>
            );
          })}
        </div>
      ) : (
        <div className="tk-ws-kanban" role="region" aria-label="Application Kanban board">
          {BOARD_STATUSES.map((col) => {
            const colApps = filtered.filter((a) => a.status === col.id);
            return (
              <div key={col.id} className="tk-ws-kanban-col">
                <div className="tk-ws-kanban-head">
                  <span>{col.label}</span>
                  <span className="tk-ws-pill">{colApps.length}</span>
                </div>
                <div className="tk-ws-kanban-cards">
                  {colApps.map((app) => (
                    <button
                      key={app.id}
                      type="button"
                      className={`tk-ws-kanban-card ${app.id === selectedApplicationId ? "is-selected" : ""}`}
                      onClick={() => onSelectApplication?.(app.id)}
                    >
                      <strong>{app.title}</strong>
                      <div className="tk-ws-muted">{app.company}</div>
                      {app.interviewAt && (
                        <div className="tk-ws-badge-ok">Interview: {formatIstDateTime(app.interviewAt)}</div>
                      )}
                      {app.followUpDueAt && (
                        <div className="tk-ws-badge-warn">Follow-up: {formatIstDateTime(app.followUpDueAt)}</div>
                      )}
                    </button>
                  ))}
                  {colApps.length === 0 && <div className="tk-ws-muted tk-ws-small">Empty</div>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
