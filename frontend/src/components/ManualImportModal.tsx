import { FormEvent, useEffect, useRef, useState } from "react";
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
    titleInputRef.current?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !submitting) {
        onClose();
      }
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
    if ((parsedMin !== null && (Number.isNaN(parsedMin) || parsedMin < 0)) ||
        (parsedMax !== null && (Number.isNaN(parsedMax) || parsedMax < 0))) {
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
      currency: parsedMin !== null || parsedMax !== null ? (currency.trim() || "INR") : null,
      stipend_period: parsedMin !== null || parsedMax !== null ? (stipendPeriod || null) : null,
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
      className="modal-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget && !submitting) onClose();
      }}
    >
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="import-modal-title"
      >
        <header className="modal-header">
          <div>
            <h2 id="import-modal-title">Import opportunity</h2>
            <p className="quiet">Add a listing manually without server-side URL scraping.</p>
          </div>
          <button
            type="button"
            className="icon-button"
            aria-label="Close import modal"
            disabled={submitting}
            onClick={onClose}
          >
            ✕
          </button>
        </header>

        <form className="modal-body" onSubmit={handleSubmit}>
          {error && (
            <div className="alert error-alert" role="alert">
              {error}
            </div>
          )}

          <div className="form-grid">
            <label className="field">
              <span>Role title *</span>
              <input
                ref={titleInputRef}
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
              <span>Company *</span>
              <input
                type="text"
                required
                maxLength={250}
                placeholder="e.g. Sarvam AI"
                value={company}
                onChange={(e) => setCompany(e.target.value)}
              />
            </label>

            <label className="field">
              <span>Apply URL</span>
              <input
                type="url"
                placeholder="https://..."
                value={applyUrl}
                onChange={(e) => setApplyUrl(e.target.value)}
              />
            </label>

            <label className="field">
              <span>Location</span>
              <input
                type="text"
                maxLength={250}
                placeholder="e.g. Bengaluru, India"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
              />
            </label>

            <label className="field">
              <span>Work mode</span>
              <select
                value={workMode}
                onChange={(e) => setWorkMode(e.target.value as WorkMode)}
              >
                <option value="unknown">Unspecified</option>
                <option value="remote">Remote / online</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">On-site</option>
              </select>
            </label>

            <div className="field-row">
              <label className="field">
                <span>Stipend min</span>
                <input
                  type="number"
                  min={0}
                  placeholder="25000"
                  value={stipendMin}
                  onChange={(e) => setStipendMin(e.target.value)}
                />
              </label>
              <label className="field">
                <span>Stipend max</span>
                <input
                  type="number"
                  min={0}
                  placeholder="40000"
                  value={stipendMax}
                  onChange={(e) => setStipendMax(e.target.value)}
                />
              </label>
            </div>

            <div className="field-row">
              <label className="field">
                <span>Currency</span>
                <input
                  type="text"
                  maxLength={10}
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                />
              </label>
              <label className="field">
                <span>Period</span>
                <select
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
          </div>

          <label className="field">
            <span>Description</span>
            <textarea
              rows={5}
              maxLength={50000}
              placeholder="Paste role responsibilities, eligibility, and required skills..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </label>

          <footer className="modal-footer">
            <button type="button" className="secondary" disabled={submitting} onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="primary" disabled={submitting}>
              {submitting ? "Importing..." : "Import listing"}
            </button>
          </footer>
        </form>
      </div>
    </div>
  );
}
