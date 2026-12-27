/** Asia/Kolkata formatting, INR stipend formatting, and safe URL validation. */

export function formatIstDateTime(iso: string | null | undefined): string {
  if (!iso) return "Not scheduled";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "Invalid date";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatIstDate(iso: string | null | undefined): string {
  if (!iso) return "Unknown";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "Invalid date";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function formatInrStipend(
  min: number | null | undefined,
  max: number | null | undefined,
  currency?: string | null,
  period?: string | null,
): string {
  if (min == null && max == null) {
    return "Stipend undisclosed";
  }
  const curr = currency || "INR";
  const fmt = (value: number) =>
    curr === "INR" ? `₹${value.toLocaleString("en-IN")}` : `${curr} ${value.toLocaleString("en-US")}`;
  const range =
    min != null && max != null && min !== max
      ? `${fmt(min)} – ${fmt(max)}`
      : fmt(min ?? max ?? 0);
  return period ? `${range} / ${period}` : range;
}

export function isSafeHttpUrl(url: string | null | undefined): url is string {
  if (!url) return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}
