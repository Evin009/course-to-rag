import { useState } from "react";
import { api } from "../api";
import { AlertIcon, Spinner } from "./Icons";

/**
 * Test login for the cloud app: a name (keeps each tester's projects apart) plus the shared password.
 * Test scaffolding only: inside AICC, AICC's own login replaces this screen.
 */
export function LoginScreen() {
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !password || busy) return;
    setBusy(true);
    setError(null);
    try {
      await api.login(name, password);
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
        <p className="dialog-lead">Enter your name and the password you were given. Your name keeps your projects
          separate from other testers'; use the same name next time to see them again.</p>
        <label className="field">
          <span className="field-label">Your name</span>
          <input className="input" value={name} onChange={(e) => setName(e.target.value)}
            autoFocus autoComplete="username" maxLength={40} placeholder="e.g. Dr Smith" />
        </label>
        <label className="field">
          <span className="field-label">Password</span>
          <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password" maxLength={200} />
        </label>
        {error && <div className="banner banner-error"><AlertIcon size={16} /><div>{error}</div></div>}
        <div className="dialog-actions">
          <button type="submit" className="btn btn-primary" disabled={!name.trim() || !password || busy}>
            {busy && <Spinner size={14} />} Sign in
          </button>
        </div>
      </form>
    </div>
  );
}
