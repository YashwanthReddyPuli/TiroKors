import { InboxPanel } from "./IntegrationTools";
import { FormEvent, useEffect, useState } from "react";
import { fetchRolePresets, fetchPreferences, patchPreferences } from "../api";
import type { Preferences } from "../types";
import { joinCommaList, splitCommaList } from "../utils";

const workModes = {remote: "Remote / online", hybrid: "Hybrid", onsite: "On-site"};

interface SettingsViewProps {
  apiOnline: boolean;
}

export function SettingsView({ apiOnline }: SettingsViewProps) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const [families, setFamilies] = useState<Record<string, string[]>>({});
  const [presets, setPresets] = useState<Record<string, string[]>>({});
  const [roles, setRoles] = useState<string[]>([]);
  const [custom, setCustom] = useState("");
  const [modes, setModes] = useState<string[]>([]);
  const catalog = presets["All CS + Quant"] ?? [];
  const chosen = Array.from(new Set([...roles, ...splitCommaList(custom)]));
  const [keywords, setKeywords] = useState("");
  const [excludedKeywords, setExcludedKeywords] = useState("");
  const [requiredSkills, setRequiredSkills] = useState("");
  const [preferredSkills, setPreferredSkills] = useState("");
  const [months, setMonths] = useState("");
  const [locations, setLocations] = useState("");
  const [stipendMinInr, setStipendMinInr] = useState("0");
  const [frequencyHours, setFrequencyHours] = useState("12");
  const [aiProvider, setAiProvider] = useState("gemini");
  const [aiModel, setAiModel] = useState("");
  const [notifyTelegram, setNotifyTelegram] = useState(false);
  const [notifyEmail, setNotifyEmail] = useState(false);
  const [notifyDigest, setNotifyDigest] = useState(true);

  const hydrate = (prefs: Preferences, all = catalog) => {
    const selected = prefs.roles.length ? prefs.roles : all;
    setRoles(selected.filter(role => all.includes(role)));
    setCustom(joinCommaList(selected.filter(role => !all.includes(role))));
    setModes(prefs.work_modes?.length ? prefs.work_modes : Object.keys(workModes));
    setKeywords(joinCommaList(prefs.keywords));
    setExcludedKeywords(joinCommaList(prefs.excluded_keywords));
    setRequiredSkills(joinCommaList(prefs.required_skills));
    setPreferredSkills(joinCommaList(prefs.preferred_skills));
    setLocations(joinCommaList(prefs.locations));
    setMonths((prefs.duration_months ?? []).join(", "));
    setStipendMinInr(String(prefs.stipend_min_inr ?? 0));
    setFrequencyHours(String(prefs.discovery_frequency_hours ?? 12));
    setAiProvider(prefs.ai_provider || "gemini");
    setAiModel(prefs.ai_model ?? "");
    setNotifyTelegram(Boolean(prefs.notifications?.telegram));
    setNotifyEmail(Boolean(prefs.notifications?.email));
    setNotifyDigest(Boolean(prefs.notifications?.digest));
  };

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([fetchPreferences(controller.signal), fetchRolePresets(controller.signal)])
      .then(([prefs, choices]) => {
        if (active) {
          setPresets(choices.presets);
          setFamilies(choices.groups);
          hydrate(prefs, choices.presets["All CS + Quant"]);
        }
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

    if (!chosen.length || !modes.length) {
      setError("Select at least one role and one work mode.");
      return;
    }
    const durations = [...new Set(splitCommaList(months).map(Number))];
    if (durations.some(n => !Number.isInteger(n) || n < 1 || n > 60)) {
      setError("Enter whole months between 1 and 60, separated by commas.");
      return;
    }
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
        roles: chosen,
        work_modes: modes,
        duration_months: durations,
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
            <p className="quiet">These filters apply to your next India internship search.</p>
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
            <div className="field span-2">
              <span>Target roles</span>
              <div className="tk-choices" role="group" aria-label="Role presets">
                {Object.entries(presets).map(([name, group]) => (
                  <button type="button" className="secondary" key={name}
                    aria-pressed={chosen.length === group.length && group.every(r => chosen.includes(r))}
                    onClick={() => {setRoles(group); setCustom("");}}>
                    {name}
                  </button>
                ))}
              </div>
              <details className="tk-categories">
                <summary>Customize roles · {chosen.length} selected</summary>
                <button type="button" className="secondary" onClick={() => {setRoles([]); setCustom("");}}>Clear roles</button>
                {Object.entries(families).map(([name, group]) => (
                  <details key={name}>
                    <summary>{name} · {group.filter(r => roles.includes(r)).length}/{group.length}</summary>
                    <div className="tk-choices">
                      <button type="button" className="secondary" onClick={() => setRoles([...new Set([...roles, ...group])])}>Select group</button>
                      <button type="button" className="secondary" onClick={() => setRoles(roles.filter(r => !group.includes(r)))}>Clear group</button>
                    </div>
                    <div className="tk-role-grid">
                      {group.map(role => (
                        <label className="checkbox-inline" key={role}>
                          <input type="checkbox" checked={roles.includes(role)}
                            onChange={e => setRoles(e.target.checked ? [...roles, role] : roles.filter(r => r !== role))} />
                          {role}
                        </label>
                      ))}
                    </div>
                  </details>
                ))}
                <label className="field">
                  <span>Extra title phrases, separated by commas</span>
                  <input value={custom} onChange={e => setCustom(e.target.value)}
                    placeholder="Example: Compiler tooling, XR developer" />
                </label>
              </details>
            </div>

            <div className="field span-2">
              <span>Work modes for new searches</span>
              <div className="tk-choices" role="group" aria-label="Work modes for new searches">
                {Object.entries(workModes).map(([mode, label]) => (
                  <label key={mode} className="checkbox-inline">
                    <input type="checkbox" checked={modes.includes(mode)}
                      onChange={e => setModes(e.target.checked ? [...modes, mode] : modes.filter(m => m !== mode))} />
                    {label}
                  </label>
                ))}
              </div>
              <small className="quiet">Select all three to include listings with an unspecified work mode.</small>
            </div>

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
              <span>Duration in months</span>
              <input type="text" value={months} onChange={e => setMonths(e.target.value)} placeholder="Any duration" />
              <small className="quiet">For example, 3, 6. Leave blank to include listings without a duration.</small>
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
              <select aria-label="AI provider" value={aiProvider} onChange={(e) => setAiProvider(e.target.value)}>
                <option value="gemini">Gemini</option>
                <option value="openai">OpenAI</option>
                <option value="groq">Groq</option>
                <option value="ollama">Local / Ollama</option>
              </select>
            </label>

            <label className="field">
              <span>AI model</span>
              <input
                type="text"
                aria-label="AI model"
                value={aiModel}
                onChange={(e) => setAiModel(e.target.value)}
                placeholder={aiProvider === "gemini" ? "gemini-3.5-flash-lite" : "Enter model name"}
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
                <span>Email alerts (requires SMTP and owner email)</span>
              </label>
              <label className="checkbox-inline">
                <input
                  type="checkbox"
                  checked={notifyTelegram}
                  onChange={(e) => setNotifyTelegram(e.target.checked)}
                />
                <span>Telegram alerts (requires bot token and chat ID)</span>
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

      <InboxPanel provider={aiProvider} model={aiModel} />
    </div>
  );
}
