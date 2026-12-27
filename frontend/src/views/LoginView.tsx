import { FormEvent, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { BrandMark } from "../components/ui/BrandMark";
import { login } from "../api";

interface LoginViewProps {
  onSuccess: () => void;
}

export function LoginView({ onSuccess }: LoginViewProps) {
  const [showToken, setShowToken] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const token = String(new FormData(form).get("token") ?? "").trim();
    form.reset();
    setBusy(true);
    setError("");
    try {
      await login(token);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login-shell">
      <form className="login-card" onSubmit={handleSubmit}>
        <div className="login-brand">
          <BrandMark size={30} />
          <span>TiroKors</span>
        </div>

        <div>
          <h1 className="login-title">Open your workspace</h1>
          <p className="login-subtitle">Use the owner token from your local installation.</p>
        </div>

        <div className="field">
          <label className="field-label" htmlFor="token">
            Owner token
          </label>
          <div className="token-input-wrap">
            <input
              id="token"
              name="token"
              type={showToken ? "text" : "password"}
              className="input"
              required
              autoComplete="current-password" spellCheck={false}
              autoFocus
            />
            <button
              type="button"
              className="token-toggle"
              aria-label={showToken ? "Hide input value" : "Reveal input value"}
              aria-pressed={showToken}
              onClick={() => setShowToken((v) => !v)}
            >
              {showToken ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
          </div>
          <details className="token-help"><summary>Where is my token?</summary>Find OWNER_TOKEN in your private .env file. Keep it out of chat and screenshots.</details>
        </div>

        {error && (
          <div className="inline-alert err" role="alert">
            {error}
          </div>
        )}

        <button type="submit" className="btn btn-primary btn-lg" disabled={busy}>
          {busy ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </main>
  );
}
