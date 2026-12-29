import { FormEvent, useEffect, useState } from "react";
import {
  Bell,
  Check,
  ChevronDown,
  Sun,
  Moon,
  Monitor,
  Clock,
  Send,
  Laptop,
  Building2,
  Layers,
  Sparkles,
  Brain,
  Server,
  Zap,
  Compass,
  Cpu,
  Download,
  ListFilter,
  Mail,
  Palette,
  Settings,
  Shield,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { SecuritySettingsPanel } from "../components/SecuritySettingsPanel";
import {
  connectGmail,
  disconnectGmail,
  fetchNotifications,
  fetchPreferences,
  fetchRolePresets,
  finishGmail,
  patchPreferences,
} from "../api";
import { PreferenceList } from "../components/PreferenceList";
import { PageSkeleton } from "../components/ui/Skeleton";
import type {
  AcademicProfile,
  NotificationsResponse,
  Preferences,
  ThemePreference,
} from "../types";
import { joinCommaList, splitCommaList } from "../utils";
import { formatIstDateTime } from "../workspace";

const providers = [
  ["gemini", "Gemini", Sparkles],
  ["openai", "OpenAI", Brain],
  ["groq", "Groq", Zap],
  ["ollama", "Ollama", Server],
] as const;
const workModes = {
  remote: "Remote / online",
  hybrid: "Hybrid",
  onsite: "On-site",
};

type SettingsTab =
  | "general"
  | "appearance"
  | "discovery"
  | "matching"
  | "roles"
  | "ai"
  | "gmail"
  | "notifications"
  | "security"
  | "privacy"
  | "advanced";

const SETTINGS_NAV: {
  id: SettingsTab;
  label: string;
  icon: typeof Settings;
}[] = [
  { id: "general", label: "General", icon: Settings },
  { id: "appearance", label: "Appearance", icon: Palette },
  { id: "discovery", label: "Discovery", icon: Compass },
  { id: "roles", label: "Roles and skills", icon: ListFilter },
  { id: "matching", label: "Matching", icon: Layers },
  { id: "ai", label: "AI provider", icon: Cpu },
  { id: "gmail", label: "Gmail integration", icon: Mail },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "security", label: "Security", icon: ShieldCheck },
  { id: "privacy", label: "Data and privacy", icon: Shield },
  { id: "advanced", label: "Advanced", icon: Terminal },
];

const callbackParams =
  window.location.pathname === "/gmail-return"
    ? new URLSearchParams(window.location.search)
    : null;
if (callbackParams) {
  window.history.replaceState(null, "", "/#settings/gmail");
}
let finishingGmail: Promise<unknown> | undefined;

function resolveSettingsTab(value?: string): SettingsTab {
  return SETTINGS_NAV.some((item) => item.id === value) ? (value as SettingsTab) : "general";
}

function HourField({ label, value, update }: {
  label: string; value: number; update: (hour: number) => void;
}) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <select className="select" value={value} onChange={(event) => update(Number(event.target.value))}>
        {Array.from({ length: 24 }, (_, hour) => (
          <option key={hour} value={hour}>{String(hour).padStart(2, "0")}:00</option>
        ))}
      </select>
    </label>
  );
}

interface SettingsViewProps {
  onPreferencesSaved: (prefs: Preferences) => void;
  apiOnline: boolean;
  requestedTab?: string;
  themePreference: ThemePreference;
  onChangeTheme: (next: ThemePreference) => void;
  onToast: (text: string, tone?: "info" | "success" | "error") => void;
  onSessionRevoked: () => void;
}

export function SettingsView({
  onPreferencesSaved,
  apiOnline,
  requestedTab,
  themePreference,
  onChangeTheme,
  onToast,
  onSessionRevoked,
}: SettingsViewProps) {
  const [tab, setTab] = useState<SettingsTab>(() =>
    callbackParams ? "gmail" : resolveSettingsTab(requestedTab),
  );

  useEffect(() => {
    setTab(resolveSettingsTab(requestedTab));
  }, [requestedTab]);

  const selectTab = (next: SettingsTab) => {
    setTab(next);
    const target = `settings/${next}`;
    if (window.location.hash.slice(1).toLowerCase() !== target) {
      window.location.hash = target;
    }
  };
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
  const [aicteSkills, setAicteSkills] = useState("");
  const [requiredSkills, setRequiredSkills] = useState("");
  const [preferredSkills, setPreferredSkills] = useState("");
  const [months, setMonths] = useState("");
  const [locations, setLocations] = useState("");
  const [stipendMinInr, setStipendMinInr] = useState("0");
  const [frequencyHours, setFrequencyHours] = useState("12");
  const [aiProvider, setAiProvider] = useState("gemini");
  const [embeddingModel, setEmbeddingModel] = useState("");
  const [aiModel, setAiModel] = useState("");
  const [notifyTelegram, setNotifyTelegram] = useState(false);
  const [notifyEmail, setNotifyEmail] = useState(false);
  const [gmailJobs, setGmailJobs] = useState(false);
  const [academic, setAcademic] = useState<AcademicProfile>({degree: "", branch: "", graduation_year: null, semester: null, cgpa: null, available_months: null});
  const [matchSort, setMatchSort] = useState<Preferences["match_sort"]>("match");
  const [minimum, setMinimum] = useState(0);
  const [hideApplied, setHideApplied] = useState(false);
  const [selectBest, setSelectBest] = useState(true);
  const [matchAlerts, setMatchAlerts] = useState(false);
  const [threshold, setThreshold] = useState("85");
  const [digestHour, setDigestHour] = useState(9);
  const [quietStart, setQuietStart] = useState(22);
  const [quietEnd, setQuietEnd] = useState(7);
  const [notifyDigest, setNotifyDigest] = useState(true);

  const [inbox, setInbox] = useState<NotificationsResponse | null>(null);
  const [gmailError, setGmailError] = useState("");

  const hydrate = (prefs: Preferences, all = catalog) => {
    const selected = prefs.roles.length ? prefs.roles : all;
    setRoles(selected.filter((r) => all.includes(r)));
    setCustom(joinCommaList(selected.filter((r) => !all.includes(r))));
    setModes(
      prefs.work_modes?.length ? prefs.work_modes : Object.keys(workModes),
    );
    setKeywords(joinCommaList(prefs.keywords));
    setExcludedKeywords(joinCommaList(prefs.excluded_keywords));
    setAicteSkills(joinCommaList(prefs.aicte_skills ?? []));
    setRequiredSkills(joinCommaList(prefs.required_skills));
    setPreferredSkills(joinCommaList(prefs.preferred_skills));
    setLocations(joinCommaList(prefs.locations));
    setMonths((prefs.duration_months ?? []).join(", "));
    setStipendMinInr(String(prefs.stipend_min_inr ?? 0));
    setFrequencyHours(String(prefs.discovery_frequency_hours ?? 12));
    setAiProvider(prefs.ai_provider || "gemini");
    setEmbeddingModel(prefs.embedding_model ?? "");
    setAiModel(prefs.ai_model ?? "");
    setNotifyTelegram(Boolean(prefs.notifications?.telegram));
    setNotifyEmail(Boolean(prefs.notifications?.email));
    setGmailJobs(Boolean(prefs.gmail_jobs));
    setAcademic(prefs.academic_profile ?? {degree: "", branch: "", graduation_year: null, semester: null, cgpa: null, available_months: null});
    setMatchSort(prefs.match_sort ?? "match");
    setMinimum(prefs.match_minimum ?? 0);
    setHideApplied(prefs.hide_applied ?? false);
    setSelectBest(prefs.select_best_resume !== false);
    setMatchAlerts(Boolean(prefs.notifications?.match_alerts));
    setThreshold(String(prefs.notifications?.threshold ?? 85));
    setDigestHour(prefs.notifications?.digest_hour ?? 9);
    setQuietStart(prefs.notifications?.quiet_start ?? 22);
    setQuietEnd(prefs.notifications?.quiet_end ?? 7);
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
      setGmailError(
        "Could not refresh integration status. Check your connection and Gmail setup.",
      );
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([
      fetchPreferences(controller.signal),
      fetchRolePresets(controller.signal),
    ])
      .then(([prefs, choices]) => {
        if (active) {
          setPresets(choices.presets);
          setFamilies(choices.groups);
          hydrate(prefs, choices.presets["All CS + Quant"]);
        }
      })
      .catch((err) => {
        if (
          active &&
          !(err instanceof DOMException && err.name === "AbortError")
        ) {
          setError(
            err instanceof Error ? err.message : "Could not load preferences.",
          );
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
    if (!Number.isInteger(Number(threshold)) || Number(threshold) < 1 || Number(threshold) > 100) {
      setError("Enter a whole percentage from 1 to 100 in Notifications.");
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
        academic_profile: academic,
        match_sort: matchSort,
        match_minimum: minimum,
        hide_applied: hideApplied,
        select_best_resume: selectBest,
        roles: chosen,
        work_modes: modes,
        duration_months: durations,
        keywords: splitCommaList(keywords),
        excluded_keywords: splitCommaList(excludedKeywords),
        aicte_skills: splitCommaList(aicteSkills),
        required_skills: splitCommaList(requiredSkills),
        preferred_skills: splitCommaList(preferredSkills),
        locations: splitCommaList(locations),
        stipend_min_inr: parsedStipend,
        discovery_frequency_hours: parsedFreq,
        gmail_jobs: gmailJobs,
        ai_provider: aiProvider.trim(),
        ai_model: aiModel.trim(),
        embedding_model: embeddingModel.trim(),
        notifications: {
          telegram: notifyTelegram,
          email: notifyEmail,
          digest: notifyDigest,
          digest_hour: digestHour,
          quiet_start: quietStart,
          quiet_end: quietEnd,
          threshold: Number(threshold),
          match_alerts: notifyTelegram && matchAlerts,
        },
      });
      hydrate(updated);
      onPreferencesSaved(updated);
      setSavedNotice("Preferences saved.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save preferences.",
      );
    } finally {
      setSaving(false);
    }
  };

  const worker = inbox?.worker;
  const roleSearchLower = roleSearch.trim().toLowerCase();

  return (
    <div className="page-wrap preferences">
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
            onChange={(event) => selectTab(event.target.value as SettingsTab)}
          >
            {SETTINGS_NAV.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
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
                  onClick={() => selectTab(item.id)}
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
                <h3>General workspace</h3>
                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">
                      Discovery frequency (hours)
                    </span>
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
                    <span className="field-label">
                      Default geographic scope
                    </span>
                    <div
                      className="input"
                      style={{
                        display: "flex",
                        alignItems: "center",
                        color: "var(--text-secondary)",
                      }}
                    >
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
              <section
                className="surface-panel"
                aria-label="Appearance settings"
              >
                <h3>Appearance</h3>
                <p className="setting-copy">
                  Choose a theme for this device. System follows your device
                  settings.
                </p>
                <div
                  className="theme-options"
                  role="group"
                  aria-label="Theme selection"
                >
                  {(
                    [
                      ["light", Sun],
                      ["dark", Moon],
                      ["system", Monitor],
                    ] as const
                  ).map(([theme, Icon]) => (
                    <button
                      key={theme}
                      type="button"
                      aria-pressed={themePreference === theme}
                      onClick={() => onChangeTheme(theme)}
                    >
                      <span
                        className={`theme-sample ${theme}`}
                        aria-hidden="true"
                      >
                        <span className="sample-rail" />
                        <span className="sample-chart">
                          {[35, 62, 46, 78, 54, 95, 66].map((height) => (
                            <span
                              key={height}
                              style={{ height: height + "%" }}
                            />
                          ))}
                        </span>
                      </span>
                      <span className="theme-name">
                        <Icon size={16} />
                        {theme[0].toUpperCase() + theme.slice(1)}
                        {themePreference === theme && <Check size={16} />}
                      </span>
                    </button>
                  ))}
                </div>
              </section>
            )}

            {tab === "discovery" && (
              <section
                className="surface-panel"
                aria-label="Discovery preferences"
              >
                <h3>Discovery preferences</h3>

                <div className="field">
                  <span className="field-label">
                    Work modes for new searches
                  </span>
                  <div
                    className="work-options"
                    role="group"
                    aria-label="Work modes for new searches"
                  >
                    {Object.entries(workModes).map(([mode, label]) => (
                      <label key={mode} className="checkbox-row">
                        <input
                          type="checkbox"
                          checked={modes.includes(mode)}
                          onChange={(e) =>
                            setModes(
                              e.target.checked
                                ? [...modes, mode]
                                : modes.filter((m) => m !== mode),
                            )
                          }
                        />
                        {mode === "remote" ? (
                          <Laptop size={16} />
                        ) : mode === "onsite" ? (
                          <Building2 size={16} />
                        ) : (
                          <Layers size={16} />
                        )}
                        <span>{label}</span>
                      </label>
                    ))}
                  </div>
                  <span className="field-hint">
                    Select all three to include listings with an unspecified
                    work mode.
                  </span>
                </div>

                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">
                      Minimum stipend (INR / month)
                    </span>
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

                <PreferenceList
                  label="Preferred locations"
                  value={locations}
                  onChange={setLocations}
                  placeholder="India, Bengaluru, Hyderabad, Remote (India)"
                />

                <div className="grid-2">
                  <PreferenceList
                    label="Include keywords"
                    value={keywords}
                    onChange={setKeywords}
                    placeholder="intern, internship, python"
                  />
                  <PreferenceList
                    label="Excluded keywords"
                    value={excludedKeywords}
                    onChange={setExcludedKeywords}
                    placeholder="senior, staff, principal"
                  />
                </div>
              </section>
            )}

            {tab === "roles" && (
              <section className="surface-panel" aria-label="Roles and skills">
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 8,
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <h3>Target roles & skills</h3>
                    <span
                      style={{ fontSize: 12.5, color: "var(--text-secondary)" }}
                    >
                      {chosen.length} role{chosen.length === 1 ? "" : "s"}{" "}
                      selected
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

                <div
                  style={{ display: "flex", gap: 6, flexWrap: "wrap" }}
                  role="group"
                  aria-label="Role presets"
                >
                  {Object.entries(presets).map(([name, group]) => {
                    const active =
                      chosen.length === group.length &&
                      group.every((r) => chosen.includes(r));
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

                <div
                  style={{ display: "flex", flexDirection: "column", gap: 8 }}
                >
                  {Object.entries(families).map(([family, group]) => {
                    const visibleGroup = roleSearchLower
                      ? group.filter((r) =>
                          r.toLowerCase().includes(roleSearchLower),
                        )
                      : group;
                    if (visibleGroup.length === 0) return null;
                    const selectedInGroup = group.filter((r) =>
                      roles.includes(r),
                    ).length;
                    return (
                      <details
                        className="role-family"
                        key={family}
                        open={Boolean(roleSearchLower)}
                      >
                        <summary>
                          {family}
                          <span>
                            {selectedInGroup} / {group.length}
                          </span>
                          <ChevronDown size={16} />
                        </summary>
                        <div style={{ display: "flex", gap: 6, marginTop: 8 }}>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() =>
                              setRoles([...new Set([...roles, ...group])])
                            }
                          >
                            Select group
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={() =>
                              setRoles(roles.filter((r) => !group.includes(r)))
                            }
                          >
                            Clear group
                          </button>
                        </div>
                        <div className="role-grid">
                          {visibleGroup.map((role) => (
                            <label
                              className="checkbox-row"
                              key={role}
                              style={{ fontSize: 12.5 }}
                            >
                              <input
                                type="checkbox"
                                checked={roles.includes(role)}
                                onChange={(e) =>
                                  setRoles(
                                    e.target.checked
                                      ? [...roles, role]
                                      : roles.filter((r) => r !== role),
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

                <PreferenceList
                  label="Custom title phrases"
                  value={custom}
                  onChange={setCustom}
                  placeholder="Compiler tooling, XR developer"
                />

                <p className="setting-copy">AICTE listings require a confirmed stipend of at least ₹5,000/month. A higher minimum in your settings still applies.</p>
                <PreferenceList label="AICTE skills (match any)" value={aicteSkills}
                  onChange={setAicteSkills} placeholder="Leave blank for all skills" />
                <button type="button" className="btn btn-secondary btn-sm"
                  onClick={() => setAicteSkills("Python, Artificial Intelligence, Machine Learning, Data Science, Javascript, Deep Learning, Generative AI, Html, Web Development, Computer Vision, AI, CSS, Pytorch, Neural Networks, Tensorflow, Java, Natural Language Processing, Node.Js, React.Js, Large Language Models, AI Engineering, Full Stack Development, Llm")}>
                  Use 23 AI and web skills
                </button>
                <div className="grid-2">
                  <PreferenceList
                    label="Required skills"
                    value={requiredSkills}
                    onChange={setRequiredSkills}
                    placeholder="Python, SQL"
                  />
                  <PreferenceList
                    label="Preferred skills"
                    value={preferredSkills}
                    onChange={setPreferredSkills}
                    placeholder="PyTorch, FastAPI, LangGraph"
                  />
                </div>
              </section>
            )}

            {tab === "matching" && (
              <section className="surface-panel" aria-label="Matching settings">
                <h3>Resume matching</h3>
                <p className="setting-copy">
                  TiroKors compares every resume locally when listings or resumes change.
                  Scores show skill coverage. Listings without recognized skills appear last.
                </p>
                <div className="grid-2">
                  <label className="field">
                    <span className="field-label">Default sort order</span>
                    <select className="select" value={matchSort}
                      onChange={e => setMatchSort(e.target.value as Preferences["match_sort"])}>
                      <option value="match">Best match first</option>
                      <option value="newest">Newest first</option>
                      <option value="urgent">Urgency and match</option>
                      <option value="deadline">Closest deadline</option>
                      <option value="stipend">Highest monthly stipend</option>
                      <option value="preferred">Preferred skills first</option>
                      <option value="company">Company A–Z</option>
                      <option value="title">Title A–Z</option>
                    </select>
                  </label>
                  <label className="field">
                    <span className="field-label">Minimum match (%)</span>
                    <input type="number" className="input" min="0" max="100" step="1"
                      value={minimum || ""} placeholder="Any"
                      onChange={e => setMinimum(Number(e.target.value))} />
                  </label>
                  <label className="checkbox-row">
                    <input type="checkbox" checked={selectBest} onChange={e => setSelectBest(e.target.checked)} />
                    Preselect the highest-scoring resume
                  </label>
                  <label className="checkbox-row">
                    <input type="checkbox" checked={hideApplied} onChange={e => setHideApplied(e.target.checked)} />
                    Hide already applied
                  </label>
                </div>
                <h3>Academic profile</h3>
                <p className="setting-copy">Optional. Used locally to check explicit academic criteria independently of resume scores.</p>
                <div className="grid-2">
                  <label className="field"><span className="field-label">Degree</span><input className="input" maxLength={100} placeholder="B.Tech" value={academic.degree} onChange={e => setAcademic({...academic, degree: e.target.value})}/></label>
                  <label className="field"><span className="field-label">Branch</span><input className="input" maxLength={100} placeholder="Computer Science" value={academic.branch} onChange={e => setAcademic({...academic, branch: e.target.value})}/></label>
                  {([["graduation_year","Graduation year",1900,2100,1],["semester","Semester",1,20,1],["cgpa","CGPA (out of 10)",0,10,.01],["available_months","Available months",1,60,1]] as const).map(([key,label,min,max,step]) =>
                    <label key={key} className="field"><span className="field-label">{label}</span><input className="input" type="number" min={min} max={max} step={step} value={academic[key] ?? ""} onChange={e => setAcademic({...academic,[key]:e.target.value === "" ? null : Number(e.target.value)})}/></label>
                  )}
                </div>
                <p className="setting-copy">
                  You can override the resume before preparing a draft. Manage private match alerts in Notifications.
                </p>
              </section>
            )}

            {tab === "ai" && (
              <section
                className="surface-panel"
                aria-label="AI provider settings"
              >
                <h3>AI provider</h3>
                <p className="setting-copy">
                  When you opt in, the provider ranks missing skills. Your match
                  score stays local.
                </p>
                <div
                  className="provider-options"
                  role="group"
                  aria-label="AI provider"
                >
                  {providers.map(([key, name, Icon]) => (
                    <button
                      type="button"
                      key={key}
                      aria-pressed={aiProvider === key}
                      onClick={() => setAiProvider(key)}
                    >
                      <Icon size={18} />
                      {name}
                      {aiProvider === key && <Check size={15} />}
                    </button>
                  ))}
                </div>
                <div>
                  <label className="field">
                    <span className="field-label">AI model</span>
                    <input
                      type="text"
                      className="input"
                      aria-label="AI model"
                      value={aiModel}
                      onChange={(e) => setAiModel(e.target.value)}
                      placeholder={
                        aiProvider === "gemini"
                          ? "gemini-3.5-flash-lite"
                          : "Enter model name"
                      }
                    />
                  </label>
                </div>

                <label className="field">
                  <span className="field-label">Ollama embedding model (optional)</span>
                  <input className="input" value={embeddingModel} maxLength={120}
                    onChange={(e) => setEmbeddingModel(e.target.value)}
                    placeholder="Installed embedding model name" />
                  <span className="field-hint">
                    Enables an optional semantic comparison in Discover. Only recognized skill names go to Ollama on the server host.
                  </span>
                </label>

                {worker && worker.state === "recent" && (
                  <div className="inline-alert">
                    <span>
                      <strong>
                        {aiProvider === "ollama"
                          ? "Local Ollama endpoint selected"
                          : worker.providers[aiProvider]
                            ? `${aiProvider} API key configured in environment`
                            : `${aiProvider} API key not configured`}
                      </strong>
                      . Key presence does not guarantee live quota or network
                      reachability.
                    </span>
                  </div>
                )}
              </section>
            )}

            {tab === "gmail" && (
              <section className="surface-panel" aria-label="Gmail integration">
                <h3>Gmail</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  Read-only access lets TiroKors suggest interviews from recent
                  emails.
                </p>
                <div className="delivery-options">
                  <label>
                    <Mail size={18} />
                    <span>Import new job alerts
                      <small>In Gmail, filter job emails into the exact label TiroKors/Jobs. Only new, supported listings are imported.</small>
                    </span>
                    <input type="checkbox" role="switch" aria-label="Import new job alerts"
                      checked={gmailJobs} onChange={(e) => setGmailJobs(e.target.checked)} />
                  </label>
                </div>
                {gmailError && (
                  <div className="inline-alert err" role="alert">
                    {gmailError}
                  </div>
                )}
                {inbox && (
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: 12,
                      flexWrap: "wrap",
                    }}
                  >
                    <div
                      style={{ display: "flex", alignItems: "center", gap: 8 }}
                    >
                      <span
                        className={`status-dot ${
                          inbox.connected
                            ? "ok"
                            : inbox.configured
                              ? "accent"
                              : ""
                        }`}
                      />
                      <span style={{ fontSize: 13.5, fontWeight: 500 }}>
                        {inbox.connected
                          ? "Connected (read-only)"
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
                            setGmailError(
                              "Gmail connection change could not be confirmed.",
                            );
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
              <section
                className="surface-panel"
                aria-label="Notification preferences"
              >
                <h3>Notifications</h3>
                <div className="delivery-options">
                  {(
                    [
                      [
                        "Daily digest",
                        "Group routine updates into one message per channel",
                        Clock,
                        notifyDigest,
                        setNotifyDigest,
                      ],
                      [
                        "Email alerts",
                        "Requires SMTP and an owner email",
                        Mail,
                        notifyEmail,
                        setNotifyEmail,
                      ],
                      [
                        "Telegram alerts",
                        "Requires a bot token and private chat ID",
                        Send,
                        notifyTelegram,
                        setNotifyTelegram,
                      ],
                    ] as const
                  ).map(([name, hint, Icon, enabled, update]) => (
                    <label key={name}>
                      <Icon size={18} />
                      <span>
                        {name}
                        <small>{hint}</small>
                      </span>
                      <input
                        type="checkbox"
                        role="switch"
                        aria-label={name}
                        checked={enabled}
                        onChange={(event) => update(event.target.checked)}
                      />
                    </label>
                  ))}
                </div>
                {notifyTelegram && (
                  <>
                    <div className="delivery-options">
                      <label>
                        <Send size={18} />
                        <span>Private match alerts
                          <small>Send role details, stipend, deadline, score, resume ID and skill highlights outside the daily digest.</small>
                        </span>
                        <input type="checkbox" role="switch" aria-label="Private match alerts"
                          checked={matchAlerts} onChange={(e) => setMatchAlerts(e.target.checked)} />
                      </label>
                    </div>
                    {matchAlerts && (
                      <label className="field">
                        <span className="field-label">Minimum skill coverage (%)</span>
                        <input className="input" type="number" min="1" max="100" step="1" required value={threshold}
                          onChange={(e) => setThreshold(e.target.value)} />
                      </label>
                    )}
                  </>
                )}
                <div className="delivery-timing">
                  {notifyDigest && <HourField label="Digest time" value={digestHour} update={setDigestHour} />}
                  <HourField label="Quiet from" value={quietStart} update={setQuietStart} />
                  <HourField label="Quiet until" value={quietEnd} update={setQuietEnd} />
                </div>
                <span className="field-hint">
                  All times are IST. {quietStart === quietEnd
                    ? "Quiet hours are off."
                    : "Set both quiet times to the same hour to turn them off."}
                  {notifyDigest && (quietStart < quietEnd
                    ? digestHour >= quietStart && digestHour < quietEnd
                    : quietStart !== quietEnd && (digestHour >= quietStart || digestHour < quietEnd))
                    && " Your digest will wait until quiet hours end."}
                </span>
              </section>
            )}

            {tab === "privacy" && (
              <section className="surface-panel" aria-label="Data and privacy">
                <h3>Data export & local privacy</h3>
                <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                  Your password hash, resumes, Gmail OAuth tokens, and application
                  records stay on your TiroKors server. No credentials or personal
                  documents are stored in browser localStorage.
                </p>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <a
                    className="btn btn-secondary"
                    href="/api/v1/analytics?format=csv"
                    download
                  >
                    <Download size={14} /> Export analytics (CSV)
                  </a>
                  <a
                    className="btn btn-secondary"
                    href="/api/v1/analytics?format=json"
                    download
                  >
                    <Download size={14} /> Export analytics (JSON)
                  </a>
                </div>
              </section>
            )}

            {tab === "advanced" && (
              <section
                className="surface-panel"
                aria-label="Worker configuration"
              >
                <h3>Worker & environment diagnostics</h3>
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
                    Last worker check-in was{" "}
                    {formatIstDateTime(worker.checked_at)} IST. Verify the
                    worker container before relying on background alerts.
                  </div>
                ) : (
                  <>
                    <div
                      style={{ fontSize: 13, color: "var(--text-secondary)" }}
                    >
                      Last check-in:{" "}
                      <strong className="tabular">
                        {formatIstDateTime(worker.checked_at)} IST
                      </strong>
                    </div>
                    <ul
                      style={{
                        paddingLeft: 18,
                        display: "flex",
                        flexDirection: "column",
                        gap: 6,
                        fontSize: 13,
                      }}
                    >
                      <li>
                        Scheduled discovery ·{" "}
                        {worker.auto_discovery
                          ? "On"
                          : "Off · run searches manually"}
                      </li>
                      <li>
                        Telegram ·{" "}
                        {worker.telegram
                          ? "Credentials present"
                          : "Missing bot token or chat ID"}
                      </li>
                      <li>
                        Email ·{" "}
                        {worker.email
                          ? "Credentials present"
                          : "Missing SMTP settings or owner email, or invalid port"}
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
                      These checks only confirm settings are present in the
                      worker environment. No external test requests are sent.
                    </span>
                  </>
                )}
              </section>
            )}
            {tab === "security" && (
              <SecuritySettingsPanel
                onToast={onToast}
                onSessionRevoked={onSessionRevoked}
              />
            )}
          </form>
        </div>
      )}
    </div>
  );
}
