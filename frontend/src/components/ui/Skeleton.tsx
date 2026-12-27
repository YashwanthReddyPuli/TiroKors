export function ListSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div style={{ padding: 16, display: "flex", flexDirection: "column", gap: 18 }} role="status" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
          <div className="skeleton-line" style={{ width: 32, height: 32, borderRadius: 7, flexShrink: 0 }} />
          <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 7 }}>
            <div className="skeleton-line" style={{ width: `${62 + (i % 3) * 10}%`, height: 13 }} />
            <div className="skeleton-line" style={{ width: `${40 + (i % 2) * 14}%`, height: 11 }} />
          </div>
        </div>
      ))}
    </div>
  );
}

export function PageSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }} role="status" aria-label="Loading content">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          style={{
            padding: 16,
            border: "1px solid var(--border)",
            borderRadius: "var(--r-md)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
          }}
        >
          <div className="skeleton-line" style={{ width: "35%", height: 13 }} />
          <div className="skeleton-line" style={{ width: "70%", height: 11 }} />
        </div>
      ))}
    </div>
  );
}
