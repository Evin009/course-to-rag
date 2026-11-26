import { useState } from "react";
import { api } from "../api";
import { AlertIcon, Spinner } from "./Icons";

/** Shown when the cloud app is protected by a shared password and this browser isn't signed in. */
export function LoginScreen() {
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!password || busy) return;
    setBusy(true);
    setError(null);
    try {
      await api.login(password);
      location.reload();
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <div className="overlay login-overlay">
      <form className="dialog login" onSubmit={submit} aria-labelledby="login-title">
        <h2 id="login-title">Course to PDF</h2>
        <p className="dialog-lead">This test app is password protected. Enter the password you were given.</p>
        <label className="field">
          <span className="field-label">Password</span>
          <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            autoFocus autoComplete="current-password" maxLength={200} />
        </label>
        {error && <div className="banner banner-error"><AlertIcon size={16} /><div>{error}</div></div>}
        <div className="dialog-actions">
          <button type="submit" className="btn btn-primary" disabled={!password || busy}>
            {busy && <Spinner size={14} />} Sign in
          </button>
        </div>
      </form>
    </div>
  );
}
