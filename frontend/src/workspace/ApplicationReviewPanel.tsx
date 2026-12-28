import { useState } from "react";
import { formatInrStipend, formatIstDateTime, isSafeHttpUrl } from "./format";
import type {
  ApplicationRecord,
  ApplicationStatus,
  SubmissionOutcome,
} from "./types";
import "./workspace.css";

export interface ApplicationReviewPanelProps {
  application: ApplicationRecord | null;
  busy?: boolean;
  onApprovePayload?: (applicationId: string, payloadHash: string) => Promise<void> | void;
  onConfirmSubmission?: (
    applicationId: string,
    outcome: SubmissionOutcome,
    notes: string,
  ) => Promise<void> | void;
  onUpdateStatus?: (applicationId: string, status: ApplicationStatus) => Promise<void> | void;
}

export function ApplicationReviewPanel({
  application,
  busy = false,
  onApprovePayload,
  onConfirmSubmission,
  onUpdateStatus,
}: ApplicationReviewPanelProps) {
  const [confirmAck, setConfirmAck] = useState(false);
  const [outcome, setOutcome] = useState<SubmissionOutcome>("needs_review");
  const [notes, setNotes] = useState("");

  if (!application) {
    return (
      <aside className="tk-ws-detail tk-ws-detail-empty" aria-label="Application review">
        <p className="tk-ws-muted">Select an application to inspect its resume version, draft payload, and approval state.</p>
      </aside>
    );
  }

  const draft = application.draftPayload;
  const payloadMatchesApproval =
    Boolean(application.approvalState.approved) &&
    Boolean(draft) &&
    application.approvalState.approvedPayloadHash === draft?.payloadHash;

  return (
    <aside className="tk-ws-detail" aria-label="Application review panel">
      <div className="tk-ws-row-between">
        <div>
          <h3 className="tk-ws-detail-title">{application.title}</h3>
          <div className="tk-ws-meta">
            <span>{application.company}</span>
            {application.location && <span>· {application.location}</span>}
            <span>· {formatInrStipend(application.stipendMin, application.stipendMax, application.currency, application.stipendPeriod)}</span>
          </div>
        </div>
        {onUpdateStatus && (
          <label className="tk-ws-inline-label">
            <span>Status</span>
            <select
              value={application.status}
              disabled={busy}
              onChange={(e) => onUpdateStatus(application.id, e.target.value as ApplicationStatus)}
            >
              {(["saved", "prepared", "approved", "applied", "interview", "offer", "rejected", "withdrawn"] as const).map((st) => (
                <option key={st} value={st}>{st}</option>
              ))}
            </select>
          </label>
        )}
      </div>

      {/* Destination & Selected Resume Version */}
      <div className="tk-ws-card">
        <div className="tk-ws-card-label">Submission destination &amp; resume version</div>
        <div className="tk-ws-kv">
          <span>Channel:</span>
          <strong>{application.destinationChannel}</strong>
        </div>
        <div className="tk-ws-kv">
          <span>Destination URL:</span>
          {isSafeHttpUrl(application.applyUrl) ? (
            <a href={application.applyUrl} target="_blank" rel="noopener noreferrer" className="tk-ws-link">
              {application.applyUrl}
            </a>
          ) : (
            <span className="tk-ws-muted">No official URL provided</span>
          )}
        </div>
        <div className="tk-ws-kv">
          <span>Resume version:</span>
          <span>
            {application.selectedResumeLabel || "None selected"}
            {application.selectedResumeSha256 && ` (${application.selectedResumeSha256.slice(0, 12)}…)`}
          </span>
        </div>
        {application.interviewAt && (
          <div className="tk-ws-kv">
            <span>Interview (IST):</span>
            <strong>{formatIstDateTime(application.interviewAt)}</strong>
          </div>
        )}
        {application.followUpDueAt && (
          <div className="tk-ws-kv">
            <span>Follow-up reminder:</span>
            <span>{formatIstDateTime(application.followUpDueAt)} {application.followUpNote ? `— ${application.followUpNote}` : ""}</span>
          </div>
        )}
      </div>

      {application.riskFlags && application.riskFlags.length > 0 && (
        <div className="tk-ws-alert tk-ws-alert-warn" role="status">
          <strong>Risk indicators:</strong> {application.riskFlags.join(" · ")}
        </div>
      )}

      {/* Exact Draft Payload */}
      <div className="tk-ws-card">
        <div className="tk-ws-card-label">Exact draft payload before approval</div>
        {!draft ? (
          <p className="tk-ws-muted">No tailored draft prepared yet.</p>
        ) : (
          <>
            <div className="tk-ws-hash">Payload hash: {draft.payloadHash}</div>
            {draft.tailoredHighlights.length > 0 && (
              <div>
                <div className="tk-ws-small tk-ws-muted">Tailored highlights (with evidence IDs)</div>
                <ul className="tk-ws-bullets">
                  {draft.tailoredHighlights.map((h, idx) => (
                    <li key={idx}>
                      {h.text} <span className="tk-ws-muted">[{h.evidenceIds.join(", ")}]</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {draft.coverLetterBody && (
              <div>
                <div className="tk-ws-small tk-ws-muted">Cover letter: {draft.coverLetterSubject}</div>
                <pre className="tk-ws-pre">{draft.coverLetterBody}</pre>
              </div>
            )}
            {draft.recruiterEmailBody && (
              <div>
                <div className="tk-ws-small tk-ws-muted">Recruiter draft: {draft.recruiterEmailSubject}</div>
                <pre className="tk-ws-pre">{draft.recruiterEmailBody}</pre>
              </div>
            )}
          </>
        )}
      </div>

      {["prepared","approved"].includes(application.status) && <>
      <div className="tk-ws-card">
        <div className="tk-ws-card-label">1. One-time payload approval</div>
        {payloadMatchesApproval ? (
          <div className="tk-ws-badge-ok">
            Approved for payload {application.approvalState.approvedPayloadHash?.slice(0, 12)}…
            {application.approvalState.approvedAt && ` at ${formatIstDateTime(application.approvalState.approvedAt)}`}
          </div>
        ) : (
          <>
            <p className="tk-ws-muted tk-ws-small">
              Approving binds this exact payload only. It never submits or contacts a recruiter automatically.
            </p>
            <label className="tk-ws-checkbox">
              <input
                type="checkbox"
                checked={confirmAck}
                onChange={(e) => setConfirmAck(e.target.checked)}
              />
              <span>I have reviewed the selected resume version, destination, and exact draft.</span>
            </label>
            <button
              type="button"
              className="tk-ws-btn tk-ws-btn-primary"
              disabled={busy || !draft || !confirmAck || !onApprovePayload}
              onClick={() => draft && onApprovePayload?.(application.id, draft.payloadHash)}
            >
              Approve exact payload
            </button>
          </>
        )}
      </div>

      {/* Step 2: Separate Submission Confirmation */}
      <div className="tk-ws-card">
        <div className="tk-ws-card-label">2. Confirm submission outcome (separate step)</div>
        {application.submissionState.confirmed ? (
          <div className="tk-ws-badge-ok">
            Confirmed: {application.submissionState.outcome}
            {application.submissionState.confirmedAt && ` (${formatIstDateTime(application.submissionState.confirmedAt)})`}
          </div>
        ) : (
          <>
            <p className="tk-ws-muted tk-ws-small">
              Only available after explicit payload approval. Record the actual outcome after submitting externally.
            </p>
            <div className="tk-ws-actions">
              <select
                aria-label="Submission outcome"
                value={outcome}
                disabled={!payloadMatchesApproval || busy}
                onChange={(e) => setOutcome(e.target.value as SubmissionOutcome)}
              >
                <option value="applied">I submitted externally</option>
                <option value="needs_review">NeedsReview (uncertain)</option>
                <option value="failed">Failed / Not submitted</option>
              </select>
              <input
                type="text"
                placeholder="Optional confirmation note"
                value={notes}
                disabled={!payloadMatchesApproval || busy}
                onChange={(e) => setNotes(e.target.value)}
              />
              <button
                type="button"
                className="tk-ws-btn tk-ws-btn-secondary"
                disabled={!payloadMatchesApproval || busy || !onConfirmSubmission}
                onClick={() => onConfirmSubmission?.(application.id, outcome, notes)}
              >
                Record outcome
              </button>
            </div>
          </>
        )}
      </div>
      </>}
    </aside>
  );
}
