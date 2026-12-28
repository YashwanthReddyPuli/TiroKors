import { FormEvent, KeyboardEvent, useEffect, useState } from "react";
import { Check, Copy, Download, Eye, EyeOff, KeyRound } from "lucide-react";
import { BrandMark } from "../components/ui/BrandMark";
import {
  acknowledgeSetup,
  login,
  redeemRecoveryCode,
  setupOwner,
  type SessionStatus,
} from "../api";

interface LoginViewProps {
  sessionStatus: SessionStatus | null;
  onSuccess: () => void;
}

type AuthMode = "login" | "setup" | "setup_codes" | "recover";

export function LoginView({ sessionStatus, onSuccess }: LoginViewProps) {
  const resuming = Boolean(sessionStatus?.setup_pending_ack);
  const initialMode: AuthMode = sessionStatus?.setup_required ? "setup" : "login";
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [capsLock, setCapsLock] = useState(false);
  const [rememberDevice, setRememberDevice] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Setup step 2 state (shown once)
  const [ackToken, setAckToken] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState<string[]>([]);
  const [codesAcked, setCodesAcked] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (mode !== "setup_codes" && mode !== "recover") {
      setMode(sessionStatus?.setup_required ? "setup" : "login");
    }
  }, [sessionStatus?.setup_required]);

  const handleKeyEvent = (event: KeyboardEvent<HTMLInputElement>) => {
    setCapsLock(event.getModifierState("CapsLock"));
  };

  async function handleLoginSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const password = String(new FormData(form).get("password") ?? "");
    setBusy(true);
    setError("");
    try {
      await login(password, rememberDevice);
      form.reset();
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleSetupSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const bootstrapSecret = String(data.get("bootstrap_secret") ?? "").trim();
    const password = String(data.get("password") ?? "");
    const confirmPassword = String(data.get("confirm_password") ?? "");

    if (password.length < 12) {
      setError("Password must be at least 12 characters long.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setBusy(true);
    setError("");
    try {
      const res = await setupOwner(bootstrapSecret, password, confirmPassword);
      setAckToken(res.ack_token);
      setRecoveryCodes(res.recovery_codes);
      setCodesAcked(false);
      setMode("setup_codes");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Setup failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleAcknowledgeSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!codesAcked) {
      setError("Confirm that you have saved your recovery codes.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await acknowledgeSetup(ackToken, true, rememberDevice);
      setRecoveryCodes([]);
      setAckToken("");
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete setup");
    } finally {
      setBusy(false);
    }
  }

  async function handleRecoverSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const recoveryCode = String(data.get("recovery_code") ?? "").trim();
    const newPassword = String(data.get("new_password") ?? "");
    const confirmPassword = String(data.get("confirm_password") ?? "");
    if (newPassword.length < 12) {
      setError("New password must be at least 12 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await redeemRecoveryCode(recoveryCode, newPassword, confirmPassword);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Recovery failed");
    } finally {
      setBusy(false);
    }
  }

  async function copyCodes() {
    try {
      await navigator.clipboard.writeText(recoveryCodes.join("\n"));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Could not copy automatically. Please copy the codes manually.");
    }
  }

  function downloadCodes() {
    const blob = new Blob(
      [
        "TiroKors Single-Use Recovery Codes\nKeep offline in a secure password manager.\n\n",
        recoveryCodes.join("\n"),
        "\n",
      ],
      { type: "text/plain;charset=utf-8" },
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "tirokors-recovery-codes.txt";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main className="login-shell">
      {mode === "login" && (
        <form className="login-card" onSubmit={handleLoginSubmit}>
          <div className="login-brand">
            <BrandMark size={30} />
            <span>TiroKors</span>
          </div>

          <div>
            <h1 className="login-title">Sign in to TiroKors</h1>
            <p className="login-subtitle">Enter your owner password to unlock your workspace.</p>
          </div>

          <div className="field">
            <label className="field-label" htmlFor="login-password">
              Password
            </label>
            <div className="token-input-wrap">
              <input
                id="login-password"
                name="password"
                type={showPassword ? "text" : "password"}
                className="input"
                required
                minLength={1}
                maxLength={128}
                autoComplete="current-password"
                spellCheck={false}
                autoFocus
                onKeyDown={handleKeyEvent}
                onKeyUp={handleKeyEvent}
              />
              <button
                type="button"
                className="token-toggle"
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                onClick={() => setShowPassword((v) => !v)}
              >
                {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
            {capsLock && (
              <div className="field-hint" role="status">
                Caps Lock is on.
              </div>
            )}
          </div>

          <label className="auth-checkbox-row">
            <input
              type="checkbox"
              checked={rememberDevice}
              onChange={(e) => setRememberDevice(e.target.checked)}
            />
            <span>Remember this device for 30 days</span>
          </label>

          {error && (
            <div className="inline-alert err" role="alert">
              {error}
            </div>
          )}

          <button type="submit" className="btn btn-primary btn-lg" disabled={busy}>
            {busy ? "Signing in..." : "Sign in"}
          </button>

          <button
            type="button"
            className="auth-link-btn"
            onClick={() => {
              setError("");
              setMode("recover");
            }}
          >
            <KeyRound size={14} />
            <span>Use a recovery code</span>
          </button>
        </form>
      )}

      {mode === "setup" && (
        <form className="login-card" onSubmit={handleSetupSubmit}>
          <div className="login-brand">
            <BrandMark size={30} />
            <span>TiroKors</span>
          </div>

          <div>
            <h1 className="login-title">
              {sessionStatus?.migration_from_token ? "Migrate to password login" : "Set up owner password"}
            </h1>
            <p className="login-subtitle">
              {sessionStatus?.migration_from_token
                ? "Verify your existing OWNER_TOKEN once to set your workspace password."
                : "Verify your server bootstrap secret to initialize your workspace."}
            </p>
          </div>

          {sessionStatus?.setup_pending_ack && (
            <div className="inline-alert warn" role="status">
              Enter the same setup secret and password you used earlier. Continuing replaces
              all unconfirmed recovery codes.
            </div>
          )}

          <div className="field">
            <label className="field-label" htmlFor="bootstrap-secret">
              {sessionStatus?.migration_from_token ? "Existing OWNER_TOKEN" : "Setup secret"}
            </label>
            <input
              id="bootstrap-secret"
              name="bootstrap_secret"
              type="password"
              className="input"
              required
              autoComplete="off"
              spellCheck={false}
              autoFocus
            />
          </div>

          <div className="field">
            <label className="field-label" htmlFor="setup-password">
              {resuming ? "Password chosen during setup" : "New password"}
            </label>
            <div className="token-input-wrap">
              <input
                id="setup-password"
                name="password"
                type={showPassword ? "text" : "password"}
                className="input"
                required
                minLength={12}
                maxLength={128}
                autoComplete="new-password"
                onKeyDown={handleKeyEvent}
                onKeyUp={handleKeyEvent}
              />
              <button
                type="button"
                className="token-toggle"
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                onClick={() => setShowPassword((v) => !v)}
              >
                {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
            <span className="field-hint">Use at least 12 characters (passphrases up to 128 chars supported).</span>
          </div>

          <div className="field">
            <label className="field-label" htmlFor="setup-confirm">
              Confirm password
            </label>
            <div className="token-input-wrap">
              <input
                id="setup-confirm"
                name="confirm_password"
                type={showConfirm ? "text" : "password"}
                className="input"
                required
                minLength={12}
                maxLength={128}
                autoComplete="new-password"
              />
              <button
                type="button"
                className="token-toggle"
                aria-label={showConfirm ? "Hide confirmation" : "Show confirmation"}
                aria-pressed={showConfirm}
                onClick={() => setShowConfirm((v) => !v)}
              >
                {showConfirm ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
            {capsLock && (
              <div className="field-hint" role="status">
                Caps Lock is on.
              </div>
            )}
          </div>

          {error && (
            <div className="inline-alert err" role="alert">
              {error}
            </div>
          )}

          <button type="submit" className="btn btn-primary btn-lg" disabled={busy}>
            {busy ? "Preparing codes…" : resuming ? "Replace unconfirmed codes" : "Create password & recovery codes"}
          </button>
        </form>
      )}

      {mode === "setup_codes" && (
        <form className="login-card" onSubmit={handleAcknowledgeSubmit}>
          <div className="login-brand">
            <BrandMark size={30} />
            <span>TiroKors</span>
          </div>

          <div>
            <h1 className="login-title">Save recovery codes</h1>
            <p className="login-subtitle">
              Each single-use code resets your password if needed. Shown once only.
            </p>
          </div>

          <div className="recovery-code-grid" aria-label="Single-use recovery codes">
            {recoveryCodes.map((code) => (
              <code key={code} className="recovery-code-item">
                {code}
              </code>
            ))}
          </div>

          <div className="recovery-actions">
            <button type="button" className="btn btn-secondary" onClick={() => void copyCodes()}>
              {copied ? <Check size={14} /> : <Copy size={14} />}
              <span>{copied ? "Copied" : "Copy codes"}</span>
            </button>
            <button type="button" className="btn btn-secondary" onClick={downloadCodes}>
              <Download size={14} />
              <span>Download .txt</span>
            </button>
          </div>

          <label className="auth-checkbox-row">
            <input
              type="checkbox"
              checked={codesAcked}
              onChange={(e) => setCodesAcked(e.target.checked)}
            />
            <span>I have stored these recovery codes securely</span>
          </label>

          <label className="auth-checkbox-row">
            <input
              type="checkbox"
              checked={rememberDevice}
              onChange={(e) => setRememberDevice(e.target.checked)}
            />
            <span>Remember this device for 30 days</span>
          </label>

          {error && (
            <div className="inline-alert err" role="alert">
              {error}
            </div>
          )}

          <button type="submit" className="btn btn-primary btn-lg" disabled={busy || !codesAcked}>
            {busy ? "Finishing setup..." : "Complete setup"}
          </button>
        </form>
      )}

      {mode === "recover" && (
        <form className="login-card" onSubmit={handleRecoverSubmit}>
          <div className="login-brand">
            <BrandMark size={30} />
            <span>TiroKors</span>
          </div>

          <div>
            <h1 className="login-title">Recover workspace access</h1>
            <p className="login-subtitle">Enter one unused recovery code and set a new password.</p>
          </div>

          <div className="field">
            <label className="field-label" htmlFor="recovery-code">
              Recovery code
            </label>
            <input
              id="recovery-code"
              name="recovery_code"
              type="text"
              className="input mono"
              placeholder="XXXX-XXXX-XXXX"
              required
              autoComplete="one-time-code"
              autoFocus
            />
          </div>

          <div className="field">
            <label className="field-label" htmlFor="recover-password">
              New password
            </label>
            <div className="token-input-wrap">
              <input
                id="recover-password"
                name="new_password"
                type={showPassword ? "text" : "password"}
                className="input"
                required
                minLength={12}
                maxLength={128}
                autoComplete="new-password"
                onKeyDown={handleKeyEvent}
                onKeyUp={handleKeyEvent}
              />
              <button
                type="button"
                className="token-toggle"
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                onClick={() => setShowPassword((v) => !v)}
              >
                {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
          </div>

          <div className="field">
            <label className="field-label" htmlFor="recover-confirm">
              Confirm new password
            </label>
            <input
              id="recover-confirm"
              name="confirm_password"
              type={showPassword ? "text" : "password"}
              className="input"
              required
              minLength={12}
              maxLength={128}
              autoComplete="new-password"
            />
            {capsLock && (
              <div className="field-hint" role="status">
                Caps Lock is on.
              </div>
            )}
          </div>

          {error && (
            <div className="inline-alert err" role="alert">
              {error}
            </div>
          )}

          <button type="submit" className="btn btn-primary btn-lg" disabled={busy}>
            {busy ? "Resetting password..." : "Reset password"}
          </button>

          <button
            type="button"
            className="auth-link-btn"
            onClick={() => {
              setError("");
              setMode("login");
            }}
          >
            Back to sign in
          </button>
        </form>
      )}
    </main>
  );
}
