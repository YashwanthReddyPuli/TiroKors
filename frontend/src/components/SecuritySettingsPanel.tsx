import { FormEvent, KeyboardEvent, useCallback, useEffect, useState } from "react";
import { Check, Copy, Eye, EyeOff, KeyRound, LogOut, RefreshCw, ShieldCheck, Trash2 } from "lucide-react";
import {
  changePassword,
  fetchSessions,
  regenerateRecoveryCodes,
  revokeAllSessions,
  revokeSession,
  type SessionsResponse,
} from "../api";
import { formatIstDateTime } from "../workspace";

interface SecuritySettingsPanelProps {
  onToast: (text: string, tone?: "info" | "success" | "error") => void;
  onSessionRevoked: () => void;
}

export function SecuritySettingsPanel({
  onToast,
  onSessionRevoked,
}: SecuritySettingsPanelProps) {
  const [sessionsData, setSessionsData] = useState<SessionsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Change password form
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);
  const [capsLock, setCapsLock] = useState(false);
  const [changingPassword, setChangingPassword] = useState(false);

  // Reauth + recovery code regeneration
  const [regenPassword, setRegenPassword] = useState("");
  const [regenBusy, setRegenBusy] = useState(false);
  const [freshCodes, setFreshCodes] = useState<string[]>([]);
  const [copiedCodes, setCopiedCodes] = useState(false);

  // Revoke all devices
  const [revokeAllPassword, setRevokeAllPassword] = useState("");
  const [revokeAllBusy, setRevokeAllBusy] = useState(false);
  const [revokingId, setRevokingId] = useState<string | null>(null);

  const loadSessions = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError("");
    try {
      setSessionsData(await fetchSessions(signal));
    } catch (err) {
      if (!(err instanceof DOMException && err.name === "AbortError")) {
        setError(err instanceof Error ? err.message : "Could not load security details.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadSessions(controller.signal);
    return () => controller.abort();
  }, [loadSessions]);

  const handleKey = (e: KeyboardEvent<HTMLInputElement>) => {
    setCapsLock(e.getModifierState("CapsLock"));
  };

  async function handleChangePassword(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (newPassword.length < 12) {
      setError("New password must be at least 12 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New passwords do not match.");
      return;
    }
    setChangingPassword(true);
    try {
      await changePassword(currentPassword, newPassword, confirmPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      onToast("Password updated and other sessions revoked.", "success");
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not change password.");
    } finally {
      setChangingPassword(false);
    }
  }

  async function handleRegenerateCodes() {
    setError("");
    if (!regenPassword) {
      setError("Enter your current password to regenerate recovery codes.");
      return;
    }
    setRegenBusy(true);
    try {
      const res = await regenerateRecoveryCodes(regenPassword);
      setFreshCodes(res.recovery_codes);
      setRegenPassword("");
      onToast("New recovery codes generated. Save them now.", "success");
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not regenerate recovery codes.");
    } finally {
      setRegenBusy(false);
    }
  }

  async function handleRevokeOther(sessionId: string) {
    setError("");
    setRevokingId(sessionId);
    try {
      await revokeSession(sessionId);
      onToast("Session revoked.", "success");
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not revoke session.");
    } finally {
      setRevokingId(null);
    }
  }

  async function handleRevokeAll() {
    setError("");
    if (!revokeAllPassword) {
      setError("Enter your current password to sign out of all devices.");
      return;
    }
    setRevokeAllBusy(true);
    try {
      await revokeAllSessions(revokeAllPassword);
      setRevokeAllPassword("");
      onToast("Signed out of all devices.", "info");
      onSessionRevoked();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sign out all devices.");
    } finally {
      setRevokeAllBusy(false);
    }
  }

  async function copyFreshCodes() {
    try {
      await navigator.clipboard.writeText(freshCodes.join("\n"));
      setCopiedCodes(true);
      window.setTimeout(() => setCopiedCodes(false), 2000);
    } catch {
      setError("Could not copy automatically. Copy codes manually.");
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      {error && (
        <div className="inline-alert err" role="alert">
          {error}
        </div>
      )}

      <section className="surface-panel" aria-label="Account security overview">
        <h3>
          <ShieldCheck size={17} style={{ verticalAlign: "-3px", marginRight: 6 }} />
          Account security
        </h3>
        <div className="grid-2">
          <div className="field">
            <span className="field-label">Last successful login</span>
            <div className="input" style={{ display: "flex", alignItems: "center" }}>
              {sessionsData?.last_login_at
                ? `${formatIstDateTime(sessionsData.last_login_at)} IST`
                : "Current session"}
            </div>
          </div>
          <div className="field">
            <span className="field-label">Unused recovery codes</span>
            <div className="input" style={{ display: "flex", alignItems: "center" }}>
              {loading ? "Loading..." : `${sessionsData?.remaining_recovery_codes ?? 0} remaining`}
            </div>
          </div>
        </div>
      </section>

      <section className="surface-panel" aria-label="Change password">
        <h3>Change password</h3>
        <p className="setting-copy">
          Changing your password rotates your current session and signs out all other devices.
        </p>

        <div className="field">
          <label className="field-label" htmlFor="sec-current-pw">
            Current password
          </label>
          <div className="token-input-wrap">
            <input
              id="sec-current-pw"
              type={showPasswords ? "text" : "password"}
              className="input"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              onKeyDown={handleKey}
              onKeyUp={handleKey}
            />
            <button
              type="button"
              className="token-toggle"
              aria-label={showPasswords ? "Hide passwords" : "Show passwords"}
              aria-pressed={showPasswords}
              onClick={() => setShowPasswords((v) => !v)}
            >
              {showPasswords ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
          </div>
        </div>

        <div className="grid-2">
          <label className="field">
            <span className="field-label">New password</span>
            <input
              type={showPasswords ? "text" : "password"}
              className="input"
              minLength={12}
              maxLength={128}
              autoComplete="new-password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              onKeyDown={handleKey}
              onKeyUp={handleKey}
            />
          </label>
          <label className="field">
            <span className="field-label">Confirm new password</span>
            <input
              type={showPasswords ? "text" : "password"}
              className="input"
              minLength={12}
              maxLength={128}
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
            />
          </label>
        </div>

        {capsLock && (
          <div className="field-hint" role="status">
            Caps Lock is on.
          </div>
        )}

        <div>
          <button
            type="button"
            className="btn btn-primary"
            disabled={changingPassword || !currentPassword || !newPassword || !confirmPassword}
            onClick={(e) => void handleChangePassword(e as unknown as FormEvent)}
          >
            {changingPassword ? "Updating..." : "Update password"}
          </button>
        </div>
      </section>

      <section className="surface-panel" aria-label="Recovery codes">
        <h3>
          <KeyRound size={16} style={{ verticalAlign: "-3px", marginRight: 6 }} />
          Recovery codes
        </h3>
        <p className="setting-copy">
          Regenerating invalidates all previous recovery codes. Confirm your current password first.
        </p>

        <div className="grid-2" style={{ alignItems: "end" }}>
          <label className="field">
            <span className="field-label">Current password</span>
            <input
              type="password"
              className="input"
              autoComplete="current-password"
              value={regenPassword}
              onChange={(e) => setRegenPassword(e.target.value)}
            />
          </label>
          <div>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={regenBusy || !regenPassword}
              onClick={() => void handleRegenerateCodes()}
            >
              <RefreshCw size={14} />
              <span>{regenBusy ? "Generating..." : "Regenerate recovery codes"}</span>
            </button>
          </div>
        </div>

        {freshCodes.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div className="inline-alert ok" role="status">
              New single-use recovery codes (shown once):
            </div>
            <div className="recovery-code-grid">
              {freshCodes.map((code) => (
                <code key={code} className="recovery-code-item">
                  {code}
                </code>
              ))}
            </div>
            <div>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => void copyFreshCodes()}
              >
                {copiedCodes ? <Check size={14} /> : <Copy size={14} />}
                <span>{copiedCodes ? "Copied" : "Copy codes"}</span>
              </button>
            </div>
          </div>
        )}

        <div className="field-hint">
          If you lose both your password and recovery codes, run{" "}
          <code>docker compose exec backend python -m app.core.auth_cli reset-password</code> on the
          host machine.
        </div>
      </section>

      <section className="surface-panel" aria-label="Active sessions">
        <h3>Active sessions</h3>
        <p className="setting-copy">
          Review active browser sessions or sign out of all devices.
        </p>

        <div className="session-list">
          {(sessionsData?.sessions ?? []).map((sess) => (
            <div key={sess.id} className="session-row">
              <div className="session-row-meta">
                <div className="session-row-title">
                  <span>{sess.device}</span>
                  {sess.is_current && <span className="pill ok">Current session</span>}
                  <span className="pill">{sess.remember_device ? "30d device" : "12h session"}</span>
                </div>
                <div className="session-row-sub">
                  Last active {sess.last_seen_at ? `${formatIstDateTime(sess.last_seen_at)} IST` : "recently"} · Expires{" "}
                  {formatIstDateTime(sess.expires_at)} IST
                </div>
              </div>
              {!sess.is_current && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={revokingId === sess.id}
                  onClick={() => void handleRevokeOther(sess.id)}
                >
                  <Trash2 size={14} />
                  <span>{revokingId === sess.id ? "Revoking..." : "Revoke"}</span>
                </button>
              )}
            </div>
          ))}
        </div>

        <div className="grid-2" style={{ alignItems: "end", paddingTop: 6 }}>
          <label className="field">
            <span className="field-label">Confirm password to sign out all devices</span>
            <input
              type="password"
              className="input"
              autoComplete="current-password"
              value={revokeAllPassword}
              onChange={(e) => setRevokeAllPassword(e.target.value)}
            />
          </label>
          <div>
            <button
              type="button"
              className="btn btn-danger"
              disabled={revokeAllBusy || !revokeAllPassword}
              onClick={() => void handleRevokeAll()}
            >
              <LogOut size={14} />
              <span>{revokeAllBusy ? "Signing out..." : "Sign out of all devices"}</span>
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
