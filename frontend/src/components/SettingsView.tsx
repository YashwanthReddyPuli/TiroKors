import { FormEvent, useEffect, useState } from "react";
import { fetchPreferences, patchPreferences } from "../api";
import type { Preferences } from "../types";
import { joinCommaList, splitCommaList } from "../utils";

interface SettingsViewProps {
  apiOnline: boolean;
}

export function SettingsView({ apiOnline }: SettingsViewProps) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const [roles, setRoles] = useState("");
  const [keywords, setKeywords] = useState("");
  const [excludedKeywords, setExcludedKeywords] = useState("");
  const [requiredSkills, setRequiredSkills] = useState("");
  const [preferredSkills, setPreferredSkills] = useState("");
  const [locations, setLocations] = useState("");
  const [stipendMinInr, setStipendMinInr] = useState("0");
  const [frequencyHours, setFrequencyHours] = useState("12");
  const [aiProvider, setAiProvider] = useState("gemini");
  const [aiModel, setAiModel] = useState("gemini-2.5-flash");
  const [notifyTelegram, setNotifyTelegram] = useState(false);
  const [notifyEmail, setNotifyEmail] = useState(false);
  const [notifyDigest, setNotifyDigest] = useState(true);

  const hydrate = (prefs: Preferences) => {
    setRoles(joinCommaList(prefs.roles));
    setKeywords(joinCommaList(prefs.keywords));
    setExcludedKeywords(joinCommaList(prefs.excluded_keywords));
    setRequiredSkills(joinCommaList(prefs.required_skills));
    setPreferredSkills(joinCommaList(prefs.preferred_skills));
    setLocations(joinCommaList(prefs.locations));
    setStipendMinInr(String(prefs.stipend_min_inr ?? 0));
    setFrequencyHours(String(prefs.discovery_frequency_hours ?? 12));
    setAiProvider(prefs.ai_provider || "gemini");
    setAiModel(prefs.ai_model || "gemini-2.5-flash");
    setNotifyTelegram(Boolean(prefs.notifications?.telegram));
    setNotifyEmail(Boolean(prefs.notifications?.email));
    setNotifyDigest(Boolean(prefs.notifications?.digest));
  };

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setLoading(true);
    setError(null);
    fetchPreferences(controller.signal)
      .then((prefs) => {
        if (active) hydrate(prefs);
      })
      .catch((err) => {
        if (active && !(err instanceof DOMException && err.name === "AbortError")) {
          setError(err instanceof Error ? err.message : "Could not load preferences.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [apiOnline]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSavedNotice(null);

    const parsedStipend = Number(stipendMinInr);
    const parsedFreq = Number(frequencyHours);
    if (Number.isNaN(parsedStipend) || parsedStipend < 0) {
      setError("Minimum stipend must be 0 or greater.");
      return;
    }
    if (Number.isNaN(parsedFreq) || parsedFreq < 1) {
      setError("Discovery frequency must be at least 1 hour.");
      return;
    }

    setSaving(true);
    try {
      const updated = await patchPreferences({
        roles: splitCommaList(roles),
        keywords: splitCommaList(keywords),
        excluded_keywords: splitCommaList(excludedKeywords),
        required_skills: splitCommaList(requiredSkills),
        preferred_skills: splitCommaList(preferredSkills),
        locations: splitCommaList(locations),
        stipend_min_inr: parsedStipend,
        discovery_frequency_hours: parsedFreq,
        ai_provider: aiProvider.trim(),
        ai_model: aiModel.trim(),
        notifications: {
          telegram: notifyTelegram,
          email: notifyEmail,
          digest: notifyDigest,
        },
      });
      hydrate(updated);
      setSavedNotice("Preferences saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="settings-layout">
      <section className="panel settings-panel" aria-labelledby="prefs-heading">
        <header className="panel-header">
          <div>
            <h2 id="prefs-heading">Discovery & matching preferences</h2>
            <p className="quiet">Comma-separated lists control role filtering and discovery.</p>
          </div>
          {loading && <span className="tag">Loading...</span>}
        </header>

        <form className="settings-form" onSubmit={handleSubmit}>
          {error && (
            <div className="alert error-alert" role="alert">
              {error}
            </div>
          )}
          {savedNotice && (
            <div className="alert success-alert" role="status">
              {savedNotice}
            </div>
          )}

          <div className="form-grid">
            <label className="field span-2">
              <span>Target roles</span>
              <input
                type="text"
                value={roles}
                onChange={(e) => setRoles(e.target.value)}
                placeholder="Artificial Intelligence, Machine Learning, Data Science"
              />
            </label>

            <label className="field">
              <span>Include keywords</span>
              <input
                type="text"
                value={keywords}
                onChange={(e) => setKeywords(e.target.value)}
                placeholder="intern, internship, python, pytorch"
              />
            </label>

            <label className="field">
              <span>Excluded keywords</span>
              <input
                type="text"
                value={excludedKeywords}
                onChange={(e) => setExcludedKeywords(e.target.value)}
                placeholder="senior, staff, principal, director"
              />
            </label>

            <label className="field">
              <span>Required skills</span>
              <input
                type="text"
                value={requiredSkills}
                onChange={(e) => setRequiredSkills(e.target.value)}
                placeholder="Python, SQL"
              />
            </label>

            <label className="field">
              <span>Preferred skills</span>
              <input
                type="text"
                value={preferredSkills}
                onChange={(e) => setPreferredSkills(e.target.value)}
                placeholder="PyTorch, FastAPI, LangGraph"
              />
            </label>

            <label className="field span-2">
              <span>Preferred locations</span>
              <input
                type="text"
                value={locations}
                onChange={(e) => setLocations(e.target.value)}
                placeholder="India, Bengaluru, Hyderabad, Remote (India)"
              />
            </label>

            <label className="field">
              <span>Minimum stipend (INR / month)</span>
              <input
                type="number"
                min={0}
                value={stipendMinInr}
                onChange={(e) => setStipendMinInr(e.target.value)}
              />
            </label>

            <label className="field">
              <span>Discovery frequency (hours)</span>
              <input
                type="number"
                min={1}
                max={168}
                value={frequencyHours}
                onChange={(e) => setFrequencyHours(e.target.value)}
              />
            </label>

            <label className="field">
              <span>AI provider</span>
              <select value={aiProvider} onChange={(e) => setAiProvider(e.target.value)}>
                <option value="gemini">Gemini</option>
                <option value="openai">OpenAI</option>
                <option value="anthropic">Anthropic</option>
                <option value="local">Local / Ollama</option>
              </select>
            </label>

            <label className="field">
              <span>AI model</span>
              <input
                type="text"
                value={aiModel}
                onChange={(e) => setAiModel(e.target.value)}
                placeholder="gemini-2.5-flash"
              />
            </label>
          </div>

          <fieldset className="fieldset">
            <legend>Notification preferences</legend>
            <div className="checkbox-group">
              <label className="checkbox-inline">
                <input
                  type="checkbox"
                  checked={notifyDigest}
                  onChange={(e) => setNotifyDigest(e.target.checked)}
                />
                <span>Daily digest summary</span>
              </label>
              <label className="checkbox-inline">
                <input
                  type="checkbox"
                  checked={notifyEmail}
                  onChange={(e) => setNotifyEmail(e.target.checked)}
                />
                <span>Email alerts (requires Gmail integration)</span>
              </label>
              <label className="checkbox-inline">
                <input
                  type="checkbox"
                  checked={notifyTelegram}
                  onChange={(e) => setNotifyTelegram(e.target.checked)}
                />
                <span>Telegram alerts (requires bot token)</span>
              </label>
            </div>
          </fieldset>

          <div className="settings-actions">
            <button type="submit" className="primary" disabled={loading || saving}>
              {saving ? "Saving..." : "Save preferences"}
            </button>
          </div>
        </form>
      </section>

      <aside className="integrations-stack" aria-label="External integrations">
        <section className="panel integration-card">
          <header className="panel-header">
            <h2>Gmail integration</h2>
            <span className="pill health-unconfigured">Not configured</span>
          </header>
          <div className="integration-body">
            <p className="quiet">
              Read-only Gmail ingestion for job alert emails and application status updates is not
              connected yet. OAuth credentials must be configured on the backend before enabling.
            </p>
          </div>
        </section>

        <section className="panel integration-card">
          <header className="panel-header">
            <h2>Telegram bot</h2>
            <span className="pill health-unconfigured">Not configured</span>
          </header>
          <div className="integration-body">
            <p className="quiet">
              Telegram digest and approval notifications are inactive because no bot token or chat
              ID is configured in this environment.
            </p>
          </div>
        </section>
      </aside>
    </div>
  );
}
