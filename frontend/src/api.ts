import type {
  DiscoveryRunResult,
  ListingStatus,
  ManualImportPayload,
  NormalizedOpportunity,
  OpportunitiesResponse,
  OpportunityFilters,
  Preferences,
  SourcesResponse,
} from "./types";

export async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    cache: "no-store",
    ...init,
    headers: {
      ...(init?.body && !(init.body instanceof FormData) ? { "Content-Type": "application/json" } : {}),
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
  params.set("india_only", String(filters.india_only));
  params.set("sort", filters.sort);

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

export async function triggerDiscoveryRun(): Promise<DiscoveryRunResult> {
  const { task_id } = await requestJson<{task_id:string}>("/api/v1/discovery/runs", {
    method: "POST",
    body: JSON.stringify({}),
  });
  for (let i=0; i<150; i++) {
    await new Promise(resolve => setTimeout(resolve, 2000));
    const task = await requestJson<{status:string; summary:DiscoveryRunResult | null}>(
      "/api/v1/tasks/" + encodeURIComponent(task_id)
    );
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

export const session = (signal:AbortSignal) => requestJson("/api/v1/auth/session", {signal});
export const login = (token:string) => requestJson("/api/v1/auth/login", {
  method:"POST", headers:{ Authorization:"Bearer "+token },
});
export const logout = () => requestJson("/api/v1/auth/logout", {method:"POST"});

export function fetchRolePresets(signal?: AbortSignal) {
  return requestJson<{ presets: Record<string, string[]>; groups: Record<string, string[]> }>("/api/v1/discovery/role-presets", { signal });
}
