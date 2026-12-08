import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, type ServerSummary } from "../api";
import { KeyReveal } from "../components/KeyReveal";
import { ago } from "../format";

export function Panel() {
  const [servers, setServers] = useState<ServerSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [newKey, setNewKey] = useState<string | null>(null);

  const load = useCallback(() => {
    api<{ servers: ServerSummary[] }>("/api/servers")
      .then((r) => {
        setServers(r.servers);
        setError(null);
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    load();
    const t = window.setInterval(load, 5000);
    return () => window.clearInterval(t);
  }, [load]);

  async function create(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ server: ServerSummary; api_key: string }>("/api/servers", { body: { name: name.trim() } });
      setNewKey(r.api_key);
      setName("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page">
      <h1 className="page-title">Mes serveurs</h1>

      <form className="link-form" onSubmit={create}>
        <label className="field grow">
          <span>Lier un serveur</span>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Le nom du serveur dans le panel"
            maxLength={48}
          />
        </label>
        <button className="btn primary" type="submit" disabled={busy || !name.trim()}>
          Créer sa clé
        </button>
      </form>

      {newKey && <KeyReveal apiKey={newKey} onClose={() => setNewKey(null)} />}
      {error && <p className="form-error" role="alert">{error}</p>}

      {servers && servers.length === 0 && (
        <p className="empty">
          Aucun serveur relié pour l'instant. Donne un nom à ton serveur ci-dessus pour créer sa clé.
        </p>
      )}

      {servers && servers.length > 0 && (
        <ul className="server-list">
          {servers.map((s) => (
            <li key={s.id}>
              <Link to={`/panel/${s.id}`} className="server-row">
                <span className={`dot ${s.online ? "on" : "off"}`} aria-hidden="true" />
                <span className="server-name">{s.name}</span>
                <span className="server-status">{s.online ? "En ligne" : "Hors ligne"}</span>
                <span className="server-players">
                  {s.online ? `${s.players} / ${s.max ?? "?"} joueurs` : `Vu ${ago(s.last_seen)}`}
                </span>
                <span className="server-key">{s.key_prefix}…</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
