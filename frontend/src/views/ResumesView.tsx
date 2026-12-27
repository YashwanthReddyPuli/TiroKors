import { FormEvent, useEffect, useRef, useState } from "react";
import { FileText, Trash2, UploadCloud } from "lucide-react";
import {
  deleteResume,
  fetchMaterials,
  fetchPreferences,
  fetchResumes,
  rankResumesForOpportunity,
  runResumeMatch,
  uploadResume,
} from "../api";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState } from "../components/ui/EmptyState";
import { PageSkeleton } from "../components/ui/Skeleton";
import type { MatchReport, MaterialPreview, NormalizedOpportunity, ResumeItem } from "../types";
import { formatIstTimestamp } from "../utils";

interface ResumesViewProps {
  opportunities: NormalizedOpportunity[];
}

export function ResumesView({ opportunities }: ResumesViewProps) {
  const [items, setItems] = useState<ResumeItem[] | null>(null);
  const [selectedResumeId, setSelectedResumeId] = useState<string>("");
  const [selectedOppId, setSelectedOppId] = useState<string>("");
  const [aiProvider, setAiProvider] = useState("");
  const [useAi, setUseAi] = useState(false);

  const [dragging, setDragging] = useState(false);
  const [busyUpload, setBusyUpload] = useState(false);
  const [busyMatch, setBusyMatch] = useState(false);
  const [busyDelete, setBusyDelete] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<ResumeItem | null>(null);

  const [report, setReport] = useState<MatchReport | null>(null);
  const [ranking, setRanking] = useState<MatchReport[] | null>(null);
  const [preview, setPreview] = useState<MaterialPreview | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    fetchResumes(ctrl.signal)
      .then((list) => {
        setItems(list);
        if (list[0]?.id) setSelectedResumeId(list[0].id);
      })
      .catch((err) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : "Could not load resumes.");
        }
      });
    fetchPreferences(ctrl.signal)
      .then((p) => setAiProvider(p.ai_provider))
      .catch(() => setAiProvider(""));
    return () => ctrl.abort();
  }, []);

  useEffect(() => {
    if (!selectedOppId && opportunities[0]?.id) {
      setSelectedOppId(opportunities[0].id);
    }
  }, [opportunities, selectedOppId]);

  const activeResume = items?.find((r) => r.id === selectedResumeId) ?? items?.[0] ?? null;

  async function processFile(file: File) {
    if (file.size > 10 * 1024 * 1024) {
      setError("Choose a PDF or DOCX file of 10 MB or less.");
      return;
    }
    setBusyUpload(true);
    setError("");
    setNotice("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      const row = await uploadResume(formData);
      if (items?.some((item) => item.id === row.id)) {
        setNotice("This resume digest is already in your library.");
      } else {
        setItems((prev) => [row, ...(prev ?? [])]);
        setSelectedResumeId(row.id);
        setNotice(`Uploaded ${row.name}.`);
      }
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusyUpload(false);
    }
  }

  async function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = fileInputRef.current?.files?.[0];
    if (!file) {
      setError("Choose a PDF or DOCX resume file first.");
      return;
    }
    await processFile(file);
  }

  async function handleConfirmDelete() {
    if (!deleteTarget) return;
    setBusyDelete(true);
    setError("");
    try {
      await deleteResume(deleteTarget.id);
      const next = (items ?? []).filter((r) => r.id !== deleteTarget.id);
      setItems(next);
      if (selectedResumeId === deleteTarget.id) {
        setSelectedResumeId(next[0]?.id ?? "");
      }
      setNotice(`Removed ${deleteTarget.name}.`);
      setDeleteTarget(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove resume.");
    } finally {
      setBusyDelete(false);
    }
  }

  async function handleCompare() {
    if (!selectedOppId || !activeResume) return;
    setBusyMatch(true);
    setError("");
    setReport(null);
    try {
      const res = await runResumeMatch(
        selectedOppId,
        activeResume.id,
        useAi,
        useAi ? aiProvider : null,
      );
      setReport(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed.");
    } finally {
      setBusyMatch(false);
    }
  }

  async function handleCompareAll() {
    if (!selectedOppId) return;
    setBusyMatch(true);
    setError("");
    try {
      setRanking(await rankResumesForOpportunity(selectedOppId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Local ranking failed.");
    } finally {
      setBusyMatch(false);
    }
  }

  async function handlePreviewTailored() {
    if (!selectedOppId || !activeResume) return;
    setBusyMatch(true);
    setError("");
    try {
      setPreview(await fetchMaterials(selectedOppId, activeResume.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tailored preview unavailable.");
    } finally {
      setBusyMatch(false);
    }
  }

  return (
    <div className="page-wrap">
      <div className="page-header" style={{ alignItems: "center" }}>
        <p className="page-subheading" style={{ marginTop: 0 }}>
          Manage immutable resume versions and evaluate ATS skill coverage locally.
        </p>
      </div>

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

      <form
        className={`upload-dropzone ${dragging ? "dragging" : ""}`}
        onSubmit={handleFormSubmit}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const f = e.dataTransfer.files?.[0];
          if (f) void processFile(f);
        }}
      >
        <UploadCloud size={22} style={{ color: "var(--text-muted)" }} />
        <div style={{ fontSize: 13.5, fontWeight: 500 }}>
          Drop a PDF or DOCX resume here, or choose a file
        </div>
        <div style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
          Up to 10 MB · Text-based files only · Stored locally with no external sharing
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center", marginTop: 6, flexWrap: "wrap", justifyContent: "center" }}>
          <input
            ref={fileInputRef}
            type="file"
            name="file"
            aria-label="Choose resume"
            accept=".pdf,.docx"
            style={{ fontSize: 12.5 }}
          />
          <button type="submit" className="btn btn-primary" disabled={!items || busyUpload}>
            {busyUpload ? "Reading..." : "Add resume"}
          </button>
        </div>
      </form>

      <div className="overview-grid">
        <section className="list-section" aria-label="Resume library">
          <div className="list-section-head">
            <span className="list-section-title">Resume versions</span>
            <span className="nav-badge">{items?.length ?? 0}</span>
          </div>

          {!items ? (
            <div style={{ padding: 16 }}>
              <PageSkeleton rows={2} />
            </div>
          ) : items.length === 0 ? (
            <EmptyState
              icon={<FileText size={18} />}
              title="No resumes uploaded"
              description="Upload your base PDF or DOCX resume above to extract skills and compare against internships."
            />
          ) : (
            items.map((row, idx) => {
              const isSelected = activeResume?.id === row.id;
              return (
                <div
                  key={row.id}
                  className="compact-row"
                  style={{
                    cursor: "pointer",
                    background: isSelected ? "var(--surface-selected)" : undefined,
                  }}
                  onClick={() => {
                    setSelectedResumeId(row.id);
                    setReport(null);
                    setPreview(null);
                  }}
                >
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                      <FileText size={14} style={{ color: "var(--accent)", flexShrink: 0 }} />
                      <span style={{ fontSize: 13.5, fontWeight: 500 }}>{row.name}</span>
                      <span className="badge mono">v{items.length - idx} · {row.id.slice(0, 6)}</span>
                    </div>
                    <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 3 }}>
                      Uploaded {formatIstTimestamp(row.created_at)}
                    </div>
                    {row.skills.length > 0 && (
                      <div className="chip-list" style={{ marginTop: 6 }}>
                        {row.skills.slice(0, 8).map((sk) => (
                          <span key={sk} className="skill-chip">
                            {sk}
                          </span>
                        ))}
                        {row.skills.length > 8 && (
                          <span className="skill-chip">+{row.skills.length - 8}</span>
                        )}
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    className="icon-btn sm"
                    aria-label={`Remove ${row.name}`}
                    disabled={busyDelete}
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteTarget(row);
                    }}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              );
            })
          )}
        </section>

        <section className="surface-panel" aria-label="Resume comparison workspace">
          <div>
            <h3 style={{ fontSize: 14.5, fontWeight: 600 }}>Compare against an internship</h3>
            <p style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 2 }}>
              Inspect matched skills, missing gaps, and ATS readability for{" "}
              <strong>{activeResume?.name ?? "your selected resume"}</strong>.
            </p>
          </div>

          {!activeResume || opportunities.length === 0 ? (
            <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
              {opportunities.length === 0
                ? "Discover or import an internship first to run comparisons."
                : "Select or upload a resume version on the left."}
            </p>
          ) : (
            <>
              <label className="field">
                <span className="field-label">Target internship</span>
                <select
                  className="select"
                  value={selectedOppId}
                  onChange={(e) => {
                    setSelectedOppId(e.target.value);
                    setReport(null);
                    setRanking(null);
                    setPreview(null);
                  }}
                >
                  {opportunities.map(
                    (opp) =>
                      opp.id && (
                        <option key={opp.id} value={opp.id}>
                          {opp.company} — {opp.title}
                        </option>
                      ),
                  )}
                </select>
              </label>

              {aiProvider && (
                <label className="checkbox-row" style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                  <input
                    type="checkbox"
                    checked={useAi}
                    disabled={busyMatch}
                    onChange={(e) => setUseAi(e.target.checked)}
                  />
                  <span>Prioritize missing skills with {aiProvider}</span>
                </label>
              )}

              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={busyMatch}
                  onClick={handleCompare}
                >
                  {busyMatch ? "Comparing..." : "Compare skills"}
                </button>
                {(items?.length ?? 0) > 1 && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={busyMatch}
                    onClick={handleCompareAll}
                  >
                    Rank all versions
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={busyMatch}
                  onClick={handlePreviewTailored}
                >
                  Preview tailored
                </button>
              </div>

              {ranking && (
                <div className="list-section">
                  {ranking.map((r) => (
                    <div key={r.id} className="compact-row">
                      <span style={{ fontSize: 13, fontWeight: 500 }}>{r.name}</span>
                      <span className="badge tabular">
                        {r.score === null ? "No skill evidence" : `${r.score}% match · ATS ${r.ats}/100`}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {report && (
                <div className="surface-panel" style={{ background: "var(--sidebar)" }}>
                  {report.score === null ? (
                    <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
                      No recognized skills in the selected listing.
                    </p>
                  ) : (
                    <>
                      <div style={{ display: "flex", gap: 20 }}>
                        <div>
                          <div className="fact-label">Match score</div>
                          <div style={{ fontSize: 20, fontWeight: 600 }} className="tabular">
                            {report.score}%
                          </div>
                        </div>
                        <div>
                          <div className="fact-label">ATS assessment</div>
                          <div style={{ fontSize: 20, fontWeight: 600 }} className="tabular">
                            {report.ats}/100
                          </div>
                        </div>
                      </div>
                      <div className="detail-section">
                        <span className="section-label">Matched skills</span>
                        <div className="chip-list">
                          {report.matched.length ? (
                            report.matched.map((s) => (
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
                          {report.missing.length ? (
                            report.missing.map((s) => (
                              <span key={s} className="skill-chip missing">
                                {s}
                              </span>
                            ))
                          ) : (
                            <span style={{ fontSize: 12.5, color: "var(--text-muted)" }}>None</span>
                          )}
                        </div>
                      </div>
                      {report.priority.length > 0 && (
                        <div style={{ fontSize: 13 }}>
                          <span style={{ color: "var(--text-muted)" }}>Suggested priorities: </span>
                          <strong>{report.priority.join(", ")}</strong>
                        </div>
                      )}
                      {report.flags && report.flags.length > 0 && (
                        <details style={{ fontSize: 12.5 }}>
                          <summary style={{ cursor: "pointer", color: "var(--text-secondary)", fontWeight: 500 }}>
                            Scoring & readability notes ({report.flags.length})
                          </summary>
                          <ul className="detail-bullets" style={{ fontSize: 12.5, marginTop: 6 }}>
                            {report.flags.map((f) => (
                              <li key={f}>{f}</li>
                            ))}
                          </ul>
                        </details>
                      )}
                    </>
                  )}
                </div>
              )}

              {preview && (
                <details open>
                  <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 500, marginBottom: 6 }}>
                    Tailored resume & diff preview
                  </summary>
                  <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
                    {preview.can_export && (
                      <>
                        <a
                          className="btn btn-secondary btn-sm"
                          href={`/api/v1/opportunities/${encodeURIComponent(selectedOppId)}/materials/${encodeURIComponent(activeResume.id)}?format=pdf`}
                          download
                        >
                          Download PDF
                        </a>
                        <a
                          className="btn btn-secondary btn-sm"
                          href={`/api/v1/opportunities/${encodeURIComponent(selectedOppId)}/materials/${encodeURIComponent(activeResume.id)}?format=docx`}
                          download
                        >
                          Download DOCX
                        </a>
                      </>
                    )}
                  </div>
                  <pre className="pre-block">{preview.text}</pre>
                </details>
              )}
            </>
          )}
        </section>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Remove resume?"
        description={
          deleteTarget
            ? `Remove "${deleteTarget.name}" and its match history? Tracked application history keeps the filename reference.`
            : ""
        }
        confirmLabel="Remove"
        destructive
        busy={busyDelete}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void handleConfirmDelete()}
      />
    </div>
  );
}
