import type { WorkspaceDataState } from "./types";

export interface WorkspaceStateBannerProps {
  state: Exclude<WorkspaceDataState, "ready">;
  title: string;
  description: string;
  onRetry?: () => void;
}

export function WorkspaceStateBanner({
  state,
  title,
  description,
  onRetry,
}: WorkspaceStateBannerProps) {
  const role = state === "error" ? "alert" : "status";
  return (
    <div className={`tk-ws-state tk-ws-state-${state}`} role={role} aria-live="polite">
      <div className="tk-ws-state-title">{title}</div>
      <p className="tk-ws-state-desc">{description}</p>
      {onRetry && (state === "error" || state === "unavailable") && (
        <button type="button" className="tk-ws-btn tk-ws-btn-secondary" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}
