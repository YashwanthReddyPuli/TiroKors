export type WorkMode = "remote" | "hybrid" | "onsite" | "unknown";
export type EligibilityStatus = "eligible" | "ineligible" | "needs_review";
export type ListingStatus = "active" | "saved" | "dismissed" | "expired" | "unknown";
export type PolicyStatus = "verified" | "unverified" | "unsupported" | "manual_only";
export type ConnectorHealthStatus = "operational" | "degraded" | "unsupported" | "unconfigured";

export interface ProvenanceEntry {
  provider?: string | null;
  source_provider?: string | null;
  source_key?: string | null;
  external_id?: string | null;
  source_url?: string | null;
}

export interface NormalizedOpportunity {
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
  total: intOrNumber;
}

type intOrNumber = number;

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
  raw_fetched: number;
  rejection_counts?: Record<string,number>;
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
  telegram: boolean;
  email: boolean;
  digest: boolean;
}

export interface Preferences {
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
  sort: "newest" | "company" | "title" | "preferred";
}
