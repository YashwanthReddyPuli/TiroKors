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

export function formatIstDateOnly(iso: string | null | undefined): string {
  if (!iso) return "Unknown";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "Unknown";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function formatIstShortDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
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

export function formatCompactStipend(opp: NormalizedOpportunity): string | null {
  const { stipend_min, stipend_max, currency } = opp;
  const period = opp.stipend_period;
  const suffix = period === "month" ? "/mo" : period === "year" ? "/yr" : period ? " / " + period : "";
  if (stipend_min == null && stipend_max == null) return null;
  const curr = currency || "INR";
  const fmt = (n: number) => {
    if (curr === "INR" && n >= 1000 && n % 1000 === 0) return `₹${n / 1000}k`;
    return curr === "INR" ? `₹${n.toLocaleString("en-IN")}` : `${curr} ${n.toLocaleString("en-US")}`;
  };
  if (stipend_min != null && stipend_max != null && stipend_min !== stipend_max) {
    return `${fmt(stipend_min)}–${fmt(stipend_max)}${suffix}`;
  }
  return `${fmt(stipend_min ?? stipend_max ?? 0)}${suffix}`;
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

export function getCompanyInitials(company: string): string {
  const clean = company.trim();
  if (!clean) return "TK";
  const parts = clean.split(/[\s\-_&·]+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return clean.slice(0, 2).toUpperCase();
}

export function toIstDatetimeLocalValue(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const parts = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).formatToParts(d);
  const map: Record<string, string> = {};
  for (const p of parts) map[p.type] = p.value;
  return `${map.year}-${map.month}-${map.day}T${map.hour}:${map.minute}`;
}

export function parseStructuredDescription(description: string | null | undefined): {
  overview: string[];
  responsibilities: string[];
  requirements: string[];
  other: string[];
} {
  if (!description?.trim()) {
    return { overview: [], responsibilities: [], requirements: [], other: [] };
  }
  const lines = description
    .replace(/\r\n/g, "\n")
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);

  const overview: string[] = [];
  const responsibilities: string[] = [];
  const requirements: string[] = [];
  const other: string[] = [];
  let bucket: "overview" | "responsibilities" | "requirements" | "other" = "overview";

  for (const line of lines) {
    const clean = line.replace(/^[•\-*]\s*/, "");
    const lower = clean.toLowerCase();
    if (/^(what you['’]?ll do|responsibilities|your role|about the role|key responsibilities)\b/.test(lower) && clean.length < 60) {
      bucket = "responsibilities";
      continue;
    }
    if (/^(requirements|qualifications|what we['’]?re looking for|who you are|must have|required skills|minimum qualifications)\b/.test(lower) && clean.length < 60) {
      bucket = "requirements";
      continue;
    }
    if (/^(nice to have|preferred|benefits|perks|about us|company overview)\b/.test(lower) && clean.length < 60) {
      bucket = bucket === "overview" ? "overview" : "other";
      continue;
    }
    if (bucket === "responsibilities") responsibilities.push(clean);
    else if (bucket === "requirements") requirements.push(clean);
    else if (bucket === "other") other.push(clean);
    else overview.push(clean);
  }
  return { overview, responsibilities, requirements, other };
}
