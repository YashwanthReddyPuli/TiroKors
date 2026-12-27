import { useEffect, useState } from "react";
import { Check, ChevronLeft, ChevronRight, Download, FileText, ShieldCheck, X } from "lucide-react";
import {
  approveApplication,
  createOrUpdateDraft,
  fetchMaterials,
  fetchResumes,
  runResumeMatch,
  uploadResume,
} from "../api";
import { ListingWarnings } from "./ListingWarnings";
import type {
  BackendApplicationRow,
  MatchReport,
  MaterialPreview,
  NormalizedOpportunity,
  ResumeItem,
} from "../types";

interface PrepareWorkflowModalProps {
  open: boolean;
  opportunity: NormalizedOpportunity | null;
  existingApplication?: BackendApplicationRow | null;
  initialResumeId?: string;
  onClose: () => void;
  onSaved: (app: BackendApplicationRow) => void;
}

const STEPS = [
  { id: 1, label: "Select resume" },
  { id: 2, label: "Match & gaps" },
  { id: 3, label: "Tailor & cover" },
  { id: 4, label: "Review draft" },
  { id: 5, label: "Approve" },
];

export function PrepareWorkflowModal({
  open,
  opportunity,
  existingApplication,
  initialResumeId,
  onClose,
  onSaved,
}: PrepareWorkflowModalProps) {
  const [step, setStep] = useState(1);
  const [resumes, setResumes] = useState<ResumeItem[] | null>(null);
  const [resumeId, setResumeId] = useState("");
  const [destination, setDestination] = useState("");
  const [coverLetter, setCoverLetter] = useState("");
  const [matchReport, setMatchReport] = useState<MatchReport | null>(null);
  const [materials, setMaterials] = useState<MaterialPreview | null>(null);
  const [savedApp, setSavedApp] = useState<BackendApplicationRow | null>(null);
  const [confirmReview, setConfirmReview] = useState(false);

  const [loadingResumes, setLoadingResumes] = useState(false);
  const [loadingMatch, setLoadingMatch] = useState(false);
  const [loadingMaterials, setLoadingMaterials] = useState(false);
  const [savingPdf, setSavingPdf] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!open || !opportunity) return;
    setStep(1);
    setError("");
    setNotice("");
    setMatchReport(null);
    setMaterials(null);
    setSavedApp(existingApplication ?? null);
    setConfirmReview(false);
    setDestination(existingApplication?.applyUrl ?? opportunity.apply_url ?? "");
    setCoverLetter(existingApplication?.draftPayload?.coverLetterBody ?? "");

    const controller = new AbortController();
    setLoadingResumes(true);
    fetchResumes(controller.signal)
      .then((list) => {
        setResumes(list);
        const preferred =
          existingApplication?.selectedResumeVersionId ??
          initialResumeId ??
          list[0]?.id ??
          "";
        setResumeId(preferred);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : "Could not load resumes.");
        }
      })
      .finally(() => setLoadingResumes(false));

    return () => controller.abort();
  }, [open, opportunity, existingApplication, initialResumeId]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy && !savingPdf) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, busy, savingPdf, onClose]);

  if (!open || !opportunity) return null;

  const oppId = opportunity.id ?? existingApplication?.opportunityId ?? "";
  const selectedResume = resumes?.find((r) => r.id === resumeId);

  async function loadMatchStep() {
    if (!oppId || !resumeId) return;
    setLoadingMatch(true);
    setError("");
    try {
      const report = await runResumeMatch(oppId, resumeId, false, null);
      setMatchReport(report);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not run local skill match.");
    } finally {
      setLoadingMatch(false);
    }
  }

  async function loadMaterialsStep() {
    if (!oppId || !resumeId) return;
    setLoadingMaterials(true);
    setError("");
    try {
      const mat = await fetchMaterials(oppId, resumeId);
      setMaterials(mat);
      if (!coverLetter.trim() && mat.cover) {
        setCoverLetter(mat.cover);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview unavailable.");
    } finally {
      setLoadingMaterials(false);
    }
  }

  async function handleUseTailoredPdf() {
    if (!oppId || !resumeId || !materials) return;
    setSavingPdf(true);
    setError("");
    try {
      const path = `/api/v1/opportunities/${encodeURIComponent(oppId)}/materials/${encodeURIComponent(resumeId)}?format=pdf`;
      const result = await fetch(path, { cache: "no-store", redirect: "error" });
      if (!result.ok || !result.headers.get("content-type")?.startsWith("application/pdf")) {
        throw new Error("PDF creation failed. Check the preview.");
      }
      const pdf = await result.blob();
      const formData = new FormData();
      formData.append("file", pdf, `Tailored-${oppId.slice(0, 8)}.pdf`);
      const uploaded = await uploadResume(formData);
      setResumes((prev) => (prev?.some((r) => r.id === uploaded.id) ? prev : [uploaded, ...(prev ?? [])]));
      setResumeId(uploaded.id);
      if (materials.cover) setCoverLetter(materials.cover);
      setNotice("Tailored PDF saved to Resumes and selected for this draft.");

      const link = document.createElement("a");
      link.href = URL.createObjectURL(pdf);
      link.download = uploaded.name;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save tailored PDF.");
    } finally {
      setSavingPdf(false);
    }
  }

  async function handleSaveDraft() {
    if (!oppId || !resumeId) return;
    if (!destination.startsWith("https://")) {
      setError("Destination URL must begin with https://");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const res = await createOrUpdateDraft({
        opportunity_id: oppId,
        revision: savedApp?.revision ?? existingApplication?.revision,
        resume_id: resumeId,
        destination: destination.trim(),
        cover_letter: coverLetter,
      });
      setSavedApp(res);
      onSaved(res);
      setNotice("Draft saved for one-time human approval.");
      setStep(5);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save draft.");
    } finally {
      setBusy(false);
    }
  }

  async function handleApproveSaved() {
    if (!savedApp?.draftPayload?.payloadHash || !confirmReview) return;
    setBusy(true);
    setError("");
    try {
      const approved = await approveApplication(
        savedApp.id,
        savedApp.revision,
        savedApp.draftPayload.payloadHash,
      );
      setSavedApp(approved);
      onSaved(approved);
      setNotice("Payload approved. Submit manually on the employer portal, then record the outcome in Applications.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setBusy(false);
    }
  }

  function goToStep(next: number) {
    setError("");
    setStep(next);
    if (next === 2 && !matchReport && !loadingMatch) void loadMatchStep();
    if (next === 3 && !materials && !loadingMaterials) void loadMaterialsStep();
  }

  return (
    <div
      className="backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && !busy && !savingPdf) onClose();
      }}
    >
      <div
        className="modal-panel wide"
        role="dialog"
        aria-modal="true"
        aria-labelledby="prepare-workflow-title"
      >
        <div className="panel-head">
          <div style={{ minWidth: 0 }}>
            <h2 id="prepare-workflow-title" style={{ fontSize: 16, fontWeight: 600 }}>
              {existingApplication ? "Revise application draft" : "Prepare application"}
            </h2>
            <p style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 2 }}>
              {opportunity.title} · {opportunity.company}
            </p>
          </div>
          <button
            type="button"
            className="icon-btn sm"
            aria-label="Close preparation workflow"
            disabled={busy || savingPdf}
            onClick={onClose}
          >
            <X size={16} />
          </button>
        </div>

        <div className="panel-body">
          <nav className="stepper" aria-label="Preparation steps">
            {STEPS.map((s) => (
              <button
                key={s.id}
                type="button"
                className={`step-pill ${step === s.id ? "current" : step > s.id ? "done" : ""}`}
                disabled={s.id === 5 && !savedApp}
                onClick={() => goToStep(s.id)}
              >
                <span className="step-num">{step > s.id ? <Check size={11} /> : s.id}</span>
                <span style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                  {s.label}
                </span>
              </button>
            ))}
          </nav>

          {error && (
            <div className="inline-alert err" role="alert">
              {error}
            </div>
          )}
          {notice && (
            <div className="inline-alert ok" role="status">
              {notice}
            </div>
          )}

          {step === 1 && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div>
                <h3 style={{ fontSize: 14, fontWeight: 600 }}>Step 1 — Select resume version</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 2 }}>
                  Choose the exact resume snapshot to attach to this draft.
                </p>
              </div>

              {loadingResumes ? (
                <p style={{ fontSize: 13, color: "var(--text-muted)" }}>Loading resumes...</p>
              ) : !resumes || resumes.length === 0 ? (
                <div className="inline-alert warn">
                  <span>
                    No resumes uploaded yet.{" "}
                    <a
                      href="#resumes"
                      style={{ color: "var(--accent)", fontWeight: 500 }}
                      onClick={onClose}
                    >
                      Upload a resume first
                    </a>
                  </span>
                </div>
              ) : (
                <div className="list-section">
                  {resumes.map((r) => {
                    const active = resumeId === r.id;
                    return (
                      <label
                        key={r.id}
                        className="compact-row"
                        style={{
                          cursor: "pointer",
                          background: active ? "var(--surface-selected)" : undefined,
                        }}
                      >
                        <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
                          <input
                            type="radio"
                            name="prepare-resume"
                            checked={active}
                            onChange={() => {
                              setResumeId(r.id);
                              setMatchReport(null);
                              setMaterials(null);
                            }}
                          />
                          <FileText size={15} style={{ color: "var(--text-muted)", flexShrink: 0 }} />
                          <div style={{ minWidth: 0 }}>
                            <div style={{ fontSize: 13, fontWeight: 500 }}>{r.name}</div>
                            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                              {r.skills.slice(0, 6).join(", ") || "No recognized skills"}
                            </div>
                          </div>
                        </div>
                        <span className="badge mono">{r.id.slice(0, 6)}</span>
                      </label>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {step === 2 && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div>
                  <h3 style={{ fontSize: 14, fontWeight: 600 }}>Step 2 — Review match and gaps</h3>
                  <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 2 }}>
                    Skill coverage and readability against {selectedResume?.name ?? "selected resume"}.
                  </p>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={loadingMatch}
                  onClick={loadMatchStep}
                >
                  {loadingMatch ? "Checking..." : "Re-check"}
                </button>
              </div>

              <ListingWarnings items={opportunity.review_warnings} />

              {loadingMatch ? (
                <p style={{ fontSize: 13, color: "var(--text-muted)" }}>Running local ATS comparison...</p>
              ) : matchReport ? (
                <div className="surface-panel">
                  {matchReport.score === null ? (
                    <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                      No recognized skill keywords in this listing. Review the description manually.
                    </p>
                  ) : (
                    <>
                      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
                        <div>
                          <div className="fact-label">Skill coverage</div>
                          <div style={{ fontSize: 18, fontWeight: 600 }} className="tabular">
                            {matchReport.score}%
                          </div>
                        </div>
                        <div>
                          <div className="fact-label">ATS estimate</div>
                          <div style={{ fontSize: 18, fontWeight: 600 }} className="tabular">
                            {matchReport.ats}/100
                          </div>
                        </div>
                      </div>
                      <div className="detail-section">
                        <span className="section-label">Matched skills</span>
                        <div className="chip-list">
                          {matchReport.matched.length > 0 ? (
                            matchReport.matched.map((s) => (
                              <span key={s} className="skill-chip matched">
                                {s}
                              </span>
                            ))
                          ) : (
                            <span style={{ fontSize: 12.5, color: "var(--text-muted)" }}>None</span>
                          )}
                        </div>
                      </div>
                      <div className="detail-section">
                        <span className="section-label">Missing skills</span>
                        <div className="chip-list">
                          {matchReport.missing.length > 0 ? (
                            matchReport.missing.map((s) => (
                              <span key={s} className="skill-chip missing">
                                {s}
                              </span>
                            ))
                          ) : (
                            <span style={{ fontSize: 12.5, color: "var(--text-muted)" }}>None</span>
                          )}
                        </div>
                      </div>
                      {matchReport.flags && matchReport.flags.length > 0 && (
                        <ul className="detail-bullets" style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                          {matchReport.flags.map((f) => (
                            <li key={f}>{f}</li>
                          ))}
                        </ul>
                      )}
                    </>
                  )}
                </div>
              ) : null}
            </div>
          )}

          {step === 3 && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div>
                <h3 style={{ fontSize: 14, fontWeight: 600 }}>Step 3 — Tailor resume and cover letter</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 2 }}>
                  Inspect generated materials grounded in your existing resume facts before saving.
                </p>
              </div>

              {loadingMaterials ? (
                <p style={{ fontSize: 13, color: "var(--text-muted)" }}>Building tailored preview...</p>
              ) : materials ? (
                <>
                  {!materials.quality.passed && (
                    <div className="inline-alert warn">
                      <span>
                        Review needed · {materials.quality.missing_sections.join(", ") || "Check length and placeholders"}
                      </span>
                    </div>
                  )}

                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                    {materials.can_export && (
                      <>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          disabled={savingPdf}
                          onClick={handleUseTailoredPdf}
                        >
                          {savingPdf ? "Saving PDF..." : "Use PDF and cover letter in draft"}
                        </button>
                        <a
                          className="btn btn-secondary btn-sm"
                          href={`/api/v1/opportunities/${encodeURIComponent(oppId)}/materials/${encodeURIComponent(resumeId)}?format=pdf`}
                          download
                        >
                          <Download size={13} /> PDF
                        </a>
                        <a
                          className="btn btn-secondary btn-sm"
                          href={`/api/v1/opportunities/${encodeURIComponent(oppId)}/materials/${encodeURIComponent(resumeId)}?format=docx`}
                          download
                        >
                          <Download size={13} /> DOCX
                        </a>
                      </>
                    )}
                  </div>

                  <details open>
                    <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 500, marginBottom: 6 }}>
                      Tailored resume text
                    </summary>
                    <pre className="pre-block">{materials.text}</pre>
                  </details>

                  {materials.diff && (
                    <details>
                      <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 500, marginBottom: 6 }}>
                        Before / after diff
                      </summary>
                      <pre className="pre-block">{materials.diff}</pre>
                    </details>
                  )}

                  {materials.recruiter && (
                    <details>
                      <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 500, marginBottom: 6 }}>
                        Recruiter note draft (manual review only)
                      </summary>
                      <pre className="pre-block">{materials.recruiter}</pre>
                    </details>
                  )}
                </>
              ) : null}
            </div>
          )}

          {step === 4 && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div>
                <h3 style={{ fontSize: 14, fontWeight: 600 }}>Step 4 — Review application</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 2 }}>
                  Verify the exact HTTPS destination, resume version, and cover letter text.
                </p>
              </div>

              <ListingWarnings items={opportunity.review_warnings} />

              <div className="detail-facts" style={{ gridTemplateColumns: "repeat(2, minmax(0, 1fr))" }}>
                <div className="fact-cell">
                  <span className="fact-label">Selected resume</span>
                  <span className="fact-value">
                    {selectedResume?.name ?? resumeId.slice(0, 8)}
                  </span>
                </div>
                <div className="fact-cell">
                  <span className="fact-label">Revision</span>
                  <span className="fact-value tabular">
                    {existingApplication ? `v${existingApplication.revision + 1}` : "New draft"}
                  </span>
                </div>
              </div>

              <label className="field">
                <span className="field-label">Destination URL</span>
                <input
                  type="url"
                  className="input"
                  required
                  placeholder="https://..."
                  value={destination}
                  onChange={(e) => setDestination(e.target.value)}
                />
                <span className="field-hint">
                  Verify the employer domain yourself. Saving never sends an application.
                </span>
              </label>

              <label className="field">
                <span className="field-label">Cover letter (optional)</span>
                <textarea
                  className="textarea"
                  rows={6}
                  maxLength={12000}
                  value={coverLetter}
                  onChange={(e) => setCoverLetter(e.target.value)}
                />
              </label>
            </div>
          )}

          {step === 5 && savedApp && (
            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div>
                <h3 style={{ fontSize: 14, fontWeight: 600 }}>Step 5 — Approve and proceed manually</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 2 }}>
                  Approval binds this exact payload only. TiroKors never submits or contacts recruiters automatically.
                </p>
              </div>

              <div className="surface-panel">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ fontSize: 13, fontWeight: 600 }}>Payload integrity</span>
                  <span className={`badge ${savedApp.approvalState.approved ? "badge-ok" : "badge-warn"}`}>
                    {savedApp.status}
                  </span>
                </div>
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                  Resume: {savedApp.selectedResumeLabel} · Destination: {savedApp.applyUrl}
                </div>
                {savedApp.draftPayload?.payloadHash && (
                  <div className="mono" style={{ fontSize: 11.5, color: "var(--text-muted)" }}>
                    Hash: {savedApp.draftPayload.payloadHash}
                  </div>
                )}
              </div>

              {!savedApp.approvalState.approved ? (
                <div className="surface-panel">
                  <label className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={confirmReview}
                      onChange={(e) => setConfirmReview(e.target.checked)}
                    />
                    <span>
                      I have reviewed the selected resume version, destination, and exact draft.
                    </span>
                  </label>
                  <div>
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={busy || !confirmReview}
                      onClick={handleApproveSaved}
                    >
                      <ShieldCheck size={15} />
                      {busy ? "Approving..." : "Approve exact payload"}
                    </button>
                  </div>
                </div>
              ) : (
                <div className="inline-alert ok">
                  <span>
                    Approved payload ready. Open the official portal externally to submit, then record your outcome in Applications.
                  </span>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="panel-foot" style={{ justifyContent: "space-between" }}>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={step === 1 || busy || savingPdf}
            onClick={() => goToStep(step - 1)}
          >
            <ChevronLeft size={14} /> Back
          </button>

          <div style={{ display: "flex", gap: 8 }}>
            {step < 4 && (
              <button
                type="button"
                className="btn btn-primary"
                disabled={!resumeId || busy || savingPdf}
                onClick={() => goToStep(step + 1)}
              >
                Continue <ChevronRight size={14} />
              </button>
            )}
            {step === 4 && (
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy || !resumeId || !destination}
                onClick={handleSaveDraft}
              >
                {busy ? "Saving..." : "Save for review"}
              </button>
            )}
            {step === 5 && (
              <button type="button" className="btn btn-primary" onClick={onClose}>
                Done
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
