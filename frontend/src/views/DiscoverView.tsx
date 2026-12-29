import { KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  Bookmark,
  ExternalLink,
  Search,
  SlidersHorizontal,
  Sparkles,
  X,
} from "lucide-react";
import {
  fetchPreferences,
  fetchRolePresets,
  fetchResumes,
  rankResumesForOpportunity,
  runResumeMatch,
} from "../api";
import { ListingWarnings } from "../components/ListingWarnings";
import { CompanyAvatar } from "../components/ui/CompanyAvatar";
import { EmptyState } from "../components/ui/EmptyState";
import { ListSkeleton } from "../components/ui/Skeleton";
import type {
  ConnectorHealth,
  DiscoveryRunResult,
  ListingStatus,
  MatchReport,
  NormalizedOpportunity,
  OpportunityFilters,
  ResumeItem,
} from "../types";
import {
  formatCompactStipend,
  formatIstDateOnly,
  formatIstShortDate,
  formatIstTimestamp,
  formatStipend,
  isSafeHttpUrl,
  parseStructuredDescription,
} from "../utils";

interface DiscoverViewProps {
  initialShowDetail?: boolean;
  mode?: "discover" | "saved";
  opportunities: NormalizedOpportunity[];
  total: number;
  selectedId: string | null;
  onSelect: (id: string) => void;
  filters: OpportunityFilters;
  onFiltersChange: (next: OpportunityFilters) => void;
  sources: ConnectorHealth[];
  resumesRefreshKey?: number;
  loading: boolean;
  error: string | null;
  updatingId: string | null;
  lastRunBanner: DiscoveryRunResult | null;
  onDismissBanner: () => void;
  onUpdateLifecycle: (
    id: string,
    status: Extract<ListingStatus, "active" | "saved" | "dismissed">,
  ) => void;
  onOpenImport: () => void;
  onRunDiscovery: () => void;
  runningDiscovery: boolean;
  onPrepareApplication: (opp: NormalizedOpportunity, initialResumeId?: string) => void;
}

const modeLabels: Record<NormalizedOpportunity["work_mode"], string> = {
  remote: "Remote",
  hybrid: "Hybrid",
  onsite: "On-site",
  unknown: "Unspecified",
};

const statusTabs: { value: string; label: string }[] = [
  { value: "", label: "All" },
  { value: "active", label: "Active" },
  { value: "saved", label: "Saved" },
  { value: "dismissed", label: "Dismissed" },
];

const eligibilityLabels: Record<NormalizedOpportunity["eligibility_status"], string> = {
  eligible: "India-eligible",
  needs_review: "Needs review",
  ineligible: "Outside India",
};

export function DiscoverView({
  mode = "discover",
  initialShowDetail = false,
  opportunities,
  total,
  selectedId,
  onSelect,
  filters,
  onFiltersChange,
  sources,
  resumesRefreshKey = 0,
  loading,
  error,
  updatingId,
  lastRunBanner,
  onDismissBanner,
  onUpdateLifecycle,
  onOpenImport,
  onRunDiscovery,
  runningDiscovery,
  onPrepareApplication,
}: DiscoverViewProps) {
  const listRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const popoverRef = useRef<HTMLDivElement>(null);

  const [groups, setGroups] = useState<Record<string, string[]>>({});
  const [moreFiltersOpen, setMoreFiltersOpen] = useState(false);
  const [mobileShowDetail, setMobileShowDetail] = useState(initialShowDetail);
  const [matchCache, setMatchCache] = useState<Record<string, MatchReport & { revision?: string }>>({});

  // Quick inline resume match state for selected opportunity
  const [resumes, setResumes] = useState<ResumeItem[] | null>(null);
  const [aiProvider, setAiProvider] = useState("");
  const [selectBest, setSelectBest] = useState(true);
  const [resumeChoice, setResumeChoice] = useState("");
  const [embeddingModel, setEmbeddingModel] = useState("");
  const [semantic, setSemantic] = useState(false);
  const [useAi, setUseAi] = useState(false);
  const [matchingBusy, setMatchingBusy] = useState(false);
  const [matchError, setMatchError] = useState("");
  const [comparison, setRanking] = useState<{ listing: string; reports: MatchReport[] } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchRolePresets(controller.signal)
      .then((data) => setGroups(data.groups))
      .catch(() => {});
    fetchPreferences(controller.signal)
      .then((p) => { setSelectBest(p.select_best_resume !== false); setAiProvider(p.ai_provider); setEmbeddingModel(p.embedding_model ?? ""); })
      .catch(() => setAiProvider(""));
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setResumeChoice("");
    setRanking(null);
    setMatchCache({});
    fetchResumes(controller.signal)
      .then(setResumes)
      .catch(() => {});
    return () => controller.abort();
  }, [resumesRefreshKey]);

  useEffect(() => {
    if (!moreFiltersOpen) return;
    const onPointerDown = (e: MouseEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target as Node)) {
        setMoreFiltersOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent | globalThis.KeyboardEvent) => {
      if (e.key === "Escape") setMoreFiltersOpen(false);
    };
    window.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKey);
    };
  }, [moreFiltersOpen]);

  // '/' keyboard shortcut focuses search when not typing in an input
  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const isTyping =
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable);
      if (!isTyping && e.key === "/") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const visibleOpportunities = useMemo(() => {
    const minStipend = filters.stipend_min ? Number(filters.stipend_min) : 0;
    const windowDays =
      filters.posted_window === "24h"
        ? 1
        : filters.posted_window === "7d"
          ? 7
          : filters.posted_window === "30d"
            ? 30
            : 0;
    const cutoff = windowDays > 0 ? Date.now() - windowDays * 86400_000 : 0;

    return opportunities.filter((opp) => {
      if (filters.location.trim()) {
        const loc = (opp.location ?? "").toLowerCase();
        if (!loc.includes(filters.location.trim().toLowerCase())) return false;
      }
      if (minStipend > 0) {
        const val = opp.stipend_max ?? opp.stipend_min ?? 0;
        if (val < minStipend) return false;
      }
      if (cutoff > 0) {
        const ts = Date.parse(opp.posted_at ?? opp.first_seen_at ?? "");
        if (!Number.isNaN(ts) && ts < cutoff) return false;
      }
      return true;
    });
  }, [opportunities, filters.location, filters.stipend_min, filters.posted_window]);

  const selected =
    visibleOpportunities.find((item) => item.id === selectedId) ??
    visibleOpportunities[0] ??
    null;

  // Reset per-opportunity transient ranking when selection changes
  useEffect(() => {
    setResumeChoice("");
    setRanking(null);
    setMatchError("");
  }, [selected?.id, selected?.best_match?.revision]);

  const knownRoles = useMemo(() => new Set(Object.values(groups).flat()), [groups]);
  const extraCategories = useMemo(
    () =>
      Array.from(
        new Set(
          [filters.role, ...opportunities.map((o) => o.role_category ?? "")].filter(
            (r) => r && !knownRoles.has(r) && !r.startsWith("group:"),
          ),
        ),
      ).sort(),
    [filters.role, opportunities, knownRoles],
  );

  const providerOptions = useMemo(
    () => Array.from(new Set(sources.map((s) => s.provider).concat(["manual"]))).sort(),
    [sources],
  );

  const advancedCount =
    (filters.location.trim() ? 1 : 0) +
    (filters.source ? 1 : 0) +
    (filters.academic_status ? 1 : 0) +
    (filters.host_type ? 1 : 0) +
    (filters.stipend_min ? 1 : 0) +
    (filters.posted_window && filters.posted_window !== "all" ? 1 : 0) +
    (filters.min_score ? 1 : 0) +
    (filters.hide_applied ? 1 : 0) +
    (filters.sort !== "match" ? 1 : 0) +
    (!filters.india_only ? 1 : 0);

  const hasActiveFilters =
    Boolean(filters.q) ||
    Boolean(filters.role) ||
    Boolean(filters.work_mode) ||
    (mode === "discover" && Boolean(filters.status)) ||
    advancedCount > 0;

  const clearFilters = () => {
    onFiltersChange({
      q: "",
      role: "",
      location: "",
      work_mode: "",
      source: "",
      status: mode === "saved" ? "saved" : "",
      india_only: true,
      sort: "match",
      stipend_min: "",
      posted_window: "all",
    });
  };

  const handleListKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (visibleOpportunities.length === 0) return;
    const currentIndex = Math.max(
      0,
      visibleOpportunities.findIndex((item) => item.id === selected?.id),
    );
    if (event.key === "ArrowDown" || event.key === "j") {
      event.preventDefault();
      const next = visibleOpportunities[Math.min(visibleOpportunities.length - 1, currentIndex + 1)];
      if (next?.id) onSelect(next.id);
    } else if (event.key === "ArrowUp" || event.key === "k") {
      event.preventDefault();
      const prev = visibleOpportunities[Math.max(0, currentIndex - 1)];
      if (prev?.id) onSelect(prev.id);
    } else if (event.key === "Home") {
      event.preventDefault();
      if (visibleOpportunities[0]?.id) onSelect(visibleOpportunities[0].id);
    } else if (event.key === "End") {
      event.preventDefault();
      const last = visibleOpportunities[visibleOpportunities.length - 1];
      if (last?.id) onSelect(last.id);
    } else if (event.key === "s" && selected?.id && updatingId !== selected.id) {
      event.preventDefault();
      onUpdateLifecycle(
        selected.id,
        selected.listing_status === "saved" ? "active" : "saved",
      );
    } else if (event.key === "d" && selected?.id && updatingId !== selected.id) {
      event.preventDefault();
      onUpdateLifecycle(
        selected.id,
        selected.listing_status === "dismissed" ? "active" : "dismissed",
      );
    }
  };

  const listingId = selected?.id;
  const revision = selected?.best_match?.revision;
  const ranking = comparison && comparison.listing === listingId ? comparison.reports : null;
  useEffect(() => {
    if (!listingId || !resumes?.length || !revision) return;
    const controller = new AbortController();
    rankResumesForOpportunity(listingId, controller.signal)
      .then((reports) => {
        if (!controller.signal.aborted) setRanking({ listing: listingId, reports });
      })
      .catch(() => {
        if (!controller.signal.aborted) setMatchError("Could not load saved comparisons. Try comparing again.");
      });
    return () => controller.abort();
  }, [listingId, revision, resumes]);

  const recommended = resumes?.find((r) => r.id === selected?.best_match?.resume_id);
  const activeResumeId = resumeChoice || (selectBest && recommended?.id) || resumes?.[0]?.id || "";
  const cachedReport = selected?.id ? matchCache[selected.id] : undefined;
  const activeMatch = cachedReport?.id === activeResumeId && cachedReport.revision === revision
    ? cachedReport : ranking?.find((report) => report.id === activeResumeId);

  async function handleCompare() {
    if (!selected?.id || !activeResumeId) return;
    setMatchingBusy(true);
    setMatchError("");
    try {
      const report = await runResumeMatch(
        selected.id,
        activeResumeId,
        useAi,
        useAi ? aiProvider : null,
        semantic && embeddingModel ? embeddingModel : undefined,
      );
      setMatchCache((prev) => ({ ...prev, [selected.id!]: { ...report, id: activeResumeId, revision } }));
    } catch (err) {
      setMatchError(err instanceof Error ? err.message : "Skill comparison failed.");
    } finally {
      setMatchingBusy(false);
    }
  }



  async function handleRankAll() {
    if (!selected?.id) return;
    setMatchingBusy(true);
    setMatchError("");
    try {
      setRanking({ listing: selected.id, reports: await rankResumesForOpportunity(selected.id) });
    } catch (err) {
      setMatchError(err instanceof Error ? err.message : "Could not rank resumes.");
    } finally {
      setMatchingBusy(false);
    }
  }

  const structuredDesc = useMemo(
    () => parseStructuredDescription(selected?.description),
    [selected?.description],
  );

  return (
    <div className="discover-shell">
      {lastRunBanner && (
        <div
          className="active-filters-bar"
          style={{ justifyContent: "space-between", background: "var(--surface-elevated)" }}
          role="status"
          aria-live="polite"
        >
          <span>
            Discovery complete · {lastRunBanner.sources_succeeded}/{lastRunBanner.sources_checked} boards ok ·{" "}
            {lastRunBanner.internships_kept} internships kept ({lastRunBanner.india_eligible_kept} India-eligible,{" "}
            {lastRunBanner.created_count} new)
            {Boolean(lastRunBanner.aicte_pages) && (
              <> · AICTE {lastRunBanner.aicte_pages} pages scanned
                {lastRunBanner.aicte_partial ? " (partial)" : ""}</>
            )}
          </span>
          <button
            type="button"
            className="icon-btn sm"
            aria-label="Dismiss discovery summary"
            onClick={onDismissBanner}
          >
            <X size={14} />
          </button>
        </div>
      )}

      {error && (
        <div style={{ padding: "8px 20px" }}>
          <div className="inline-alert err" role="alert">
            <span>{error}</span>
          </div>
        </div>
      )}

      <div className="discover-toolbar" role="search" aria-label="Filter opportunities">
        <div className="toolbar-search">
          <Search size={14} />
          <input
            ref={searchInputRef}
            type="search"
            className="input"
            aria-label="Search opportunities"
            placeholder={
              mode === "saved"
                ? "Search saved roles…"
                : "Search by role, company or city…"
            }
            value={filters.q}
            onChange={(e) => onFiltersChange({ ...filters, q: e.target.value })}
          />
        </div>

        {mode === "discover" && (
          <div className="segmented" role="group" aria-label="Lifecycle status">
            {statusTabs.map((tab) => (
              <button
                key={tab.value || "all"}
                type="button"
                className={"seg-btn" + (filters.status === tab.value ? " active" : "")}
                aria-pressed={filters.status === tab.value}
                onClick={() => onFiltersChange({ ...filters, status: tab.value })}
              >
                {tab.label}
              </button>
            ))}
          </div>
        )}

        <select
          className="select toolbar-select"
          aria-label="Role category"
          value={filters.role}
          onChange={(e) => onFiltersChange({ ...filters, role: e.target.value })}
        >
          <option value="">All roles</option>
          <option value="group:CS only">CS only</option>
          {Object.entries(groups).map(([family, group]) => (
            <optgroup key={family} label={family}>
              <option value={"group:" + family}>All {family}</option>
              {group.map((role) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </optgroup>
          ))}
          {extraCategories.map((role) => (
            <option key={role} value={role}>
              {role}
            </option>
          ))}
        </select>

        <select
          className="select toolbar-select"
          aria-label="Work mode"
          value={filters.work_mode}
          onChange={(e) => onFiltersChange({ ...filters, work_mode: e.target.value })}
        >
          <option value="">All modes</option>
          <option value="remote">Remote / online</option>
          <option value="hybrid">Hybrid</option>
          <option value="onsite">On-site</option>
          <option value="unknown">Unspecified</option>
        </select>

        <div className="filter-popover-wrap" ref={popoverRef}>
          <button
            type="button"
            className="btn btn-secondary"
            aria-expanded={moreFiltersOpen}
            aria-haspopup="dialog"
            onClick={() => setMoreFiltersOpen((v) => !v)}
          >
            <SlidersHorizontal size={14} />
            <span className="more-filters-label">More filters</span>
            {advancedCount > 0 && <span className="badge badge-accent">{advancedCount}</span>}
          </button>

          {moreFiltersOpen && (
            <div className="filter-popover" role="dialog" aria-label="More filters">
              <label className="field">
                <span className="field-label">Location</span>
                <input
                  type="text"
                  className="input"
                  placeholder="e.g. Bengaluru, Pune, Remote"
                  value={filters.location}
                  onChange={(e) => onFiltersChange({ ...filters, location: e.target.value })}
                />
              </label>

              <label className="field">
                <span className="field-label">Minimum stipend (INR/month)</span>
                <input
                  type="number"
                  min={0}
                  step={5000}
                  className="input"
                  placeholder="Any"
                  value={filters.stipend_min ?? ""}
                  onChange={(e) => onFiltersChange({ ...filters, stipend_min: e.target.value })}
                />
              </label>

              <label className="field">
                <span className="field-label">Date posted</span>
                <select
                  className="select"
                  value={filters.posted_window ?? "all"}
                  onChange={(e) =>
                    onFiltersChange({
                      ...filters,
                      posted_window: e.target.value as OpportunityFilters["posted_window"],
                    })
                  }
                >
                  <option value="all">Any time</option>
                  <option value="24h">Last 24 hours</option>
                  <option value="7d">Last 7 days</option>
                  <option value="30d">Last 30 days</option>
                </select>
              </label>

              <label className="field">
                <span className="field-label">Source provider</span>
                <select
                  className="select"
                  aria-label="Source provider"
                  value={filters.source}
                  onChange={(e) => onFiltersChange({ ...filters, source: e.target.value })}
                >
                  <option value="">All sources</option>
                  {providerOptions.map((provider) => (
                    <option key={provider} value={provider}>
                      {provider}
                    </option>
                  ))}
                </select>
              </label>

              <label className="field"><span className="field-label">Academic eligibility</span>
                <select className="select" value={filters.academic_status ?? ""} onChange={e => onFiltersChange({...filters, academic_status: e.target.value})}>
                  <option value="">All</option><option value="eligible">Eligible</option><option value="needs_review">Needs review</option><option value="ineligible">Ineligible</option>
                </select>
              </label>
              <label className="field"><span className="field-label">Host organisation</span>
                <select className="select" value={filters.host_type ?? ""} onChange={e => onFiltersChange({...filters, host_type: e.target.value})}>
                  <option value="">All</option><option value="government">Government</option><option value="public_sector">Public sector</option><option value="academic">Academic</option><option value="private">Private</option><option value="nonprofit">Nonprofit</option><option value="unknown">Unknown</option>
                </select>
              </label>
              <label className="field">
                <span className="field-label">Minimum match (%)</span>
                <input className="input" type="number" min={0} max={100} placeholder="Any"
                  value={filters.min_score || ""}
                  onChange={(e) => onFiltersChange({ ...filters, min_score: Math.min(100, Math.max(0, Math.trunc(Number(e.target.value)))) })} />
              </label>
              <label className="checkbox-row">
                <input type="checkbox" checked={!!filters.hide_applied}
                  onChange={(e) => onFiltersChange({ ...filters, hide_applied: e.target.checked })} />
                Hide already applied
              </label>
              <label className="field">
                <span className="field-label">Sort order</span>
                <select
                  className="select"
                  aria-label="Sort order"
                  value={filters.sort}
                  onChange={(e) =>
                    onFiltersChange({
                      ...filters,
                      sort: e.target.value as OpportunityFilters["sort"],
                    })
                  }
                >
                  <option value="match">Best match first</option>
                  <option value="urgent">Urgency and match</option>
                  <option value="deadline">Closest deadline</option>
                  <option value="stipend">Highest monthly stipend</option>
                  <option value="newest">Newest first</option>
                  <option value="preferred">Preferred skills first</option>
                  <option value="company">Company A–Z</option>
                  <option value="title">Title A–Z</option>
                </select>
              </label>

              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={filters.india_only}
                  onChange={(e) => onFiltersChange({ ...filters, india_only: e.target.checked })}
                />
                <span>India-eligible only</span>
              </label>
            </div>
          )}
        </div>

        {hasActiveFilters && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={clearFilters}>
            Clear filters
          </button>
        )}
      </div>

      {hasActiveFilters && (
        <div className="active-filters-bar">
          <span style={{ color: "var(--text-muted)" }}>Active:</span>
          {filters.q && <span className="badge">Search: {filters.q}</span>}
          {filters.role && <span className="badge">{filters.role.replace("group:", "")}</span>}
          {filters.work_mode && <span className="badge">{modeLabels[filters.work_mode as NormalizedOpportunity["work_mode"]] ?? filters.work_mode}</span>}
          {filters.location && <span className="badge">Location: {filters.location}</span>}
          {!!filters.min_score && <span className="badge">Match ≥ {filters.min_score}%</span>}
          {filters.hide_applied && <span className="badge">Already applied hidden</span>}
          {filters.stipend_min && <span className="badge tabular">Min ₹{Number(filters.stipend_min).toLocaleString("en-IN")}</span>}
          {filters.source && <span className="badge">Source: {filters.source}</span>}
          {!filters.india_only && <span className="badge">All regions</span>}
        </div>
      )}

      <div className={`discover-split ${mobileShowDetail ? "mobile-showing-detail" : ""}`}>
        <section className="discover-list-col" aria-label="Opportunity list">
          <div className="list-col-meta">
            <span className="tabular">
              {filters.sort === "match" && !!resumes?.length && "Best match · "}
              {loading
                ? "Loading listings..."
                : `${visibleOpportunities.length}${visibleOpportunities.length !== total ? ` of ${total}` : ""} ${total === 1 ? "listing" : "listings"}`}
            </span>
            <span className="listing-shortcuts">↑ ↓ Navigate · S Save</span>
          </div>

          {loading && visibleOpportunities.length === 0 ? (
            <ListSkeleton rows={6} />
          ) : visibleOpportunities.length === 0 ? (
            <EmptyState
              icon={<Search size={18} />}
              title={
                mode === "saved"
                  ? "No saved internships"
                  : hasActiveFilters
                    ? "No matching listings"
                    : "Opportunity inbox is empty"
              }
              description={
                mode === "saved"
                  ? "Bookmark listings in Discover to build your shortlist here."
                  : hasActiveFilters
                    ? "Try clearing one or more active filters."
                    : "Run discovery across verified boards or import a listing manually."
              }
              actions={
                hasActiveFilters ? (
                  <button type="button" className="btn btn-secondary" onClick={clearFilters}>
                    Clear filters
                  </button>
                ) : mode === "discover" ? (
                  <>
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={runningDiscovery}
                      onClick={onRunDiscovery}
                    >
                      {runningDiscovery ? "Running..." : "Run discovery"}
                    </button>
                    <button type="button" className="btn btn-secondary" onClick={onOpenImport}>
                      Import manual
                    </button>
                  </>
                ) : undefined
              }
            />
          ) : (
            <div
              ref={listRef}
              className="opp-listbox"
              role="listbox"
              tabIndex={0}
              aria-label="Opportunities"
              aria-activedescendant={selected?.id ? `opp-${selected.id}` : undefined}
              onKeyDown={handleListKeyDown}
            >
              {visibleOpportunities.map((opp) => {
                const isSelected = selected?.id === opp.id;
                const oppId = opp.id ?? `${opp.source_provider}:${opp.external_id}`;
                const stipend = formatCompactStipend(opp);
                const cachedMatch = opp.best_match;
                const isSaved = opp.listing_status === "saved";

                return (
                  <div
                    key={oppId}
                    id={`opp-${oppId}`}
                    role="option"
                    tabIndex={-1}
                    aria-selected={isSelected}
                    className={"opp-item" + (isSelected ? " selected" : "")}
                    style={{ cursor: "pointer" }}
                    onClick={() => {
                      if (opp.id) {
                        onSelect(opp.id);
                        setMobileShowDetail(true);
                      }
                    }}
                  >
                    <CompanyAvatar company={opp.company} />
                    <div className="opp-item-body">
                      <div className="opp-item-top">
                        <span className="opp-item-title">{opp.title}</span>
                        <div className="opp-item-right">
                          <span className="opp-item-date">
                            {formatIstShortDate(opp.posted_at ?? opp.first_seen_at)}
                          </span>
                          {opp.id && (
                            <button
                              type="button"
                              className="icon-btn sm"
                              aria-label={isSaved ? `Remove bookmark for ${opp.title}` : `Bookmark ${opp.title}`}
                              aria-pressed={isSaved}
                              disabled={updatingId === opp.id}
                              onClick={(e) => {
                                e.stopPropagation();
                                onUpdateLifecycle(opp.id!, isSaved ? "active" : "saved");
                              }}
                            >
                              <Bookmark
                                size={14}
                                fill={isSaved ? "currentColor" : "none"}
                              />
                            </button>
                          )}
                        </div>
                      </div>
                      <div className="opp-item-sub">
                        {opp.company}
                        {opp.location ? ` · ${opp.location}` : ""}
                      </div>
                      <div className="opp-item-foot">
                        <span>{modeLabels[opp.work_mode]}</span>
                        {stipend && <span className="tabular">· {stipend}</span>}
                        {cachedMatch?.score != null && (
                          <span className="badge badge-accent tabular" style={{ height: 18, fontSize: 11 }}>
                            {cachedMatch.score}% match
                          </span>
                        )}
                        {opp.eligibility_status !== "eligible" && (
                          <span
                            className={`badge ${opp.eligibility_status === "needs_review" ? "badge-warn" : ""}`}
                            style={{ height: 18, fontSize: 11 }}
                          >
                            {eligibilityLabels[opp.eligibility_status]}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        <section key={selected?.id} className="discover-detail-col" aria-label="Opportunity details">
          {!selected ? (
            <EmptyState
              icon={<Sparkles size={18} />}
              title="Select an internship"
              description="Choose a listing on the left to read role details, compare your resume, and prepare an application."
            />
          ) : (
            <article className="detail-reading-wrap" key={selected.id}>
              <button
                type="button"
                className="btn btn-secondary btn-sm mobile-detail-back"
                onClick={() => setMobileShowDetail(false)}
              >
                <ArrowLeft size={14} /> Back to listings
              </button>

              <header className="detail-top">
                <div className="detail-head-row">
                  <CompanyAvatar company={selected.company} />
                  <div style={{ minWidth: 0 }}>
                    <h2 className="detail-role-title">{selected.title}</h2>
                    <div style={{ color: "var(--text-primary)", fontWeight: 500, fontSize: 14, marginTop: 6 }}>
                      {selected.company}
                    </div>
                    <div className="detail-company-line">
                      <span>{selected.location ?? "Location unspecified"}</span>
                      <span style={{ color: "var(--text-muted)" }}>·</span>
                      <span>{modeLabels[selected.work_mode]}</span>
                      {selected.eligibility_status !== "eligible" && (<span
                        className={`badge ${
                            selected.eligibility_status === "needs_review"
                              ? "badge-warn"
                              : ""
                        }`}
                      >
                        {eligibilityLabels[selected.eligibility_status]}
                      </span>)}
                    </div>
                  </div>

                </div>

                <div className="detail-action-row">
                  {selected.id && (
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() => onPrepareApplication(selected, activeResumeId || undefined)}
                    >
                      Prepare application
                    </button>
                  )}

                  {selected.id && (
                    <>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        disabled={updatingId === selected.id}
                        aria-pressed={selected.listing_status === "saved"}
                        onClick={() =>
                          onUpdateLifecycle(
                            selected.id!,
                            selected.listing_status === "saved" ? "active" : "saved",
                          )
                        }
                      >
                        <Bookmark
                          size={14}
                          fill={selected.listing_status === "saved" ? "currentColor" : "none"}
                        />
                        {selected.listing_status === "saved" ? "Saved" : "Save"}
                      </button>

                      <button
                        type="button"
                        className="btn btn-ghost"
                        disabled={updatingId === selected.id}
                        onClick={() =>
                          onUpdateLifecycle(
                            selected.id!,
                            selected.listing_status === "dismissed" ? "active" : "dismissed",
                          )
                        }
                      >
                        {selected.listing_status === "dismissed" ? "Restore" : "Dismiss"}
                      </button>
                    </>
                  )}

                  {isSafeHttpUrl(selected.apply_url) && (
                    <a
                      className="btn btn-secondary"
                      href={selected.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Original listing <ExternalLink size={13} />
                    </a>
                  )}
                </div>
              </header>

              <ListingWarnings items={selected.review_warnings} />

              <div className="detail-facts">
                {(selected.stipend_min != null || selected.stipend_max != null) && <div className="fact-cell">
                  <span className="fact-label">Stipend</span><span className="fact-value tabular">{formatStipend(selected)}</span>
                </div>}
                {selected.internship_duration && <div className="fact-cell">
                  <span className="fact-label">Duration</span><span className="fact-value">{selected.internship_duration}</span>
                </div>}
                {selected.role_category && <div className="fact-cell">
                  <span className="fact-label">Category</span><span className="fact-value">{selected.role_category}</span>
                </div>}
                <div className="fact-cell">
                  <span className="fact-label">{selected.posted_at ? "Posted" : "Discovered"}</span>
                  <span className="fact-value tabular">{formatIstDateOnly(selected.posted_at ?? selected.first_seen_at)}</span>
                </div>
                {selected.host_type && selected.host_type !== "unknown" && <div className="fact-cell"><span className="fact-label">Host</span><span className="fact-value">{selected.host_type.replace("_"," ")}</span></div>}
                {selected.academic_status && (selected.academic_status !== "needs_review" || selected.academic_reasons?.some(r => r !== "No structured academic criteria published.")) && <div className="fact-cell"><span className="fact-label">Academic eligibility</span><span className="fact-value" title={selected.academic_reasons?.join("; ")}>{selected.academic_status.replace("_"," ")}</span></div>}
                {selected.academic_reasons?.some(r => r !== "No structured academic criteria published.") && <div className="fact-cell"><span className="fact-label">Academic criteria</span><span className="fact-value">{selected.academic_reasons.join(" · ")}</span></div>}
                {selected.deadline && <div className="fact-cell">
                  <span className="fact-label">Apply by</span><span className="fact-value">{formatIstDateOnly(selected.deadline)}</span>
                </div>}
              </div>

              {(selected.required_skills.length > 0 || selected.preferred_skills.length > 0) && (
                <section className="detail-section">
                  <span className="section-label">Relevant skills</span>
                  <div className="chip-list">
                    {selected.required_skills.map((skill) => {
                      const matched = activeMatch?.matched.includes(skill);
                      const missing = activeMatch?.missing.includes(skill);
                      return (
                        <span
                          key={skill}
                          className={`skill-chip ${matched ? "matched" : missing ? "missing" : ""}`}
                        >
                          {skill}
                        </span>
                      );
                    })}
                    {selected.preferred_skills
                      .filter((s) => !selected.required_skills.includes(s))
                      .map((skill) => (
                        <span key={`pref-${skill}`} className="skill-chip">
                          {skill}
                        </span>
                      ))}
                  </div>
                </section>
              )}

              {selected.id && (
                <section className="surface-panel match-panel" aria-label="Resume match">
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
                    <span style={{ fontSize: 13.5, fontWeight: 600 }}>Resume match</span>
                    {activeMatch && activeMatch.score !== null && (
                      <span className="badge badge-accent tabular">
                        {activeMatch.score}% match · ATS {activeMatch.ats}/100
                      </span>
                    )}
                  </div>

                  {recommended && selected.best_match && (
                    <p className="field-hint">
                      Best local match · {recommended.name} · {selected.best_match.score}% skill coverage
                      {selected.best_match.missing.length > 0 && " · Missing " + selected.best_match.missing.slice(0, 3).join(", ")}
                    </p>
                  )}
                  {matchError && (
                    <div className="inline-alert err" role="alert">
                      {matchError}
                    </div>
                  )}

                  {!resumes || resumes.length === 0 ? (
                    <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
                      No resume uploaded yet.{" "}
                      <a href="#resumes" style={{ color: "var(--accent)", fontWeight: 500 }}>
                        Add a resume to compare skills
                      </a>
                    </div>
                  ) : (
                    <>
                      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                        <select
                          className="select"
                          style={{ flex: "1 1 220px" }}
                          aria-label="Resume for comparison"
                          disabled={matchingBusy}
                          value={activeResumeId}
                          onChange={(e) => setResumeChoice(e.target.value)}
                        >
                          {resumes.map((r) => (
                            <option key={r.id} value={r.id}>
                              {r.name} · {formatIstShortDate(r.created_at)}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          className="btn btn-primary"
                          disabled={matchingBusy}
                          onClick={handleCompare}
                        >
                          {matchingBusy ? "Comparing..." : "Compare skills"}
                        </button>
                        {resumes.length > 1 && !ranking && (
                          <button
                            type="button"
                            className="btn btn-secondary"
                            disabled={matchingBusy}
                            onClick={handleRankAll}
                          >
                            Compare all resumes locally
                          </button>
                        )}
                      </div>

                      {aiProvider && (
                        <label className="checkbox-row" style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                          <input
                            type="checkbox"
                            disabled={matchingBusy}
                            checked={useAi}
                            onChange={(e) => setUseAi(e.target.checked)}
                          />
                          <span>
                            Share skill names and required gaps with {aiProvider}
                          </span>
                        </label>
                      )}

                      {embeddingModel && (
                        <label className="checkbox-row">
                          <input type="checkbox" disabled={matchingBusy} checked={semantic}
                            onChange={(e) => setSemantic(e.target.checked)} />
                          Compare skill names with {embeddingModel} on Ollama
                        </label>
                      )}

                      {ranking && ranking.length > 1 && (
                        <div aria-label="Local resume comparison" style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                          {ranking.map((r) => (
                            <button
                              key={r.id}
                              type="button"
                              className={`btn btn-sm ${activeResumeId === r.id ? "btn-primary" : "btn-secondary"}`}
                              aria-pressed={activeResumeId === r.id}
                              onClick={() => {
                                if (r.id) setResumeChoice(r.id);
                                setMatchCache((prev) => ({ ...prev, [selected.id!]: { ...r, revision } }));
                              }}
                            >
                              {r.name} · {r.score === null ? "No skills" : `${r.score}% · ATS ${r.ats}`}
                            </button>
                          ))}
                        </div>
                      )}

                      {activeMatch && (
                        <div role="status" style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 13 }}>
                          {activeMatch.score === null ? (
                            <span style={{ color: "var(--text-muted)" }}>
                              No recognized technical skills in this listing.
                            </span>
                          ) : (
                            <>
                              <div>
                                <span style={{ color: "var(--text-muted)" }}>Matched: </span>
                                <span>{activeMatch.matched.join(", ") || "None"}</span>
                              </div>
                              <div>
                                <span style={{ color: "var(--text-muted)" }}>Missing: </span>
                                <span>{activeMatch.missing.join(", ") || "None"}</span>
                              </div>
                              {!!activeMatch.required_gaps?.length && (
                                <div>Required gaps · {activeMatch.required_gaps.join(", ")}</div>
                              )}
                              {!!activeMatch.related?.length && (
                                <details>
                                  <summary>Related experience · {activeMatch.related.length}</summary>
                                  <p className="field-hint">These connections do not increase skill coverage.</p>
                                  {activeMatch.related.map((link) => (
                                    <p key={link.area}>
                                      {link.area} · {link.experience}{link.project ? " project" : ""} relates to {link.gap}
                                    </p>
                                  ))}
                                </details>
                              )}
                              {activeMatch.semantic && (
                                <div className="field-hint">
                                  {activeMatch.semantic.status === "compared"
                                    ? activeMatch.semantic.links?.length
                                      ? "Possible skill connections · " + activeMatch.semantic.links.map((l) => l.experience + " → " + l.gap).join(", ")
                                      : "No close semantic connections found."
                                    : activeMatch.semantic.status === "insufficient"
                                      ? "Semantic comparison needs both experience and a skill gap."
                                      : "Ollama embeddings unavailable. Local results are still shown."}
                                </div>
                              )}
                              {activeMatch.priority.length > 0 && (
                                <div>
                                  <span style={{ color: "var(--text-muted)" }}>Suggested priorities: </span>
                                  <span style={{ color: "var(--accent)", fontWeight: 500 }}>
                                    {activeMatch.priority.join(", ")}
                                  </span>
                                </div>
                              )}
                              {["unconfigured", "fallback"].includes(activeMatch.ai) && (
                                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                                  AI prioritization unavailable; showing local skill analysis.
                                </span>
                              )}
                            </>
                          )}
                        </div>
                      )}
                    </>
                  )}
                </section>
              )}

              {structuredDesc.overview.length === 0 &&
              structuredDesc.responsibilities.length === 0 &&
              structuredDesc.requirements.length === 0 && structuredDesc.other.length === 0 ? (
                <section className="detail-section">
                  <span className="section-label">Overview</span>
                  <p className="detail-prose" style={{ color: "var(--text-muted)" }}>
                    No description available.
                  </p>
                </section>
              ) : (
                <>
                  {structuredDesc.overview.length > 0 && (
                    <section className="detail-section">
                      <span className="section-label">Overview</span>
                      <div className="detail-prose">{structuredDesc.overview.join("\n\n")}</div>
                    </section>
                  )}
                  {structuredDesc.responsibilities.length > 0 && (
                    <section className="detail-section">
                      <span className="section-label">Responsibilities</span>
                      <ul className="detail-bullets">
                        {structuredDesc.responsibilities.map((line, i) => (
                          <li key={i}>{line}</li>
                        ))}
                      </ul>
                    </section>
                  )}
                  {structuredDesc.requirements.length > 0 && (
                    <section className="detail-section">
                      <span className="section-label">Requirements</span>
                      <ul className="detail-bullets">
                        {structuredDesc.requirements.map((line, i) => (
                          <li key={i}>{line}</li>
                        ))}
                      </ul>
                    </section>
                  )}
                  {structuredDesc.other.length > 0 && (
                    <section className="detail-section">
                      <span className="section-label">Additional details</span>
                      <div className="detail-prose">{structuredDesc.other.join("\n\n")}</div>
                    </section>
                  )}
                </>
              )}

              <details style={{ fontSize: 12.5, color: "var(--text-muted)", borderTop: "1px solid var(--border-subtle)", paddingTop: 12 }}>
                <summary style={{ cursor: "pointer", fontWeight: 500 }}>
                  Source provenance & eligibility · {selected.source_name}
                </summary>
                <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 4 }}>
                  {selected.eligibility_reason && <div>Eligibility: {selected.eligibility_reason}</div>}
                  <div>First seen: {formatIstTimestamp(selected.first_seen_at)}</div>
                  {selected.provenance.map((entry, idx) => (
                    <div key={idx}>
                      <code>
                        {entry.provider ?? entry.source_provider ?? "unknown"}:{entry.source_key ?? "unknown"}
                      </code>{" "}
                      · id <code>{entry.external_id ?? "—"}</code>
                    </div>
                  ))}
                </div>
              </details>
            </article>
          )}
        </section>
      </div>
    </div>
  );
}
