import { useEffect, useMemo, useState } from "react";
import { Download, Columns3, Table2, X } from "lucide-react";
import {
  approveApplication,
  confirmApplication,
  fetchApplicationHistory,
  updateApplication,
} from "../api";
import { ListingWarnings } from "../components/ListingWarnings";
import { CompanyAvatar } from "../components/ui/CompanyAvatar";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState } from "../components/ui/EmptyState";
import { PageSkeleton } from "../components/ui/Skeleton";
import type {
  AnalyticsSummaryResponse,
  ApplicationEventRow,
  BackendApplicationRow,
  NormalizedOpportunity,
} from "../types";
import { formatIstShortDate, isSafeHttpUrl, toIstDatetimeLocalValue } from "../utils";
import { ApplicationReviewPanel, formatInrStipend, formatIstDateTime, type ApplicationStatus } from "../workspace";

interface ApplicationsViewProps {
  applications: BackendApplicationRow[] | null;
  analytics: AnalyticsSummaryResponse | null;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  onRefresh: () => Promise<void>;
  onEditDraft: (app: BackendApplicationRow, opp?: NormalizedOpportunity) => void;
  opportunities: NormalizedOpportunity[];
  error: string;
}

const KANBAN_COLUMNS: { id: ApplicationStatus; label: string }[] = [
  { id: "needs_review", label: "Needs review" },
  { id: "prepared", label: "Prepared" },
  { id: "approved", label: "Approved" },
  { id: "applied", label: "Applied" },
  { id: "interview", label: "Interview" },
  { id: "offer", label: "Offer" },
  { id: "rejected", label: "Rejected" },
  { id: "withdrawn", label: "Withdrawn" },
];

const CONSEQUENTIAL_STATUSES = new Set<string>(["offer", "rejected", "withdrawn"]);

function nextActionLabel(row: BackendApplicationRow): string {
  if (row.status === "prepared") return "Approve payload";
  if (row.status === "approved") return "Confirm submission";
  if (row.status === "needs_review") return "Verify portal outcome";
  if (row.status === "failed") return "Revise draft";
  if (row.followUpDueAt) return "Follow up";
  if (row.status === "interview") return "Prepare round";
  if (row.status === "applied") return "Track response";
  return "Archived";
}

function statusBadgeClass(status: ApplicationStatus): string {
  if (status === "approved" || status === "offer" || status === "applied") return "badge-ok";
  if (status === "interview") return "badge-accent";
  if (status === "needs_review" || status === "prepared" || status === "failed") return "badge-warn";
  if (status === "rejected") return "badge-err";
  return "";
}

export function ApplicationsView({
  applications,
  analytics,
  selectedId,
  onSelect,
  onRefresh,
  onEditDraft,
  opportunities,
  error: loadError,
}: ApplicationsViewProps) {
  const [viewMode, setViewMode] = useState<"table" | "kanban">("table");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const [history, setHistory] = useState<ApplicationEventRow[]>([]);
  const [dragId, setDragId] = useState<string | null>(null);
  const [dropCol, setDropCol] = useState<ApplicationStatus | null>(null);
  const [pendingMove, setPendingMove] = useState<{
    row: BackendApplicationRow;
    targetStatus: ApplicationStatus;
  } | null>(null);

  const selected = useMemo(
    () => (selectedId ? applications?.find((a) => a.id === selectedId) ?? null : null),
    [applications, selectedId],
  );

  useEffect(() => {
    if (!selected) {
      setHistory([]);
      return;
    }
    const ctrl = new AbortController();
    fetchApplicationHistory(selected.id, ctrl.signal)
      .then(setHistory)
      .catch(() => {
        if (!ctrl.signal.aborted) setHistory([]);
      });
    return () => ctrl.abort();
  }, [selected?.id, selected?.revision]);

  useEffect(() => {
    if (!selected) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy && !pendingMove) onSelect(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selected, busy, pendingMove, onSelect]);

  const filtered = useMemo(() => {
    if (!applications) return [];
    const q = query.trim().toLowerCase();
    return applications.filter((a) => {
      if (statusFilter !== "all" && a.status !== statusFilter) return false;
      if (q && !`${a.company} ${a.title}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [applications, statusFilter, query]);

  async function handleAction(fn: () => Promise<unknown>) {
    setBusy(true);
    setActionError("");
    try {
      await fn();
      await onRefresh();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Action failed. Refresh and try again.");
    } finally {
      setBusy(false);
    }
  }

  function requestKanbanMove(row: BackendApplicationRow, targetStatus: ApplicationStatus) {
    if (row.status === targetStatus || !row.transitions.includes(targetStatus)) return;
    if (CONSEQUENTIAL_STATUSES.has(targetStatus)) {
      setPendingMove({ row, targetStatus });
      return;
    }
    void handleAction(() =>
      updateApplication(row.id, { revision: row.revision, status: targetStatus }),
    );
  }

  const displayError = actionError || loadError;

  return (
    <div className="page-wrap">
      <div className="page-header" style={{ alignItems: "center" }}>
        <p className="page-subheading" style={{ marginTop: 0 }}>
          Track drafts, human approvals, submission outcomes, and follow-ups in IST.
        </p>

        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <a className="btn btn-secondary btn-sm" href="/api/v1/analytics?format=csv" download>
            <Download size={13} /> CSV
          </a>
          <a className="btn btn-secondary btn-sm" href="/api/v1/analytics?format=json" download>
            <Download size={13} /> JSON
          </a>
          <div className="segmented" role="group" aria-label="Applications layout">
            <button
              type="button"
              className={`seg-btn ${viewMode === "table" ? "active" : ""}`}
              aria-pressed={viewMode === "table"}
              onClick={() => setViewMode("table")}
            >
              <Table2 size={13} style={{ marginRight: 4, verticalAlign: "text-bottom" }} />
              Table
            </button>
            <button
              type="button"
              className={`seg-btn ${viewMode === "kanban" ? "active" : ""}`}
              aria-pressed={viewMode === "kanban"}
              onClick={() => setViewMode("kanban")}
            >
              <Columns3 size={13} style={{ marginRight: 4, verticalAlign: "text-bottom" }} />
              Kanban
            </button>
          </div>
        </div>
      </div>

      {displayError && (
        <div className="inline-alert err" role="alert">
          <span>{displayError}</span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => void onRefresh()}>
            Refresh
          </button>
        </div>
      )}

      {analytics && analytics.due.length > 0 && (
        <div className="inline-alert warn" role="status">
          <span>
            {analytics.due.length} follow-up reminder{analytics.due.length === 1 ? "" : "s"} due today.
          </span>
        </div>
      )}

      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        <input
          type="search"
          className="input"
          style={{ maxWidth: 280 }}
          aria-label="Filter tracked applications"
          placeholder="Search company or role..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select
          className="select"
          style={{ width: "auto", minWidth: 160 }}
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="all">All statuses ({applications?.length ?? 0})</option>
          {KANBAN_COLUMNS.map((c) => (
            <option key={c.id} value={c.id}>
              {c.label}
            </option>
          ))}
          <option value="failed">Not submitted</option>
        </select>
      </div>

      {!applications ? (
        <PageSkeleton rows={4} />
      ) : filtered.length === 0 ? (
        <div className="list-section">
          <EmptyState
            title="No tracked applications"
            description="Open Discover to select an internship, compare your resume, and prepare your first draft."
            actions={
              <a href="#discover" className="btn btn-primary">
                Go to Discover
              </a>
            }
          />
        </div>
      ) : viewMode === "table" ? (
        <div className="data-table-wrap">
          <table className="data-table" aria-label="Tracked applications">
            <thead>
              <tr>
                <th scope="col">Company</th>
                <th scope="col">Role</th>
                <th scope="col">Status</th>
                <th scope="col">Updated (IST)</th>
                <th scope="col">Next action</th>
                <th scope="col">Follow-up (IST)</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((row) => (
                <tr
                  key={row.id}
                  className={`clickable ${selected?.id === row.id ? "selected" : ""}`}
                  onClick={() => onSelect(row.id)}
                >
                  <td>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <CompanyAvatar company={row.company} />
                      <span style={{ fontWeight: 500 }}>{row.company}</span>
                    </div>
                  </td>
                  <td>{row.title}</td>
                  <td>
                    <span className={`badge ${statusBadgeClass(row.status)}`}>
                      {row.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="tabular" style={{ color: "var(--text-secondary)" }}>
                    {formatIstShortDate(row.updatedAt)}
                  </td>
                  <td style={{ color: "var(--text-secondary)" }}>{nextActionLabel(row)}</td>
                  <td className="tabular" style={{ color: "var(--text-secondary)" }}>
                    {row.followUpDueAt ? formatIstDateTime(row.followUpDueAt) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="kanban-board" role="region" aria-label="Application Kanban board">
          {KANBAN_COLUMNS.map((col) => {
            const colApps = filtered.filter((a) => a.status === col.id);
            const draggedRow = dragId ? filtered.find((a) => a.id === dragId) : null;
            const canDrop = Boolean(draggedRow && draggedRow.transitions.includes(col.id));
            return (
              <div
                key={col.id}
                className={`kanban-col ${dropCol === col.id && canDrop ? "drop-target" : ""}`}
                onDragOver={(e) => {
                  if (canDrop) {
                    e.preventDefault();
                    setDropCol(col.id);
                  }
                }}
                onDragLeave={() => setDropCol(null)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDropCol(null);
                  if (draggedRow && canDrop) {
                    requestKanbanMove(draggedRow, col.id);
                  }
                  setDragId(null);
                }}
              >
                <div className="kanban-col-head">
                  <span>{col.label}</span>
                  <span className="nav-badge">{colApps.length}</span>
                </div>
                <div className="kanban-cards">
                  {colApps.map((app) => (
                    <button
                      key={app.id}
                      type="button"
                      draggable={app.transitions.length > 0}
                      onDragStart={() => setDragId(app.id)}
                      onDragEnd={() => {
                        setDragId(null);
                        setDropCol(null);
                      }}
                      className={`kanban-card ${selected?.id === app.id ? "selected" : ""}`}
                      onClick={() => onSelect(app.id)}
                    >
                      <div style={{ fontSize: 13, fontWeight: 500, color: "var(--text-primary)" }}>
                        {app.title}
                      </div>
                      <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                        {app.company}
                      </div>
                      <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>
                        {formatInrStipend(app.stipendMin, app.stipendMax, app.currency, app.stipendPeriod)}
                      </div>
                    </button>
                  ))}
                  {colApps.length === 0 && (
                    <div style={{ padding: 12, textAlign: "center", fontSize: 12, color: "var(--text-muted)" }}>
                      Empty
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {selected && (
        <div
          className="backdrop drawer-host"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget && !busy) onSelect(null);
          }}
        >
          <aside
            className="drawer-panel"
            role="dialog"
            aria-modal="true"
            aria-label="Application details"
          >
            <div className="panel-head">
              <div style={{ minWidth: 0 }}>
                <h2 style={{ fontSize: 16, fontWeight: 600 }}>{selected.title}</h2>
                <p style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 2 }}>
                  {selected.company} · rev {selected.revision}
                </p>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                {["prepared", "approved", "failed"].includes(selected.status) && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => {
                      const opp = opportunities.find((o) => o.id === selected.opportunityId);
                      onEditDraft(selected, opp);
                    }}
                  >
                    Edit draft
                  </button>
                )}
                <button
                  type="button"
                  className="icon-btn sm"
                  aria-label="Close application drawer"
                  onClick={() => onSelect(null)}
                >
                  <X size={16} />
                </button>
              </div>
            </div>

            <div className="panel-body">
              <ListingWarnings items={selected.reviewWarnings} />

              {!selected.resumeAvailable && (
                <div className="inline-alert warn" role="alert">
                  The original resume was removed. Its filename and version ID remain in history.
                </div>
              )}

              {selected.status === "needs_review" && (
                <div className="inline-alert warn" role="alert">
                  Check the portal before proceeding. Record how you verified the outcome below.
                </div>
              )}

              <ApplicationReviewPanel
                application={selected}
                busy={busy}
                onApprovePayload={
                  selected.resumeAvailable
                    ? (_, hash) =>
                        handleAction(() => approveApplication(selected.id, selected.revision, hash))
                    : undefined
                }
                onConfirmSubmission={(_, outcome, note) =>
                  handleAction(() =>
                    confirmApplication(
                      selected.id,
                      selected.revision,
                      outcome,
                      note,
                      selected.draftPayload?.payloadHash,
                    ),
                  )
                }
              />

              <form
                className="surface-panel"
                onSubmit={(e) => {
                  e.preventDefault();
                  const data = new FormData(e.currentTarget);
                  const status = String(data.get("status") || "");
                  const interview = data.get("interview");
                  const follow = data.get("follow");
                  void handleAction(() =>
                    updateApplication(selected.id, {
                      revision: selected.revision,
                      status: status || undefined,
                      note: data.get("note"),
                      interview_at: interview ? `${interview}:00+05:30` : undefined,
                      follow_up_at: follow
                        ? `${follow}:00+05:30`
                        : data.has("clear")
                          ? null
                          : undefined,
                    }),
                  );
                }}
              >
                <span style={{ fontSize: 13.5, fontWeight: 600 }}>Update tracking</span>
                {selected.transitions.length > 0 && (
                  <label className="field">
                    <span className="field-label">Move to</span>
                    <select className="select" name="status" defaultValue="">
                      <option value="">Keep current status</option>
                      {selected.transitions.map((s) => (
                        <option value={s} key={s}>
                          {s.replace("_", " ")}
                        </option>
                      ))}
                    </select>
                  </label>
                )}

                {["applied", "interview"].includes(selected.status) && (
                  <div className="grid-2">
                    <label className="field">
                      <span className="field-label">Interview time (IST)</span>
                      <input
                        className="input"
                        type="datetime-local"
                        name="interview"
                        defaultValue={toIstDatetimeLocalValue(selected.interviewAt)}
                      />
                    </label>
                    <label className="field">
                      <span className="field-label">Follow-up reminder (IST)</span>
                      <input
                        className="input"
                        type="datetime-local"
                        name="follow"
                        defaultValue={toIstDatetimeLocalValue(selected.followUpDueAt)}
                      />
                    </label>
                    {selected.followUpDueAt && (
                      <label className="checkbox-row">
                        <input type="checkbox" name="clear" />
                        <span>Clear follow-up</span>
                      </label>
                    )}
                  </div>
                )}

                <label className="field">
                  <span className="field-label">Activity note</span>
                  <input
                    className="input"
                    name="note"
                    maxLength={1000}
                    required={selected.status === "needs_review"}
                    placeholder="Add status update or follow-up note..."
                  />
                </label>

                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  {isSafeHttpUrl(selected.applyUrl) ? (
                    <a
                      href={selected.applyUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      style={{ fontSize: 12.5, color: "var(--accent)", fontWeight: 500 }}
                    >
                      Open destination URL
                    </a>
                  ) : (
                    <span />
                  )}
                  <button type="submit" className="btn btn-secondary" disabled={busy}>
                    Save update
                  </button>
                </div>
              </form>

              <details className="surface-panel">
                <summary style={{ cursor: "pointer", fontSize: 13.5, fontWeight: 600 }}>
                  Activity history ({history.length})
                </summary>
                {history.length === 0 ? (
                  <p style={{ fontSize: 12.5, color: "var(--text-muted)" }}>No recorded events.</p>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {history.map((ev) => (
                      <div
                        key={ev.revision}
                        style={{
                          fontSize: 12.5,
                          paddingBottom: 8,
                          borderBottom: "1px solid var(--border-subtle)",
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                          <span style={{ fontWeight: 500 }}>
                            v{ev.revision} · {ev.action} ({ev.status})
                          </span>
                          <span style={{ color: "var(--text-muted)" }} className="tabular">
                            {formatIstDateTime(ev.at)} IST
                          </span>
                        </div>
                        {ev.note && (
                          <div style={{ color: "var(--text-secondary)", marginTop: 2 }}>{ev.note}</div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </details>
            </div>
          </aside>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(pendingMove)}
        title={`Move application to "${pendingMove?.targetStatus.replace("_", " ")}"?`}
        description={
          pendingMove
            ? `This records ${pendingMove.row.company} (${pendingMove.row.title}) as ${pendingMove.targetStatus.replace("_", " ")}.`
            : ""
        }
        confirmLabel="Confirm status change"
        destructive={pendingMove?.targetStatus === "rejected" || pendingMove?.targetStatus === "withdrawn"}
        busy={busy}
        onCancel={() => setPendingMove(null)}
        onConfirm={() => {
          if (!pendingMove) return;
          const { row, targetStatus } = pendingMove;
          setPendingMove(null);
          void handleAction(() =>
            updateApplication(row.id, { revision: row.revision, status: targetStatus }),
          );
        }}
      />
    </div>
  );
}
