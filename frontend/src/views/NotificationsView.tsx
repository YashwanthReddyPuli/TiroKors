import { useMemo, useState } from "react";
import { Bell, RefreshCw } from "lucide-react";
import { EmptyState } from "../components/ui/EmptyState";
import { PageSkeleton } from "../components/ui/Skeleton";
import type { NotificationItem, NotificationsResponse } from "../types";
import { formatIstDateTime } from "../workspace";

interface NotificationsViewProps {
  notifications: NotificationsResponse | null;
  error: string;
  onRefresh: () => void;
}

type CategoryFilter = "all" | "gmail" | "reminders" | "system";

function classifyNotice(message: string): CategoryFilter {
  if (message.startsWith("Gmail ·") || message.includes("Gmail")) return "gmail";
  if (message.includes("Follow-up") || message.includes("Interview")) return "reminders";
  return "system";
}

function istDayBucket(iso: string): "Today" | "Yesterday" | "Earlier" {
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  const now = new Date();
  const today = fmt.format(now);
  const yesterday = fmt.format(new Date(now.getTime() - 86400_000));
  const d = fmt.format(new Date(iso));
  if (d === today) return "Today";
  if (d === yesterday) return "Yesterday";
  return "Earlier";
}

export function NotificationsView({
  notifications,
  error,
  onRefresh,
}: NotificationsViewProps) {
  const [category, setCategory] = useState<CategoryFilter>("all");

  const items = notifications?.items ?? [];
  const filtered = useMemo(() => {
    if (category === "all") return items;
    return items.filter((n) => classifyNotice(n.message) === category);
  }, [items, category]);

  const grouped = useMemo(() => {
    const groups: Record<"Today" | "Yesterday" | "Earlier", NotificationItem[]> = {
      Today: [],
      Yesterday: [],
      Earlier: [],
    };
    for (const item of filtered) {
      groups[istDayBucket(item.at)].push(item);
    }
    return (["Today", "Yesterday", "Earlier"] as const)
      .map((label) => ({ label, rows: groups[label] }))
      .filter((g) => g.rows.length > 0);
  }, [filtered]);

  return (
    <div className="page-wrap">
      <div className="page-header" style={{ alignItems: "center" }}>
        <p className="page-subheading" style={{ marginTop: 0 }}>
          Reminders, Gmail interview signals, and integration updates grouped by IST day.
        </p>
        <button type="button" className="btn btn-secondary" onClick={onRefresh}>
          <RefreshCw size={13} /> Refresh
        </button>
      </div>

      {error && (
        <div className="inline-alert err" role="alert">
          {error}
        </div>
      )}

      <div className="segmented" role="group" aria-label="Filter notifications">
        {(
          [
            ["all", "All"],
            ["gmail", "Gmail signals"],
            ["reminders", "Reminders"],
            ["system", "System"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={`seg-btn ${category === id ? "active" : ""}`}
            aria-pressed={category === id}
            onClick={() => setCategory(id)}
          >
            {label}
          </button>
        ))}
      </div>

      {!notifications && !error ? (
        <PageSkeleton rows={3} />
      ) : grouped.length === 0 ? (
        <div className="list-section">
          <EmptyState
            icon={<Bell size={18} />}
            title="No notifications"
            description="Follow-up reminders, Gmail sync updates, and worker alerts appear here."
          />
        </div>
      ) : (
        grouped.map((group) => (
          <section key={group.label} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <span className="section-label">{group.label}</span>
            <div className="list-section">
              {group.rows.map((item, idx) => {
                const cat = classifyNotice(item.message);
                const deliveryEntries = Object.entries(item.delivery);
                return (
                  <div
                    key={`${item.at}-${idx}`}
                    className="compact-row"
                    style={{ flexDirection: "column", alignItems: "stretch", gap: 6 }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}>
                      <div style={{ fontSize: 13.5, fontWeight: 500 }}>{item.message}</div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
                        <span className={`badge ${cat === "gmail" ? "badge-warn" : ""}`}>
                          {cat === "gmail" ? "Gmail" : cat === "reminders" ? "Reminder" : "System"}
                        </span>
                        <span style={{ fontSize: 12, color: "var(--text-muted)" }} className="tabular">
                          {formatIstDateTime(item.at)} IST
                        </span>
                      </div>
                    </div>
                    {deliveryEntries.length > 0 && (
                      <details style={{ fontSize: 12, color: "var(--text-muted)" }}>
                        <summary style={{ cursor: "pointer" }}>Delivery details</summary>
                        <div style={{ marginTop: 4 }}>
                          {deliveryEntries.map(([ch, st]) => `${ch}: ${st}`).join(" · ")}
                        </div>
                      </details>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        ))
      )}
    </div>
  );
}
