export type WorkMode = "remote" | "hybrid" | "onsite" | "unknown";
export type EligibilityStatus = "eligible" | "ineligible" | "needs_review";
export type ListingStatus = "active" | "saved" | "dismissed" | "expired" | "unknown";
export type PolicyStatus = "verified" | "unverified" | "unsupported" | "manual_only";
export type ConnectorHealthStatus = "operational" | "degraded" | "unsupported" | "unconfigured";

export type SectionId =
  | "overview"
  | "discover"
  | "saved"
  | "applications"
  | "interviews"
  | "resumes"
  | "analytics"
  | "notifications"
  | "settings";

export type ThemePreference = "system" | "dark" | "light";

export interface ProvenanceEntry {
  provider?: string | null;
  source_provider?: string | null;
  source_key?: string | null;
  external_id?: string | null;
  source_url?: string | null;
}

export interface NormalizedOpportunity {
  best_match?: { revision?: string; score: number; resume_id: string; missing: string[] } | null;
  id: string | null;
  external_id: string;
  title: string;
  company: string;
  company_domain: string | null;
  location: string | null;
  country_code: string | null;
  work_mode: WorkMode;
  employment_type: string | null;
  internship_duration: string | null;
  stipend_min: number | null;
  stipend_max: number | null;
  currency: string | null;
  stipend_period: string | null;
  description: string | null;
  required_skills: string[];
  preferred_skills: string[];
  role_category: string | null;
  review_warnings?: string[];
  eligibility_status: EligibilityStatus;
  eligibility_reason: string | null;
  academic_status?: "eligible" | "ineligible" | "needs_review";
  academic_reasons?: string[];
  host_type?: string;
  apply_url: string | null;
  source_url: string | null;
  source_name: string;
  source_provider: string;
  source_key: string;
  posted_at: string | null;
  deadline: string | null;
  first_seen_at: string | null;
  last_seen_at: string | null;
  listing_status: ListingStatus;
  provenance: ProvenanceEntry[];
}

export interface OpportunitiesResponse {
  items: NormalizedOpportunity[];
  total: number;
}

export interface ConnectorHealth {
  provider: string;
  external_key: string;
  display_name: string;
  policy_status: PolicyStatus;
  status: ConnectorHealthStatus;
  enabled: boolean;
  integration_method: string;
  auth_required: boolean;
  rate_limit_note: string;
  last_success_at: string | null;
  last_error: string | null;
  listings_count: number;
}

export interface DiscoveryRunError {
  provider: string;
  external_key: string;
  error_type: string;
  message: string;
}

export interface DiscoveryRunResult {
  run_id: string;
  started_at: string;
  finished_at: string;
  sources_checked: number;
  sources_succeeded: number;
  sources_failed: number;
  aicte_pages?: number;
  aicte_total?: number;
  aicte_partial?: boolean;
  raw_fetched: number;
  rejection_counts?: Record<string, number>;
  internships_kept: number;
  india_eligible_kept: number;
  created_count: number;
  updated_count: number;
  deduplicated_count: number;
  errors: DiscoveryRunError[];
}

export interface SourcesResponse {
  items: ConnectorHealth[];
  last_run: DiscoveryRunResult | null;
}

export interface ManualImportPayload {
  title: string;
  company: string;
  apply_url?: string | null;
  location?: string | null;
  work_mode: WorkMode;
  description?: string | null;
  stipend_min?: number | null;
  stipend_max?: number | null;
  currency?: string | null;
  stipend_period?: string | null;
}

export interface NotificationSettings {
  match_alerts?: boolean;
  threshold?: number;
  telegram: boolean;
  email: boolean;
  digest: boolean;
  digest_hour?: number;
  quiet_start?: number;
  quiet_end?: number;
}

export interface AcademicProfile {
  degree: string;
  branch: string;
  graduation_year: number | null;
  semester: number | null;
  cgpa: number | null;
  available_months: number | null;
}

export interface Preferences {
  aicte_skills?: string[];
  academic_profile?: AcademicProfile;
  match_sort?: OpportunityFilters["sort"];
  match_minimum?: number;
  select_best_resume?: boolean;
  hide_applied?: boolean;
  gmail_jobs?: boolean;
  roles: string[];
  keywords: string[];
  excluded_keywords: string[];
  required_skills: string[];
  preferred_skills: string[];
  locations: string[];
  work_modes?: string[];
  stipend_min_inr: number;
  duration_months?: number[];
  discovery_frequency_hours: number;
  ai_provider: string;
  ai_model: string;
  embedding_model?: string;
  notifications: NotificationSettings;
}

export interface OpportunityFilters {
  q: string;
  role: string;
  location: string;
  work_mode: string;
  source: string;
  status: string;
  india_only: boolean;
  min_score?: number;
  hide_applied?: boolean;
  academic_status?: string;
  host_type?: string;
  sort: "match" | "urgent" | "deadline" | "stipend" | "newest" | "company" | "title" | "preferred";
  stipend_min?: string;
  posted_window?: "all" | "24h" | "7d" | "30d";
}

export interface ResumeItem {
  id: string;
  name: string;
  skills: string[];
  created_at: string;
}

export interface MatchReport {
  required_gaps?: string[];
  semantic?: {
    status: "compared" | "unavailable" | "insufficient" | "unconfigured";
    links?: { experience: string; gap: string; similarity: number }[];
  };
  related?: { area: string; experience: string; gap: string; project: boolean }[];
  score: number | null;
  ats: number | null;
  matched: string[];
  missing: string[];
  flags?: string[];
  priority: string[];
  ai: string;
  id?: string;
  name?: string;
}

export interface MaterialPreview {
  text: string;
  diff: string;
  can_export: boolean;
  cover: string;
  recruiter: string;
  quality: {
    missing_sections: string[];
    passed: boolean;
  };
}

export type BackendApplicationRow = import("./workspace").ApplicationRecord & {
  reviewWarnings?: string[];
  revision: number;
  transitions: string[];
  resumeAvailable: boolean;
};

export interface ApplicationEventRow {
  revision: number;
  at: string;
  status: string;
  action: string;
  note: string;
}

export interface AnalyticsGroup {
  key: string;
  total: number;
  applied: number;
  interviews: number;
  offers: number;
  interview_rate: number;
}

export interface AnalyticsSummaryResponse {
  total: number;
  due: string[];
  upcoming: string[];
  by_status: Record<string, number>;
  summary: {
    conversion_funnel: Record<string, number>;
    applications_per_day: Record<string, number>;
    average_response_time_hours: number | null;
    rejection_rate: number;
    applied_denominator: number;
    interview_conversion_rate: number;
    response_rate: number;
    source_performance: AnalyticsGroup[];
    role_performance: AnalyticsGroup[];
    resume_version_performance: AnalyticsGroup[];
  };
}

export type WorkerReport =
  | { state: "waiting" }
  | { state: "stale"; checked_at: string }
  | {
      state: "recent";
      checked_at: string;
      auto_discovery: boolean;
      email: boolean;
      telegram: boolean;
      providers: Record<string, boolean>;
    };

export interface NotificationItem {
  message: string;
  at: string;
  delivery: Record<string, string>;
}

export interface NotificationsResponse {
  worker: WorkerReport;
  configured: boolean;
  connected: boolean;
  items: NotificationItem[];
}
