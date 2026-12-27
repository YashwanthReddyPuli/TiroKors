import type { NormalizedOpportunity } from "./types";

export function formatIstTimestamp(iso: string | null | undefined): string {
  if (!iso) return "Unknown";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "Unknown";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatRelativeDate(iso: string | null | undefined): string {
  if (!iso) return "Date unknown";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "Date unknown";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
  }).format(date);
}

export function formatStipend(opp: NormalizedOpportunity): string {
  const { stipend_min, stipend_max, currency, stipend_period } = opp;
  if (stipend_min == null && stipend_max == null) {
    return "Stipend undisclosed";
  }
  const curr = currency || "INR";
  const fmt = (n: number) =>
    curr === "INR" ? `₹${n.toLocaleString("en-IN")}` : `${curr} ${n.toLocaleString("en-US")}`;
  const range =
    stipend_min != null && stipend_max != null && stipend_min !== stipend_max
      ? `${fmt(stipend_min)} – ${fmt(stipend_max)}`
      : fmt(stipend_min ?? stipend_max ?? 0);
  const period = stipend_period ? ` / ${stipend_period}` : "";
  return `${range}${period}`;
}

export function isSafeHttpUrl(url: string | null | undefined): url is string {
  if (!url) return false;
  try {
    const parsed = new URL(url);
    return !parsed.username && !parsed.password && parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function splitCommaList(value: string): string[] {
  return value
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function joinCommaList(items: string[] | undefined): string {
  return (items ?? []).join(", ");
}
