import { FormEvent, useEffect, useState } from "react";
import {
  Bell,
  Compass,
  Cpu,
  Download,
  ListFilter,
  Mail,
  Palette,
  Settings,
  Shield,
  Terminal,
} from "lucide-react";
import {
  connectGmail,
  disconnectGmail,
  fetchNotifications,
  fetchPreferences,
  fetchRolePresets,
  finishGmail,
  patchPreferences,
} from "../api";
import { PageSkeleton } from "../components/ui/Skeleton";
import type { NotificationsResponse, Preferences, ThemePreference } from "../types";
import { joinCommaList, splitCommaList } from "../utils";
import { formatIstDateTime } from "../workspace";

const workModes = { remote: "Remote / online", hybrid: "Hybrid", onsite: "On-site" };

type SettingsTab =
  | "general"
  | "appearance"
  | "discovery"
  | "roles"
  | "ai"
  | "gmail"
  | "notifications"
  | "privacy"
  | "advanced";

const SETTINGS_NAV: { id: SettingsTab; label: string; icon: typeof Settings }[] = [
  { id: "general", label: "General", icon: Settings },
  { id: "appearance", label: "Appearance", icon: Palette },
  { id: "discovery", label: "Discovery", icon: Compass },
  { id: "roles", label: "Roles and skills", icon: ListFilter },
  { id: "ai", label: "AI provider", icon: Cpu },
  { id: "gmail", label: "Gmail integration", icon: Mail },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "privacy", label: "Data and privacy", icon: Shield },
  { id: "advanced", label: "Advanced", icon: Terminal },
];

const callbackParams =
  window.location.pathname === "/gmail-return" ? new URLSearchParams(window.location.search) : null;
if (callbackParams) {
  window.history.replaceState(null, "", "/#settings");
}
let finishingGmail: Promise<unknown> | undefined;

interface SettingsViewProps {
  apiOnline: boolean;
  themePreference: ThemePreference;
  onChangeTheme: (next: ThemePreference) => void;
  onToast: (text: string, tone?: "info" | "success" | "error") => void;
}

export function SettingsView({
  apiOnline,
  themePreference,
  onChangeTheme,
  onToast,
}: SettingsViewProps) {
  const [tab, setTab] = useState<SettingsTab>(() => (callbackParams ? "gmail" : "general"));
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const [families, setFamilies] = useState<Record<string, string[]>>({});
  const [presets, setPresets] = useState<Record<string, string[]>>({});
  const [roleSearch, setRoleSearch] = useState("");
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

  const [inbox, setInbox] = useState<NotificationsResponse | null>(null);
  const [gmailError, setGmailError] = useState("");

  const hydrate = (prefs: Preferences, all = catalog) => {
    const selected = prefs.roles.length ? prefs.roles : all;
    setRoles(selected.filter((r) => all.includes(r)));
    setCustom(joinCommaList(selected.filter((r) => !all.includes(r))));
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

  async function refreshInbox() {
    try {
      if (callbackParams && callbackParams.has("code") && !finishingGmail) {
        const st = callbackParams.get("state") ?? "";
        const cd = callbackParams.get("code") ?? "";
        callbackParams.delete("code");
        callbackParams.delete("state");
        finishingGmail = finishGmail(st, cd);
        await finishingGmail;
      }
      setInbox(await fetchNotifications());
      setGmailError("");
    } catch {
      setGmailError("Could not refresh integration status. Check your connection and Gmail setup.");
    }
  }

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
    void refreshInbox();
    return () => {
      active = false;
      controller.abort();
    };
  }, [apiOnline]);

  const handleSubmit = async (event?: FormEvent) => {
    event?.preventDefault();
    setError(null);
    setSavedNotice(null);

    if (!chosen.length || !modes.length) {
      setError("Select at least one role and one work mode.");
      return;
    }
    const durations = [...new Set(splitCommaList(months).map(Number))];
    if (durations.some((n) => !Number.isInteger(n) || n < 1 || n > 60)) {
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

  const worker = inbox?.worker;
  const roleSearchLower = roleSearch.trim().toLowerCase();

  return (
    <div className="page-wrap">
      <div className="page-header" style={{ alignItems: "center" }}>
        <h2 className="page-heading">Preferences</h2>
        <button
          type="button"
          className="btn btn-primary"
          disabled={loading || saving}
          onClick={() => void handleSubmit()}
        >
          {saving ? "Saving..." : "Save preferences"}
        </button>
      </div>

      {error && (
        <div className="inline-alert err" role="alert">
          {error}
        </div>
      )}
      {savedNotice && (
        <div className="inline-alert ok" role="status">
          {savedNotice}
        </div>
      )}

      {loading ? (
        <PageSkeleton rows={4} />
      ) : (
        <div className="settings-shell">
          <select
            className="select settings-mobile-nav"
            aria-label="Settings section"
            value={tab}
            onChange={(event) => setTab(event.target.value as SettingsTab)}
          >
            {SETTINGS_NAV.map((item) => (
              <option key={item.id} value={item.id}>{item.label}</option>
            ))}
          </select>
          <nav className="settings-nav" aria-label="Settings sections">
            {SETTINGS_NAV.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`settings-nav-item ${tab === item.id ? "active" : ""}`}
                  aria-current={tab === item.id ? "page" : undefined}
                  onClick={() => setTab(item.id)}
                >
                  <Icon size={15} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          <form className="settings-content" onSubmit={handleSubmit}>
            {tab === "general" && (
              <section className="surface-panel" aria-label="General settings">
                <h3 style={{ fontSize: 15, fontWeight: 600 }}>General workspace</h3>
                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">Discovery frequency (hours)</span>
                    <input
                      type="number"
                      min={1}
                      max={168}
                      className="input"
                      value={frequencyHours}
                      onChange={(e) => setFrequencyHours(e.target.value)}
                    />
                  </label>
                  <div className="field">
                    <span className="field-label">Default geographic scope</span>
                    <div className="input" style={{ display: "flex", alignItems: "center", color: "var(--text-secondary)" }}>
                      India & India-eligible remote
                    </div>
                  </div>
                </div>
                <div className="field-hint">
                  Times are shown in IST. Stipends default to INR.
                </div>
              </section>
            )}

            {tab === "appearance" && (
              <section className="surface-panel" aria-label="Appearance settings">
                <h3 style={{ fontSize: 15, fontWeight: 600 }}>Theme</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  Follows system preference by default or locks to your chosen theme. Stored only as a UI preference.
                </p>
                <div className="segmented" role="group" aria-label="Theme selection">
                  {(["system", "dark", "light"] as const).map((t) => (
                    <button
                      key={t}
                      type="button"
                      className={`seg-btn ${themePreference === t ? "active" : ""}`}
                      aria-pressed={themePreference === t}
                      onClick={() => onChangeTheme(t)}
                    >
                      {t[0].toUpperCase() + t.slice(1)}
                    </button>
                  ))}
                </div>
              </section>
            )}

            {tab === "discovery" && (
              <section className="surface-panel" aria-label="Discovery preferences">
                <h3 style={{ fontSize: 15, fontWeight: 600 }}>Discovery preferences</h3>

                <div className="field">
                  <span className="field-label">Work modes for new searches</span>
                  <div style={{ display: "flex", gap: 16, flexWrap: "wrap", paddingTop: 4 }} role="group" aria-label="Work modes for new searches">
                    {Object.entries(workModes).map(([mode, label]) => (
                      <label key={mode} className="checkbox-row">
                        <input
                          type="checkbox"
                          checked={modes.includes(mode)}
                          onChange={(e) =>
                            setModes(e.target.checked ? [...modes, mode] : modes.filter((m) => m !== mode))
                          }
                        />
                        <span>{label}</span>
                      </label>
                    ))}
                  </div>
                  <span className="field-hint">
                    Select all three to include listings with an unspecified work mode.
                  </span>
                </div>

                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">Minimum stipend (INR / month)</span>
                    <input
                      type="number"
                      min={0}
                      className="input"
                      value={stipendMinInr}
                      onChange={(e) => setStipendMinInr(e.target.value)}
                    />
                  </label>
                  <label className="field">
                    <span className="field-label">Duration in months</span>
                    <input
                      type="text"
                      className="input"
                      placeholder="Any duration (e.g. 3, 6)"
                      value={months}
                      onChange={(e) => setMonths(e.target.value)}
                    />
                  </label>
                </div>

                <label className="field">
                  <span className="field-label">Preferred locations</span>
                  <input
                    type="text"
                    className="input"
                    value={locations}
                    onChange={(e) => setLocations(e.target.value)}
                    placeholder="India, Bengaluru, Hyderabad, Remote (India)"
                  />
                </label>

                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">Include keywords</span>
                    <input
                      type="text"
                      className="input"
                      value={keywords}
                      onChange={(e) => setKeywords(e.target.value)}
                      placeholder="intern, internship, python"
                    />
                  </label>
                  <label className="field">
                    <span className="field-label">Excluded keywords</span>
                    <input
                      type="text"
                      className="input"
                      value={excludedKeywords}
                      onChange={(e) => setExcludedKeywords(e.target.value)}
                      placeholder="senior, staff, principal"
                    />
                  </label>
                </div>
              </section>
            )}

            {tab === "roles" && (
              <section className="surface-panel" aria-label="Roles and skills">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <div>
                    <h3 style={{ fontSize: 15, fontWeight: 600 }}>Target roles & skills</h3>
                    <span style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                      {chosen.length} role{chosen.length === 1 ? "" : "s"} selected
                    </span>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => {
                      setRoles([]);
                      setCustom("");
                    }}
                  >
                    Clear roles
                  </button>
                </div>

                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }} role="group" aria-label="Role presets">
                  {Object.entries(presets).map(([name, group]) => {
                    const active = chosen.length === group.length && group.every((r) => chosen.includes(r));
                    return (
                      <button
                        type="button"
                        key={name}
                        className={`btn btn-sm ${active ? "btn-primary" : "btn-secondary"}`}
                        aria-pressed={active}
                        onClick={() => {
                          setRoles(group);
                          setCustom("");
                        }}
                      >
                        {name}
                      </button>
                    );
                  })}
                </div>

                <input
                  type="search"
                  className="input"
                  aria-label="Filter role categories"
                  placeholder="Search role categories…"
                  value={roleSearch}
                  onChange={(e) => setRoleSearch(e.target.value)}
                />

                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {Object.entries(families).map(([family, group]) => {
                    const visibleGroup = roleSearchLower
                      ? group.filter((r) => r.toLowerCase().includes(roleSearchLower))
                      : group;
                    if (visibleGroup.length === 0) return null;
                    const selectedInGroup = group.filter((r) => roles.includes(r)).length;
                    return (
                      <details
                        key={family}
                        open={Boolean(roleSearchLower)}
                        style={{
                          border: "1px solid var(--border)",
                          borderRadius: "var(--r-sm)",
                          padding: "8px 12px",
                          background: "var(--sidebar)",
                        }}
                      >
                        <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 500, display: "flex", justifyContent: "space-between" }}>
                          <span>
                            {family} · {selectedInGroup}/{group.length}
                          </span>
                        </summary>
                        <div style={{ display: "flex", gap: 6, marginTop: 8 }}>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => setRoles([...new Set([...roles, ...group])])}
                          >
                            Select group
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={() => setRoles(roles.filter((r) => !group.includes(r)))}
                          >
                            Clear group
                          </button>
                        </div>
                        <div className="role-grid">
                          {visibleGroup.map((role) => (
                            <label className="checkbox-row" key={role} style={{ fontSize: 12.5 }}>
                              <input
                                type="checkbox"
                                checked={roles.includes(role)}
                                onChange={(e) =>
                                  setRoles(
                                    e.target.checked ? [...roles, role] : roles.filter((r) => r !== role),
                                  )
                                }
                              />
                              <span>{role}</span>
                            </label>
                          ))}
                        </div>
                      </details>
                    );
                  })}
                </div>

                <label className="field">
                  <span className="field-label">Custom title phrases (comma-separated)</span>
                  <input
                    className="input"
                    value={custom}
                    onChange={(e) => setCustom(e.target.value)}
                    placeholder="Compiler tooling, XR developer"
                  />
                </label>

                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">Required skills</span>
                    <input
                      className="input"
                      value={requiredSkills}
                      onChange={(e) => setRequiredSkills(e.target.value)}
                      placeholder="Python, SQL"
                    />
                  </label>
                  <label className="field">
                    <span className="field-label">Preferred skills</span>
                    <input
                      className="input"
                      value={preferredSkills}
                      onChange={(e) => setPreferredSkills(e.target.value)}
                      placeholder="PyTorch, FastAPI, LangGraph"
                    />
                  </label>
                </div>
              </section>
            )}

            {tab === "ai" && (
              <section className="surface-panel" aria-label="AI provider settings">
                <h3 style={{ fontSize: 15, fontWeight: 600 }}>AI gap prioritization</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  Used only when you opt in during resume comparison to rank missing skills. Never alters scores or invents skills.
                </p>

                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">AI provider</span>
                    <select
                      className="select"
                      aria-label="AI provider"
                      value={aiProvider}
                      onChange={(e) => setAiProvider(e.target.value)}
                    >
                      <option value="gemini">Gemini</option>
                      <option value="openai">OpenAI</option>
                      <option value="groq">Groq</option>
                      <option value="ollama">Local / Ollama</option>
                    </select>
                  </label>
                  <label className="field">
                    <span className="field-label">AI model</span>
                    <input
                      type="text"
                      className="input"
                      aria-label="AI model"
                      value={aiModel}
                      onChange={(e) => setAiModel(e.target.value)}
                      placeholder={aiProvider === "gemini" ? "gemini-3.5-flash-lite" : "Enter model name"}
                    />
                  </label>
                </div>

                {worker && worker.state === "recent" && (
                  <div className="inline-alert">
                    <span>
                      Configuration status:{" "}
                      <strong>
                        {aiProvider === "ollama"
                          ? "Local Ollama endpoint selected"
                          : worker.providers[aiProvider]
                            ? `${aiProvider} API key configured in environment`
                            : `${aiProvider} API key not configured`}
                      </strong>
                      . Key presence does not guarantee live quota or network reachability.
                    </span>
                  </div>
                )}
              </section>
            )}

            {tab === "gmail" && (
              <section className="surface-panel" aria-label="Gmail integration">
                <h3 style={{ fontSize: 15, fontWeight: 600 }}>Read-only Gmail integration</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  Review interview suggestions from recent emails. Gmail access is read-only.
                </p>
                {gmailError && (
                  <div className="inline-alert err" role="alert">
                    {gmailError}
                  </div>
                )}
                {inbox && (
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <span
                        className={`status-dot ${
                          inbox.connected ? "ok" : inbox.configured ? "accent" : ""
                        }`}
                      />
                      <span style={{ fontSize: 13.5, fontWeight: 500 }}>
                        {inbox.connected
                          ? "Connected (read-only OAuth linked)"
                          : inbox.configured
                            ? "OAuth client configured · ready to connect"
                            : "Not configured in local .env"}
                      </span>
                    </div>
                    {inbox.configured && (
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={async () => {
                          try {
                            if (inbox.connected) {
                              await disconnectGmail();
                              await refreshInbox();
                            } else {
                              const res = await connectGmail();
                              window.location.assign(res.url);
                            }
                          } catch {
                            setGmailError("Gmail connection change could not be confirmed.");
                          }
                        }}
                      >
                        {inbox.connected ? "Disconnect Gmail" : "Connect Gmail"}
                      </button>
                    )}
                  </div>
                )}
              </section>
            )}

            {tab === "notifications" && (
              <section className="surface-panel" aria-label="Notification preferences">
                <h3 style={{ fontSize: 15, fontWeight: 600 }}>Alerts & digest preferences</h3>
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <label className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={notifyDigest}
                      onChange={(e) => setNotifyDigest(e.target.checked)}
                    />
                    <span>Daily digest summary (9:00 AM IST)</span>
                  </label>
                  <label className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={notifyEmail}
                      onChange={(e) => setNotifyEmail(e.target.checked)}
                    />
                    <span>Email alerts (requires local SMTP and OWNER_EMAIL)</span>
                  </label>
                  <label className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={notifyTelegram}
                      onChange={(e) => setNotifyTelegram(e.target.checked)}
                    />
                    <span>Telegram alerts (requires bot token and private chat ID)</span>
                  </label>
                </div>
                <span className="field-hint">
                  Quiet hours run daily from 10:00 PM to 7:00 AM IST.
                </span>
              </section>
            )}

            {tab === "privacy" && (
              <section className="surface-panel" aria-label="Data and privacy">
                <h3 style={{ fontSize: 15, fontWeight: 600 }}>Data export & local privacy</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  Your owner token, resumes, Gmail OAuth tokens, and application records stay on your local machine. No credentials or personal documents are stored in browser localStorage.
                </p>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <a className="btn btn-secondary" href="/api/v1/analytics?format=csv" download>
                    <Download size={14} /> Export analytics (CSV)
                  </a>
                  <a className="btn btn-secondary" href="/api/v1/analytics?format=json" download>
                    <Download size={14} /> Export analytics (JSON)
                  </a>
                </div>
              </section>
            )}

            {tab === "advanced" && (
              <section className="surface-panel" aria-label="Worker configuration">
                <h3 style={{ fontSize: 15, fontWeight: 600 }}>Worker & environment diagnostics</h3>
                {!worker ? (
                  <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
                    Diagnostics unavailable.
                  </p>
                ) : worker.state === "waiting" ? (
                  <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
                    Waiting for the first worker check-in.
                  </p>
                ) : worker.state === "stale" ? (
                  <div className="inline-alert warn" role="alert">
                    Last worker check-in was {formatIstDateTime(worker.checked_at)} IST. Verify the worker container before relying on background alerts.
                  </div>
                ) : (
                  <>
                    <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                      Last check-in: <strong className="tabular">{formatIstDateTime(worker.checked_at)} IST</strong>
                    </div>
                    <ul style={{ paddingLeft: 18, display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
                      <li>
                        Scheduled discovery · {worker.auto_discovery ? "On" : "Off · run searches manually"}
                      </li>
                      <li>
                        Telegram · {worker.telegram ? "Credentials present" : "Missing bot token or chat ID"}
                      </li>
                      <li>
                        Email · {worker.email ? "Credentials present" : "Missing SMTP settings or owner email, or invalid port"}
                      </li>
                      <li>
                        AI ·{" "}
                        {aiProvider === "ollama"
                          ? "Local Ollama selected"
                          : worker.providers[aiProvider]
                            ? `${aiProvider} key present`
                            : `${aiProvider} key missing`}
                      </li>
                    </ul>
                    <span className="field-hint">
                      These checks only confirm settings are present in the worker environment. No external test requests are sent.
                    </span>
                  </>
                )}
              </section>
            )}
          </form>
        </div>
      )}
    </div>
  );
}
