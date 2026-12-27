import "./workspace.css";

export interface WorkspaceSkeletonProps {
  rows?: number;
  label?: string;
}

export function WorkspaceSkeleton({
  rows = 4,
  label = "Loading workspace content",
}: WorkspaceSkeletonProps) {
  return (
    <div className="tk-ws-skeleton-wrap" role="status" aria-busy="true" aria-label={label}>
      <span className="tk-ws-sr-only">{label}</span>
      {Array.from({ length: rows }).map((_, idx) => (
        <div key={idx} className="tk-ws-skeleton-card" aria-hidden="true">
          <div className="tk-ws-skeleton-line tk-ws-skeleton-wide" />
          <div className="tk-ws-skeleton-line tk-ws-skeleton-mid" />
        </div>
      ))}
    </div>
  );
}
