import { FormEvent, useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { importManualOpportunity } from "../api";
import type { ManualImportPayload, NormalizedOpportunity, WorkMode } from "../types";

interface ManualImportModalProps {
  open: boolean;
  onClose: () => void;
  onImported: (opportunity: NormalizedOpportunity) => void;
}

export function ManualImportModal({ open, onClose, onImported }: ManualImportModalProps) {
  const [title, setTitle] = useState("");
  const [company, setCompany] = useState("");
  const [applyUrl, setApplyUrl] = useState("");
  const [location, setLocation] = useState("");
  const [workMode, setWorkMode] = useState<WorkMode>("unknown");
  const [stipendMin, setStipendMin] = useState("");
  const [stipendMax, setStipendMax] = useState("");
  const [currency, setCurrency] = useState("INR");
  const [stipendPeriod, setStipendPeriod] = useState("month");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const titleInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement;
    titleInputRef.current?.focus({ preventScroll: true });
    return () => {
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus({ preventScroll: true });
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !submitting) onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, submitting, onClose]);

  if (!open) return null;

  const resetForm = () => {
    setTitle("");
    setCompany("");
    setApplyUrl("");
    setLocation("");
    setWorkMode("unknown");
    setStipendMin("");
    setStipendMax("");
    setCurrency("INR");
    setStipendPeriod("month");
    setDescription("");
    setError(null);
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);

    if (title.trim().length < 2) {
      setError("Title must be at least 2 characters.");
      return;
    }
    if (!company.trim()) {
      setError("Company is required.");
      return;
    }

    const parsedMin = stipendMin.trim() ? Number(stipendMin) : null;
    const parsedMax = stipendMax.trim() ? Number(stipendMax) : null;
    if (
      (parsedMin !== null && (Number.isNaN(parsedMin) || parsedMin < 0)) ||
      (parsedMax !== null && (Number.isNaN(parsedMax) || parsedMax < 0))
    ) {
      setError("Stipend values must be non-negative numbers.");
      return;
    }
    if (parsedMin !== null && parsedMax !== null && parsedMin > parsedMax) {
      setError("Minimum stipend cannot exceed maximum stipend.");
      return;
    }

    const payload: ManualImportPayload = {
      title: title.trim(),
      company: company.trim(),
      apply_url: applyUrl.trim() || null,
      location: location.trim() || null,
      work_mode: workMode,
      description: description.trim() || null,
      stipend_min: parsedMin,
      stipend_max: parsedMax,
      currency: parsedMin !== null || parsedMax !== null ? currency.trim() || "INR" : null,
      stipend_period: parsedMin !== null || parsedMax !== null ? stipendPeriod || null : null,
    };

    setSubmitting(true);
    try {
      const created = await importManualOpportunity(payload);
      resetForm();
      onImported(created);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to import opportunity.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget && !submitting) onClose();
      }}
    >
      <div
        className="modal-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="import-modal-title"
      >
        <div className="panel-head">
          <div>
            <h2 id="import-modal-title" style={{ fontSize: 16, fontWeight: 600 }}>
              Import opportunity
            </h2>
            <p style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 2 }}>
              Paste the listing details. The link stays unopened.
            </p>
          </div>
          <button
            type="button"
            className="icon-btn sm"
            aria-label="Close import modal"
            disabled={submitting}
            onClick={onClose}
          >
            <X size={16} />
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", minHeight: 0, flex: 1 }}>
          <div className="panel-body">
            {error && (
              <div className="inline-alert err" role="alert">
                {error}
              </div>
            )}

            <div className="grid-2">
              <label className="field">
                <span className="field-label">Role title *</span>
                <input
                  ref={titleInputRef}
                  className="input"
                  type="text"
                  required
                  minLength={2}
                  maxLength={300}
                  placeholder="e.g. Machine Learning Intern"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
              </label>

              <label className="field">
                <span className="field-label">Company *</span>
                <input
                  className="input"
                  type="text"
                  required
                  maxLength={250}
                  placeholder="e.g. Sarvam AI"
                  value={company}
                  onChange={(e) => setCompany(e.target.value)}
                />
              </label>

              <label className="field">
                <span className="field-label">Apply URL</span>
                <input
                  className="input"
                  type="url"
                  placeholder="https://..."
                  value={applyUrl}
                  onChange={(e) => setApplyUrl(e.target.value)}
                />
              </label>

              <label className="field">
                <span className="field-label">Location</span>
                <input
                  className="input"
                  type="text"
                  maxLength={250}
                  placeholder="e.g. Bengaluru, India"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                />
              </label>

              <label className="field">
                <span className="field-label">Work mode</span>
                <select
                  className="select"
                  value={workMode}
                  onChange={(e) => setWorkMode(e.target.value as WorkMode)}
                >
                  <option value="unknown">Unspecified</option>
                  <option value="remote">Remote / online</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="onsite">On-site</option>
                </select>
              </label>

              <div className="grid-2" style={{ gap: 8 }}>
                <label className="field">
                  <span className="field-label">Stipend min</span>
                  <input
                    className="input"
                    type="number"
                    min={0}
                    placeholder="25000"
                    value={stipendMin}
                    onChange={(e) => setStipendMin(e.target.value)}
                  />
                </label>
                <label className="field">
                  <span className="field-label">Stipend max</span>
                  <input
                    className="input"
                    type="number"
                    min={0}
                    placeholder="40000"
                    value={stipendMax}
                    onChange={(e) => setStipendMax(e.target.value)}
                  />
                </label>
              </div>

              <label className="field">
                <span className="field-label">Currency</span>
                <input
                  className="input"
                  type="text"
                  maxLength={10}
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                />
              </label>

              <label className="field">
                <span className="field-label">Period</span>
                <select
                  className="select"
                  value={stipendPeriod}
                  onChange={(e) => setStipendPeriod(e.target.value)}
                >
                  <option value="month">Per month</option>
                  <option value="week">Per week</option>
                  <option value="total">Total</option>
                  <option value="">Unspecified</option>
                </select>
              </label>
            </div>

            <label className="field">
              <span className="field-label">Description</span>
              <textarea
                className="textarea"
                rows={4}
                maxLength={50000}
                placeholder="Paste role responsibilities, eligibility, and required skills..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </label>
          </div>

          <div className="panel-foot">
            <button type="button" className="btn btn-secondary" disabled={submitting} onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Importing..." : "Import listing"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
