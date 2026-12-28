import "./workspace.css";

export interface ProviderConnectionStatus {
  provider: "ollama" | "gemini" | "groq" | "openai";
  configured: boolean;
  status: "connected" | "unconfigured" | "error";
  model: string;
}

export interface IntegrationConnectionStatus {
  id: "gmail" | "telegram" | "smtp";
  label: string;
  configured: boolean;
  enabled: boolean;
  scopeNote: string;
}

export interface SourceHealthSummary {
  verifiedCount: number;
  unverifiedCount: number;
  unsupportedCount: number;
  degradedCount: number;
}

export interface NotificationSettingsView {
  telegramEnabled: boolean;
  emailEnabled: boolean;
  inAppEnabled: boolean;
  quietHoursIst: string;
}

export interface SettingsPanelProps {
  providers: ProviderConnectionStatus[];
  integrations: IntegrationConnectionStatus[];
  sourceHealth: SourceHealthSummary;
  notifications: NotificationSettingsView;
  onToggleNotification?: (channel: "telegram" | "email" | "inApp", enabled: boolean) => void;
}

export function SettingsPanel({
  providers,
  integrations,
  sourceHealth,
  notifications,
  onToggleNotification,
}: SettingsPanelProps) {
  return (
    <section className="tk-ws-section" aria-label="Workspace settings and privacy">
      <header className="tk-ws-header">
        <div>
          <h2 className="tk-ws-title">Integrations, AI Providers &amp; Privacy</h2>
          <p className="tk-ws-subtitle">
            Secrets are stored server-side only and never exposed to the browser.
          </p>
        </div>
      </header>

      <div className="tk-ws-two-col-even">
        <div className="tk-ws-card">
          <div className="tk-ws-card-label">AI providers</div>
          <table className="tk-ws-table">
            <thead>
              <tr>
                <th scope="col">Provider</th>
                <th scope="col">Model</th>
                <th scope="col">State</th>
              </tr>
            </thead>
            <tbody>
              {providers.map((p) => (
                <tr key={p.provider}>
                  <td>{p.provider}</td>
                  <td>{p.model || "Default"}</td>
                  <td>
                    <span className={p.status === "connected" ? "tk-ws-chip-ok" : "tk-ws-chip-warn"}>
                      {p.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="tk-ws-card">
          <div className="tk-ws-card-label">Source health overview</div>
          <div className="tk-ws-kv">
            <span>Verified boards:</span>
            <strong>{sourceHealth.verifiedCount}</strong>
          </div>
          <div className="tk-ws-kv">
            <span>Unverified boards:</span>
            <span>{sourceHealth.unverifiedCount}</span>
          </div>
          <div className="tk-ws-kv">
            <span>Unsupported (manual only):</span>
            <span>{sourceHealth.unsupportedCount}</span>
          </div>
          <div className="tk-ws-kv">
            <span>Degraded:</span>
            <span>{sourceHealth.degradedCount}</span>
          </div>
        </div>
      </div>

      <div className="tk-ws-two-col-even">
        <div className="tk-ws-card">
          <div className="tk-ws-card-label">External integrations</div>
          {integrations.map((item) => (
            <div key={item.id} className="tk-ws-row-between">
              <div>
                <strong>{item.label}</strong>
                <div className="tk-ws-muted tk-ws-small">{item.scopeNote}</div>
              </div>
              <span className={item.configured ? "tk-ws-chip-ok" : "tk-ws-chip-warn"}>
                {item.configured ? (item.enabled ? "Connected" : "Disabled") : "Not configured"}
              </span>
            </div>
          ))}
        </div>

        <div className="tk-ws-card">
          <div className="tk-ws-card-label">Notification preferences (IST)</div>
          <label className="tk-ws-checkbox">
            <input
              type="checkbox"
              checked={notifications.inAppEnabled}
              onChange={(e) => onToggleNotification?.("inApp", e.target.checked)}
            />
            <span>In-app dashboard notifications</span>
          </label>
          <label className="tk-ws-checkbox">
            <input
              type="checkbox"
              checked={notifications.telegramEnabled}
              onChange={(e) => onToggleNotification?.("telegram", e.target.checked)}
            />
            <span>Telegram alerts (disabled by default)</span>
          </label>
          <label className="tk-ws-checkbox">
            <input
              type="checkbox"
              checked={notifications.emailEnabled}
              onChange={(e) => onToggleNotification?.("email", e.target.checked)}
            />
            <span>Owner SMTP email alerts (disabled by default)</span>
          </label>
          <div className="tk-ws-muted tk-ws-small">
            Quiet hours (Asia/Kolkata): {notifications.quietHoursIst}
          </div>
        </div>
      </div>

      <div className="tk-ws-card" role="region" aria-label="Privacy guarantees">
        <div className="tk-ws-card-label">Privacy &amp; control guarantees</div>
        <ul className="tk-ws-bullets">
          <li>API keys and OAuth tokens are never stored in browser localStorage or frontend bundles.</li>
          <li>Gmail integration uses read-only scope only; inbound emails are treated as untrusted data.</li>
          <li>Every application requires explicit one-time payload approval before manual submission.</li>
        </ul>
      </div>
    </section>
  );
}
