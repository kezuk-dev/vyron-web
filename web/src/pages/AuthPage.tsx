import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth";

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { user, ready, login, register } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = safeNext(params.get("suite"));
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (ready && user) return <Navigate to={next} replace />;

  const isRegister = mode === "register";

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (isRegister) await register(username.trim(), email.trim(), password);
      else await login(username.trim(), password);
      navigate(next, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const other = `${isRegister ? "/connexion" : "/inscription"}${params.get("suite") ? `?suite=${encodeURIComponent(next)}` : ""}`;

  return (
    <section className="auth">
      <form className="auth-form" onSubmit={submit} noValidate>
        <h1 className="page-title">{isRegister ? "Créer un compte" : "Se connecter"}</h1>
        <label className="field">
          <span>{isRegister ? "Pseudo" : "Pseudo ou e-mail"}</span>
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            required
            minLength={isRegister ? 3 : 1}
            maxLength={isRegister ? 24 : 254}
            autoFocus
          />
          {isRegister && <small>3 à 24 caractères : lettres, chiffres, _ . ou -</small>}
        </label>
        {isRegister && (
          <label className="field">
            <span>E-mail</span>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
          </label>
        )}
        <label className="field">
          <span>Mot de passe</span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={isRegister ? "new-password" : "current-password"}
            required
            minLength={isRegister ? 8 : 1}
          />
          {isRegister && <small>8 caractères au moins</small>}
        </label>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="btn primary wide" type="submit" disabled={busy}>
          {busy ? (isRegister ? "Création du compte…" : "Connexion…") : isRegister ? "Créer mon compte" : "Se connecter"}
        </button>
        <p className="auth-switch">
          {isRegister ? "Déjà un compte ? " : "Pas encore de compte ? "}
          <Link to={other}>{isRegister ? "Se connecter" : "Créer un compte"}</Link>
        </p>
      </form>
    </section>
  );
}

/** Seulement une page de ce site (pas « //autre-site.fr »). */
function safeNext(value: string | null): string {
  return value && value.startsWith("/") && !value.startsWith("//") ? value : "/panel";
}
