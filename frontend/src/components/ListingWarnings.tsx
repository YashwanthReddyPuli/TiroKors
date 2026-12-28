import { ShieldAlert } from "lucide-react";

export function ListingWarnings({ items }: { items?: string[] }) {
  if (!items?.length) return null;
  return (
    <aside className="inline-alert warn" aria-label="Listing warnings">
      <div style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
        <ShieldAlert size={16} style={{ marginTop: 2, flexShrink: 0 }} />
        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
          <strong style={{ fontSize: 13, fontWeight: 600 }}>Check before applying</strong>
          <ul style={{ paddingLeft: 18, display: "flex", flexDirection: "column", gap: 2 }}>
            {items.map((item) => (
              <li key={item} style={{ fontSize: 12.5 }}>
                {item}
              </li>
            ))}
          </ul>
          <span style={{ fontSize: 11.5, opacity: 0.85 }}>
            Automated screening can miss risks or flag legitimate listings.
          </span>
        </div>
      </div>
    </aside>
  );
}
