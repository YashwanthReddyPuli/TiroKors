import { fetchRolePresets } from "../api";
import { ListingWarnings } from "./IntegrationTools";
import { ResumeMatch } from "./ResumeTools";
import { KeyboardEvent, useRef, useEffect, useState } from "react";
import type {
  ConnectorHealth,
  DiscoveryRunResult,
  ListingStatus,
  NormalizedOpportunity,
  OpportunityFilters,
} from "../types";
import {
  formatIstTimestamp,
  formatRelativeDate,
  formatStipend,
  isSafeHttpUrl,
} from "../utils";

interface DiscoverViewProps {
  opportunities: NormalizedOpportunity[];
  total: number;
  selectedId: string | null;
  onSelect: (id: string) => void;
  filters: OpportunityFilters;
  onFiltersChange: (next: OpportunityFilters) => void;
  sources: ConnectorHealth[];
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
}

const modeLabels = {remote: "Remote / online", hybrid: "Hybrid", onsite: "On-site", unknown: "Unspecified"};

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
  opportunities,
  total,
  selectedId,
  onSelect,
  filters,
  onFiltersChange,
  sources,
  loading,
  error,
  updatingId,
  lastRunBanner,
  onDismissBanner,
  onUpdateLifecycle,
  onOpenImport,
  onRunDiscovery,
  runningDiscovery,
}: DiscoverViewProps) {
  const listRef = useRef<HTMLDivElement>(null);

  const [groups, setGroups] = useState<Record<string, string[]>>({});
  useEffect(() => {
    const controller = new AbortController();
    fetchRolePresets(controller.signal)
      .then(data => setGroups(data.groups))
      .catch(() => {}); // Local result categories remain available offline.
    return () => controller.abort();
  }, []);
  const known = new Set(Object.values(groups).flat());
  const categories = Array.from(new Set([filters.role,
    ...opportunities.map(o => o.role_category ?? "")].filter(r => r && !known.has(r) && !r.startsWith("group:")))).sort();

  const selected =
    opportunities.find((item) => item.id === selectedId) ?? opportunities[0] ?? null;

  const providerOptions = Array.from(
    new Set(sources.map((s) => s.provider).concat(["manual"])),
  ).sort();

  const hasActiveFilters =
    Boolean(filters.q) ||
    Boolean(filters.role) ||
    Boolean(filters.work_mode) ||
    Boolean(filters.source) ||
    Boolean(filters.status) ||
    !filters.india_only;

  const clearFilters = () => {
    onFiltersChange({
      q: "",
      role: "",
      location: "",
      work_mode: "",
      source: "",
      status: "",
      india_only: true,
      sort: "newest",
    });
  };

  const handleListKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (opportunities.length === 0) return;
    const currentIndex = Math.max(
      0,
      opportunities.findIndex((item) => item.id === selected?.id),
    );

    if (event.key === "ArrowDown" || event.key === "j") {
      event.preventDefault();
      const next = opportunities[Math.min(opportunities.length - 1, currentIndex + 1)];
      if (next?.id) onSelect(next.id);
    } else if (event.key === "ArrowUp" || event.key === "k") {
      event.preventDefault();
      const prev = opportunities[Math.max(0, currentIndex - 1)];
      if (prev?.id) onSelect(prev.id);
    } else if (event.key === "Home") {
      event.preventDefault();
      const first = opportunities[0];
      if (first?.id) onSelect(first.id);
    } else if (event.key === "End") {
      event.preventDefault();
      const last = opportunities[opportunities.length - 1];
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

  return (
    <div className="discover-root">
      {lastRunBanner && (
        <div className="run-banner" role="status" aria-live="polite">
          <span>
            Discovery finished: checked {lastRunBanner.sources_checked} source(s), kept{" "}
            {lastRunBanner.internships_kept} internship(s) ({lastRunBanner.india_eligible_kept}{" "}
            India-eligible), {lastRunBanner.created_count} new,{" "}
            {lastRunBanner.deduplicated_count} deduplicated.
          </span>
          <button
            type="button"
            className="icon-button"
            aria-label="Dismiss discovery summary"
            onClick={onDismissBanner}
          >
            ✕
          </button>
        </div>
      )}

      {error && (
        <div className="alert error-alert" role="alert">
          {error}
        </div>
      )}

      <div className="filter-bar" role="search" aria-label="Filter opportunities">
        <div className="search-input-wrap">
          <input
            type="search"
            aria-label="Search opportunities"
            placeholder="Search title, company, location, or description..."
            value={filters.q}
            onChange={(e) => onFiltersChange({ ...filters, q: e.target.value })}
          />
        </div>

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

        <select
          aria-label="Role category"
          value={filters.role}
          onChange={e => onFiltersChange({...filters, role: e.target.value})}
        >
          <option value="">All roles</option>
          <option value="group:CS only">CS only</option>
          {Object.entries(groups).map(([family, group]) => (
            <optgroup key={family} label={family}>
              <option value={"group:" + family}>All {family}</option>
              {group.map(role => <option key={role} value={role}>{role}</option>)}
            </optgroup>
          ))}
          {categories.map(role => <option key={role} value={role}>{role}</option>)}
        </select>

        <select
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

        <select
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

        <select
          aria-label="Sort order"
          value={filters.sort}
          onChange={(e) =>
            onFiltersChange({
              ...filters,
              sort: e.target.value as OpportunityFilters["sort"],
            })
          }
        >
          <option value="newest">Newest first</option>
          <option value="preferred">Preferred skills first</option>
          <option value="company">Company A–Z</option>
          <option value="title">Title A–Z</option>
        </select>

        <label className="checkbox-inline">
          <input
            type="checkbox"
            checked={filters.india_only}
            onChange={(e) =>
              onFiltersChange({ ...filters, india_only: e.target.checked })
            }
          />
          <span>India-eligible only</span>
        </label>
      </div>

      <div className="discover-panes">
        <section className="list-pane" aria-label="Opportunity list">
          <header className="pane-header">
            <span className="pane-count">
              {loading ? "Loading..." : `${total} ${total === 1 ? "listing" : "listings"}`}
            </span>
            <span className="quiet kbd-hint">↑/↓ navigate · S save · D dismiss</span>
          </header>

          {opportunities.length === 0 ? (
            <div className="empty compact">
              <h3>{hasActiveFilters ? "No matching listings" : "Opportunity inbox is empty"}</h3>
              <p>
                {hasActiveFilters
                  ? "Try broadening your search or clearing active filters."
                  : "Run discovery against configured sources or import an internship manually."}
              </p>
              <div className="empty-actions">
                {hasActiveFilters ? (
                  <button type="button" className="secondary" onClick={clearFilters}>
                    Clear filters
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      className="primary"
                      disabled={runningDiscovery}
                      onClick={onRunDiscovery}
                    >
                      {runningDiscovery ? "Running..." : "Run discovery"}
                    </button>
                    <button type="button" className="secondary" onClick={onOpenImport}>
                      Import manual
                    </button>
                  </>
                )}
              </div>
            </div>
          ) : (
            <div
              ref={listRef}
              className="opp-list"
              role="listbox"
              tabIndex={0}
              aria-label="Opportunities"
              aria-activedescendant={selected?.id ? `opp-${selected.id}` : undefined}
              onKeyDown={handleListKeyDown}
            >
              {opportunities.map((opp) => {
                const isSelected = selected?.id === opp.id;
                const oppId = opp.id ?? `${opp.source_provider}:${opp.external_id}`;
                return (
                  <button
                    key={oppId}
                    id={`opp-${oppId}`}
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    className={"opp-row" + (isSelected ? " selected" : "")}
                    onClick={() => opp.id && onSelect(opp.id)}
                  >
                    <div className="opp-row-top">
                      <span className="opp-title">{opp.title}</span>
                      <span className="opp-date">
                        {formatRelativeDate(opp.posted_at ?? opp.first_seen_at)}
                      </span>
                    </div>
                    <div className="opp-company">
                      {opp.company}
                      {opp.location ? ` · ${opp.location}` : ""}
                    </div>
                    <div className="opp-badges">
                      <span className={`pill mode-${opp.work_mode}`}>{modeLabels[opp.work_mode]}</span>
                      <span className={`pill elig-${opp.eligibility_status}`}>
                        {eligibilityLabels[opp.eligibility_status]}
                      </span>
                      {opp.listing_status !== "active" && (
                        <span className={`pill status-${opp.listing_status}`}>
                          {opp.listing_status}
                        </span>
                      )}
                      <span className="pill subtle">{opp.source_provider}</span>
                      {opp.preferred_skills.length > 0 && <span className="pill">{opp.preferred_skills.length} preferred</span>}
                      {!!opp.review_warnings?.length && <span className="pill">Check listing</span>}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </section>

        <section className="detail-pane" aria-label="Opportunity details">
          {!selected ? (
            <div className="empty">
              <h3>Select an opportunity</h3>
              <p>Choose a listing from the inbox to inspect eligibility, stipend, skills, and apply details.</p>
            </div>
          ) : (
            <article className="detail-content">
              <header className="detail-header">
                <div className="detail-title-block">
                  <div className="detail-badges">
                    <span className={`pill elig-${selected.eligibility_status}`}>
                      {eligibilityLabels[selected.eligibility_status]}
                    </span>
                    <span className={`pill mode-${selected.work_mode}`}>{modeLabels[selected.work_mode]}</span>
                    <span className={`pill status-${selected.listing_status}`}>
                      {selected.listing_status}
                    </span>
                  </div>
                  <h2>{selected.title}</h2>
                  <ListingWarnings items={selected.review_warnings} />
                  <p className="detail-company">
                    <strong>{selected.company}</strong>
                    {selected.location ? ` · ${selected.location}` : " · Location unspecified"}
                  </p>
                </div>

                <div className="detail-actions">
                  {selected.id && (
                    <>
                      <button
                        type="button"
                        className={
                          selected.listing_status === "saved" ? "primary" : "secondary"
                        }
                        disabled={updatingId === selected.id}
                        onClick={() =>
                          onUpdateLifecycle(
                            selected.id!,
                            selected.listing_status === "saved" ? "active" : "saved",
                          )
                        }
                      >
                        {selected.listing_status === "saved" ? "Saved" : "Save"}
                      </button>
                      <button
                        type="button"
                        className="secondary"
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
                  {isSafeHttpUrl(selected.apply_url) ? (
                    <a
                      className="primary link-button"
                      href={selected.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Open apply link ↗
                    </a>
                  ) : (
                    <span className="quiet no-url">No apply URL</span>
                  )}
                </div>
              </header>

              {selected.id && <ResumeMatch key={selected.id} id={selected.id} url={selected.apply_url} />}
              {selected.eligibility_reason && (
                <div className="eligibility-note">
                  <strong>Eligibility:</strong> {selected.eligibility_reason}
                </div>
              )}

              <dl className="detail-meta-grid">
                <div>
                  <dt>Stipend</dt>
                  <dd>{formatStipend(selected)}</dd>
                </div>
                <div>
                  <dt>Duration</dt>
                  <dd>{selected.internship_duration ?? "Unspecified"}</dd>
                </div>
                <div>
                  <dt>Role category</dt>
                  <dd>{selected.role_category ?? "Uncategorized"}</dd>
                </div>
                <div>
                  <dt>Source</dt>
                  <dd>{selected.source_name}</dd>
                </div>
                <div>
                  <dt>Posted</dt>
                  <dd>{formatIstTimestamp(selected.posted_at)}</dd>
                </div>
                <div>
                  <dt>First seen</dt>
                  <dd>{formatIstTimestamp(selected.first_seen_at)}</dd>
                </div>
              </dl>

              {(selected.required_skills.length > 0 || selected.preferred_skills.length > 0) && (
                <section className="detail-section">
                  <h3>Skills</h3>
                  {selected.required_skills.length > 0 && (
                    <div className="skill-group">
                      <span className="quiet">Required:</span>
                      <div className="chip-row">
                        {selected.required_skills.map((skill) => (
                          <span key={skill} className="chip">
                            {skill}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {selected.preferred_skills.length > 0 && (
                    <div className="skill-group">
                      <span className="quiet">Your preferred skills mentioned here</span>
                      <div className="chip-row">
                        {selected.preferred_skills.map((skill) => (
                          <span key={skill} className="chip subtle">
                            {skill}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </section>
              )}

              <section className="detail-section">
                <h3>Description</h3>
                <div className="description-body">
                  {selected.description?.trim()
                    ? selected.description
                    : "No description was provided for this listing."}
                </div>
              </section>

              {selected.provenance.length > 0 && (
                <section className="detail-section">
                  <h3>Provenance</h3>
                  <ul className="provenance-list">
                    {selected.provenance.map((entry, idx) => (
                      <li key={idx} className="quiet">
                        <code>
                          {entry.provider ?? entry.source_provider ?? "unknown"}:{entry.source_key ?? "unknown"}
                        </code>{" "}
                        · external ID <code>{entry.external_id ?? "—"}</code>
                        {isSafeHttpUrl(entry.source_url) && (
                          <>
                            {" "}
                            ·{" "}
                            <a
                              href={entry.source_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-link"
                            >
                              Source link ↗
                            </a>
                          </>
                        )}
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </article>
          )}
        </section>
      </div>
    </div>
  );
}
