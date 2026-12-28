import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";

export interface ToastMessage {
  id: string;
  tone: "info" | "success" | "error";
  text: string;
}

export function ToastHost({
  toasts,
  onDismiss,
}: {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}) {
  if (toasts.length === 0) return null;
  return (
    <div className="toast-stack" role="region" aria-label="Notifications">
      {toasts.map((t) => (
        <div key={t.id} className="toast" role="status" aria-live="polite">
          <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
            {t.tone === "success" ? (
              <CheckCircle2 size={15} style={{ color: "var(--ok-fg)", flexShrink: 0 }} />
            ) : t.tone === "error" ? (
              <AlertCircle size={15} style={{ color: "var(--err-fg)", flexShrink: 0 }} />
            ) : (
              <Info size={15} style={{ color: "var(--accent)", flexShrink: 0 }} />
            )}
            <span style={{ lineHeight: 1.35 }}>{t.text}</span>
          </div>
          <button
            type="button"
            className="icon-btn sm"
            aria-label="Dismiss notification"
            onClick={() => onDismiss(t.id)}
          >
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}
