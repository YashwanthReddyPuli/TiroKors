import type {
  AnalyticsGroup,
  AnalyticsSummaryResponse,
  ApplicationEventRow,
  BackendApplicationRow,
  DiscoveryRunResult,
  ListingStatus,
  ManualImportPayload,
  MatchReport,
  MaterialPreview,
  NormalizedOpportunity,
  NotificationsResponse,
  OpportunitiesResponse,
  OpportunityFilters,
  Preferences,
  ResumeItem,
  SourcesResponse,
} from "./types";

export async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    cache: "no-store",
    ...init,
    headers: {
      ...(init?.body && !(init.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...(init?.method ? { "X-TiroKors": "1" } : {}),
      ...init?.headers,
    },
  });

  if (response.status === 401) window.dispatchEvent(new Event("session-ended"));
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    throw new Error(`Unexpected response format (${response.status})`);
  }

  const data: unknown = await response.json();
  if (!response.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : `Request failed with status ${response.status}`;
    throw new Error(detail);
  }
  return data as T;
}

export async function checkHealth(signal?: AbortSignal): Promise<boolean> {
  const response = await fetch("/api/v1/health", { signal, cache: "no-store" });
  if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("API did not return a healthy JSON response");
  }
  const data: unknown = await response.json();
  if (!data || typeof data !== "object" || !("status" in data) || data.status !== "ok") {
    throw new Error("API status was not ok");
  }
  return true;
}

export interface SessionStatus {
  authenticated: boolean;
  initialized: boolean;
  setup_required: boolean;
  setup_pending_ack: boolean;
  migration_from_token: boolean;
  last_login_at: string | null;
  session_id: string | null;
}

export interface ActiveSessionItem {
  id: string;
  is_current: boolean;
  device: string;
  remember_device: boolean;
  created_at: string | null;
  last_seen_at: string | null;
  expires_at: string;
}

export interface SessionsResponse {
  last_login_at: string | null;
  password_updated_at: string | null;
  remaining_recovery_codes: number;
  sessions: ActiveSessionItem[];
}

export const session = (signal?: AbortSignal) =>
  requestJson<SessionStatus>("/api/v1/auth/session", { signal });

export const setupOwner = (
  bootstrap_secret: string,
  password: string,
  confirm_password: string,
) =>
  requestJson<{ setup_pending_ack: boolean; ack_token: string; recovery_codes: string[] }>(
    "/api/v1/auth/setup",
    {
      method: "POST",
      body: JSON.stringify({ bootstrap_secret, password, confirm_password }),
    },
  );

export const acknowledgeSetup = (
  ack_token: string,
  acknowledged: boolean,
  remember_device = false,
) =>
  requestJson<{ authenticated: boolean; initialized: boolean; session_id: string }>(
    "/api/v1/auth/setup/acknowledge",
    {
      method: "POST",
      body: JSON.stringify({ ack_token, acknowledged, remember_device }),
    },
  );

export const login = (password: string, remember_device = false) =>
  requestJson<{ authenticated: boolean; session_id: string; remember_device: boolean }>(
    "/api/v1/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ password, remember_device }),
    },
  );

export const logout = () => requestJson("/api/v1/auth/logout", { method: "POST" });

export const changePassword = (
  current_password: string,
  new_password: string,
  confirm_password: string,
) =>
  requestJson<{ password_changed: boolean; session_id: string }>(
    "/api/v1/auth/password/change",
    {
      method: "POST",
      body: JSON.stringify({ current_password, new_password, confirm_password }),
    },
  );

export const redeemRecoveryCode = (
  recovery_code: string,
  new_password: string,
  confirm_password: string,
) =>
  requestJson<{ authenticated: boolean; session_id: string; remaining_recovery_codes: number }>(
    "/api/v1/auth/recovery/redeem",
    {
      method: "POST",
      body: JSON.stringify({ recovery_code, new_password, confirm_password }),
    },
  );

export const regenerateRecoveryCodes = (current_password: string) =>
  requestJson<{ recovery_codes: string[] }>("/api/v1/auth/recovery/regenerate", {
    method: "POST",
    body: JSON.stringify({ current_password }),
  });

export const fetchSessions = (signal?: AbortSignal) =>
  requestJson<SessionsResponse>("/api/v1/auth/sessions", { signal });

export const revokeSession = (sessionId: string) =>
  requestJson<{ revoked: boolean; session_id: string }>(
    `/api/v1/auth/sessions/${encodeURIComponent(sessionId)}`,
    { method: "DELETE" },
  );

export const revokeAllSessions = (current_password: string) =>
  requestJson<{ authenticated: boolean; revoked_count: number }>(
    "/api/v1/auth/sessions/revoke-all",
    {
      method: "POST",
      body: JSON.stringify({ current_password }),
    },
  );

export async function fetchOpportunities(
  filters: OpportunityFilters,
  signal?: AbortSignal,
): Promise<OpportunitiesResponse> {
  const params = new URLSearchParams();
  if (filters.q.trim()) params.set("q", filters.q.trim());
  if (filters.role.trim()) params.set("role", filters.role.trim());
  if (filters.location.trim()) params.set("location", filters.location.trim());
  if (filters.work_mode) params.set("work_mode", filters.work_mode);
  if (filters.source) params.set("source", filters.source);
  if (filters.status) params.set("status", filters.status);
  if (filters.academic_status) params.set("academic_status", filters.academic_status);
  if (filters.host_type) params.set("host_type", filters.host_type);
  params.set("india_only", String(filters.india_only));
  params.set("sort", filters.sort);
  if (filters.min_score) params.set("min_score", String(filters.min_score));
  if (filters.hide_applied) params.set("hide_applied", "true");

  return requestJson<OpportunitiesResponse>(`/api/v1/opportunities?${params.toString()}`, {
    signal,
  });
}

export async function importManualOpportunity(
  payload: ManualImportPayload,
): Promise<NormalizedOpportunity> {
  return requestJson<NormalizedOpportunity>("/api/v1/opportunities/import", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateOpportunityLifecycle(
  opportunityId: string,
  status: Extract<ListingStatus, "active" | "saved" | "dismissed">,
): Promise<NormalizedOpportunity> {
  return requestJson<NormalizedOpportunity>(
    `/api/v1/opportunities/${encodeURIComponent(opportunityId)}/lifecycle`,
    {
      method: "PATCH",
      body: JSON.stringify({ status }),
    },
  );
}

export async function fetchSources(signal?: AbortSignal): Promise<SourcesResponse> {
  return requestJson<SourcesResponse>("/api/v1/sources", { signal });
}

export async function triggerDiscoveryRun(fullSync = false, onStatus?: (label: string) => void): Promise<DiscoveryRunResult> {
  const { task_id } = await requestJson<{ task_id: string }>("/api/v1/discovery/runs" + (fullSync ? "?full_sync=true" : ""), {
    method: "POST",
    body: JSON.stringify({}),
  });
  for (let i = 0; i < (fullSync ? 330 : 150); i++) {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    const task = await requestJson<{ status: string; summary: DiscoveryRunResult | null }>(
      "/api/v1/tasks/" + encodeURIComponent(task_id),
    );
    if (task.status === "pending") onStatus?.("Full sync queued");
    if (task.status === "running") onStatus?.("Syncing…");
    if (task.status === "completed" && task.summary) return task.summary;
    if (task.status === "failed") throw new Error("Discovery failed. Check the worker logs.");
  }
  throw new Error("Still waiting for the worker. Check Sources for the latest results.");
}

export async function fetchPreferences(signal?: AbortSignal): Promise<Preferences> {
  return requestJson<Preferences>("/api/v1/preferences", { signal });
}

export async function patchPreferences(patch: Partial<Preferences>): Promise<Preferences> {
  return requestJson<Preferences>("/api/v1/preferences", {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export function fetchRolePresets(signal?: AbortSignal) {
  return requestJson<{ presets: Record<string, string[]>; groups: Record<string, string[]> }>(
    "/api/v1/discovery/role-presets",
    { signal },
  );
}

export const fetchResumes = (signal?: AbortSignal) =>
  requestJson<ResumeItem[]>("/api/v1/resumes", { signal });

export const uploadResume = (formData: FormData) =>
  requestJson<ResumeItem>("/api/v1/resumes", { method: "POST", body: formData });

export const deleteResume = (id: string) =>
  requestJson(`/api/v1/resumes/${encodeURIComponent(id)}`, { method: "DELETE" });

export const rankResumesForOpportunity = (opportunityId: string, signal?: AbortSignal) =>
  requestJson<MatchReport[]>(
    `/api/v1/opportunities/${encodeURIComponent(opportunityId)}/resume-ranking`, { signal },
  );

export async function runResumeMatch(
  opportunityId: string,
  resumeId: string,
  ai: boolean,
  provider: string | null,
  embeddingModel?: string,
): Promise<MatchReport> {
  const job = await requestJson<{ task_id: string }>(
    `/api/v1/opportunities/${encodeURIComponent(opportunityId)}/match`,
    {
      method: "POST",
      body: JSON.stringify({ resume_id: resumeId, ai, provider, embedding_model: embeddingModel }),
    },
  );
  for (let i = 0; i < 120; i++) {
    await new Promise((resolve) => setTimeout(resolve, 1000));
    const data = await requestJson<{ status: string; summary: MatchReport }>(
      `/api/v1/tasks/${encodeURIComponent(job.task_id)}`,
    );
    if (data.status === "completed") return data.summary;
    if (data.status === "failed") throw new Error("Match failed. Check the worker.");
  }
  throw new Error("Still waiting for the worker. Try again later.");
}

export const fetchMaterials = (opportunityId: string, resumeId: string) =>
  requestJson<MaterialPreview>(
    `/api/v1/opportunities/${encodeURIComponent(opportunityId)}/materials/${encodeURIComponent(resumeId)}`,
  );

export const fetchApplications = (signal?: AbortSignal) =>
  requestJson<BackendApplicationRow[]>("/api/v1/applications", { signal });

export const createOrUpdateDraft = (body: Record<string, unknown>) =>
  requestJson<BackendApplicationRow>("/api/v1/applications", {
    method: "POST",
    body: JSON.stringify(body),
  });

export const fetchApplicationHistory = (id: string, signal?: AbortSignal) =>
  requestJson<ApplicationEventRow[]>(
    `/api/v1/applications/${encodeURIComponent(id)}/history`,
    { signal },
  );

export const approveApplication = (id: string, revision: number, payloadHash: string) =>
  requestJson<BackendApplicationRow>(
    `/api/v1/applications/${encodeURIComponent(id)}/approve`,
    {
      method: "POST",
      body: JSON.stringify({ revision, payload_hash: payloadHash }),
    },
  );

export const confirmApplication = (
  id: string,
  revision: number,
  outcome: string,
  note: string,
  payloadHash?: string | null,
) =>
  requestJson<BackendApplicationRow>(
    `/api/v1/applications/${encodeURIComponent(id)}/confirm`,
    {
      method: "POST",
      body: JSON.stringify({ revision, outcome, note, payload_hash: payloadHash }),
    },
  );

export const updateApplication = (id: string, body: Record<string, unknown>) =>
  requestJson<BackendApplicationRow>(
    `/api/v1/applications/${encodeURIComponent(id)}`,
    {
      method: "PATCH",
      body: JSON.stringify(body),
    },
  );

export const fetchAnalytics = (signal?: AbortSignal) =>
  requestJson<AnalyticsSummaryResponse>("/api/v1/analytics", { signal });

export const fetchNotifications = (signal?: AbortSignal) =>
  requestJson<NotificationsResponse>("/api/v1/notifications", { signal });

export const connectGmail = () =>
  requestJson<{ url: string }>("/api/v1/gmail/connect", { method: "POST" });

export const finishGmail = (state: string, code: string) =>
  requestJson<{ connected: boolean }>("/api/v1/gmail/finish", {
    method: "POST",
    body: JSON.stringify({ state, code }),
  });

export const disconnectGmail = () =>
  requestJson<{ connected: boolean }>("/api/v1/gmail/disconnect", { method: "POST" });

export type { AnalyticsGroup };
