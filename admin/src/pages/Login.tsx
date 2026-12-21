import { FormEvent, useState } from "react";
import { api, setToken } from "../api";

export default function Login({ onSuccess }: { onSuccess: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { token } = await api.login(password);
      setToken(token);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Помилка входу");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="login" onSubmit={submit}>
      <h1>Облік виробництва</h1>
      <p className="muted">Адмін-панель (демо)</p>
      <input type="password" placeholder="Пароль" autoFocus autoComplete="current-password"
             value={password} onChange={(e) => setPassword(e.target.value)} />
      <button disabled={busy || !password}>{busy ? "…" : "Увійти"}</button>
      {error && <p className="error">{error}</p>}
    </form>
  );
}
