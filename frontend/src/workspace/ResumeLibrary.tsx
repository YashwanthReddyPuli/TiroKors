import { useMemo, useRef, useState } from "react";
import { formatIstDateTime } from "./format";
import type { ResumeDiffView, ResumeVersionItem, WorkspaceDataState } from "./types";
import { WorkspaceStateBanner } from "./WorkspaceStateBanner";
import "./workspace.css";

export interface ResumeLibraryProps {
  versions: ResumeVersionItem[];
  state?: WorkspaceDataState;
  errorMessage?: string | null;
  selectedVersionId?: string | null;
  diff?: ResumeDiffView | null;
  busy?: boolean;
  onSelectVersion?: (versionId: string) => void;
  onCompareVersions?: (baseVersionId: string, targetVersionId: string) => void;
  onUploadResume?: (file: File) => Promise<void> | void;
  onTailorResume?: (versionId: string) => Promise<void> | void;
  onExportDocument?: (versionId: string, format: "pdf" | "docx") => Promise<void> | void;
  onRetry?: () => void;
}

function computeSimpleLineDiff(baseText: string, targetText: string): {
  added: string[];
  removed: string[];
} {
  const baseLines = new Set(baseText.split("\n"));
  const targetLines = new Set(targetText.split("\n"));
  const added = targetText.split("\n").filter((line) => line.trim() && !baseLines.has(line));
  const removed = baseText.split("\n").filter((line) => line.trim() && !targetLines.has(line));
  return { added, removed };
}

export function ResumeLibrary({
  versions,
  state = versions.length === 0 ? "empty" : "ready",
  errorMessage,
  selectedVersionId,
  diff,
  busy = false,
  onSelectVersion,
  onCompareVersions,
  onUploadResume,
  onTailorResume,
  onExportDocument,
  onRetry,
}: ResumeLibraryProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [compareBaseId, setCompareBaseId] = useState<string>(versions[0]?.versionId ?? "");

  const activeVersion = useMemo(
    () => versions.find((v) => v.versionId === selectedVersionId) ?? versions[0] ?? null,
    [versions, selectedVersionId],
  );

  const compareBase = useMemo(
    () => versions.find((v) => v.versionId === compareBaseId) ?? versions[0] ?? null,
    [versions, compareBaseId],
  );

  const localDiff = useMemo(() => {
    if (diff) {
      return { added: diff.addedLines, removed: diff.removedLines };
    }
    if (!compareBase || !activeVersion || compareBase.versionId === activeVersion.versionId) {
      return null;
    }
    return computeSimpleLineDiff(compareBase.renderedText, activeVersion.renderedText);
  }, [diff, compareBase, activeVersion]);

  async function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !onUploadResume) return;
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
      setUploadError("Only PDF and DOCX files are supported.");
      return;
    }
    setUploadError(null);
    await onUploadResume(file);
  }

  return (
    <section className="tk-ws-section" aria-label="Resume library">
      <header className="tk-ws-header">
        <div>
          <h2 className="tk-ws-title">Resume library</h2>
          <p className="tk-ws-subtitle">
            Immutable resume versions, evidence-backed tailoring, and before/after diffs.
          </p>
        </div>
        <div className="tk-ws-actions">
          {onUploadResume && (
            <>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx"
                className="tk-ws-sr-only"
                aria-label="Upload PDF or DOCX resume"
                onChange={handleFileChange}
              />
              <button
                type="button"
                className="tk-ws-btn tk-ws-btn-primary"
                disabled={busy}
                onClick={() => fileInputRef.current?.click()}
              >
                Upload PDF / DOCX
              </button>
            </>
          )}
        </div>
      </header>

      {uploadError && (
        <div className="tk-ws-alert tk-ws-alert-error" role="alert">
          {uploadError}
        </div>
      )}

      {state !== "ready" ? (
        <WorkspaceStateBanner
          state={state}
          title={
            state === "loading"
              ? "Loading resume versions"
              : state === "unavailable"
                ? "Resume service not connected"
                : state === "error"
                  ? "Could not load resumes"
                  : "No resumes uploaded yet"
          }
          description={
            errorMessage ||
            (state === "unavailable"
              ? "Resume extraction and tailoring endpoints (TK-06 / TK-07) are not yet wired."
              : state === "empty"
                ? "Upload a PDF or DOCX resume to extract structured facts and create your first version."
                : "Please wait or retry.")
          }
          onRetry={onRetry}
        />
      ) : (
        <div className="tk-ws-two-col">
          <div className="tk-ws-list" role="listbox" aria-label="Resume versions">
            {versions.map((ver) => {
              const isSelected = ver.versionId === activeVersion?.versionId;
              return (
                <button
                  key={ver.versionId}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  className={`tk-ws-list-item ${isSelected ? "is-selected" : ""}`}
                  onClick={() => onSelectVersion?.(ver.versionId)}
                >
                  <div className="tk-ws-row-between">
                    <strong>{ver.label}</strong>
                    {ver.atsReport && (
                      <span className="tk-ws-pill">ATS est. {ver.atsReport.scoreEstimate}%</span>
                    )}
                  </div>
                  <div className="tk-ws-meta">
                    <span>{ver.filename || "Structured version"}</span>
                    <span>·</span>
                    <span>{formatIstDateTime(ver.createdAt)}</span>
                  </div>
                  <div className="tk-ws-hash">SHA-256: {ver.contentSha256.slice(0, 12)}…</div>
                  {ver.isScannedOrUnreadable && (
                    <div className="tk-ws-badge-warn">Scanned / unreadable warning</div>
                  )}
                </button>
              );
            })}
          </div>

          {activeVersion && (
            <div className="tk-ws-detail">
              <div className="tk-ws-row-between">
                <div>
                  <h3 className="tk-ws-detail-title">{activeVersion.label}</h3>
                  <div className="tk-ws-meta">
                    <span>Version {activeVersion.versionId.slice(0, 8)}</span>
                    {activeVersion.parentVersionId && (
                      <span>· Parent {activeVersion.parentVersionId.slice(0, 8)}</span>
                    )}
                  </div>
                </div>
                <div className="tk-ws-actions">
                  {onTailorResume && (
                    <button
                      type="button"
                      className="tk-ws-btn tk-ws-btn-secondary"
                      disabled={busy}
                      onClick={() => onTailorResume(activeVersion.versionId)}
                    >
                      Tailor version
                    </button>
                  )}
                  {onExportDocument && (
                    <>
                      <button
                        type="button"
                        className="tk-ws-btn tk-ws-btn-secondary"
                        disabled={busy}
                        onClick={() => onExportDocument(activeVersion.versionId, "pdf")}
                      >
                        Export PDF
                      </button>
                      <button
                        type="button"
                        className="tk-ws-btn tk-ws-btn-secondary"
                        disabled={busy}
                        onClick={() => onExportDocument(activeVersion.versionId, "docx")}
                      >
                        Export DOCX
                      </button>
                    </>
                  )}
                </div>
              </div>

              {activeVersion.extractionWarnings && activeVersion.extractionWarnings.length > 0 && (
                <div className="tk-ws-alert tk-ws-alert-warn" role="status">
                  {activeVersion.extractionWarnings.join(" ")}
                </div>
              )}

              {activeVersion.atsReport && (
                <div className="tk-ws-card">
                  <div className="tk-ws-card-label">ATS heuristic &amp; skill gap (estimate only)</div>
                  <div className="tk-ws-meta">
                    <span>Score estimate: {activeVersion.atsReport.scoreEstimate}/100</span>
                    <span>· Coverage: {Math.round(activeVersion.atsReport.keywordCoverage * 100)}%</span>
                  </div>
                  <div className="tk-ws-chips">
                    {activeVersion.atsReport.matchedKeywords.map((kw) => (
                      <span key={kw} className="tk-ws-chip tk-ws-chip-ok">✓ {kw}</span>
                    ))}
                    {activeVersion.atsReport.missingKeywords.map((kw) => (
                      <span key={kw} className="tk-ws-chip tk-ws-chip-warn">Missing: {kw}</span>
                    ))}
                  </div>
                </div>
              )}

              <div className="tk-ws-card">
                <div className="tk-ws-row-between">
                  <span className="tk-ws-card-label">Version comparison</span>
                  <label className="tk-ws-inline-label">
                    <span>Compare against:</span>
                    <select
                      value={compareBase?.versionId ?? ""}
                      onChange={(e) => {
                        setCompareBaseId(e.target.value);
                        onCompareVersions?.(e.target.value, activeVersion.versionId);
                      }}
                    >
                      {versions.map((v) => (
                        <option key={v.versionId} value={v.versionId}>
                          {v.label}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                {localDiff ? (
                  <div className="tk-ws-diff" aria-label="Before and after version diff">
                    {localDiff.removed.map((line, i) => (
                      <div key={`r-${i}`} className="tk-ws-diff-rem">- {line}</div>
                    ))}
                    {localDiff.added.map((line, i) => (
                      <div key={`a-${i}`} className="tk-ws-diff-add">+ {line}</div>
                    ))}
                    {localDiff.added.length === 0 && localDiff.removed.length === 0 && (
                      <p className="tk-ws-muted">No line differences between selected versions.</p>
                    )}
                  </div>
                ) : (
                  <p className="tk-ws-muted">Select a different base version to view changes.</p>
                )}
              </div>

              <div className="tk-ws-card">
                <div className="tk-ws-card-label">Rendered resume text</div>
                <pre className="tk-ws-pre">{activeVersion.renderedText}</pre>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
