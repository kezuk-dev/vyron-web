import { useCallback, useEffect, useLayoutEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type Command, type ServerFull } from "../api";
import { ConfirmButton } from "../components/ConfirmButton";
import { KeyReveal } from "../components/KeyReveal";
import { ago, duration } from "../format";

const WEATHERS: [string, string][] = [
  ["CLEAR", "Dégagé"],
  ["EXTRASUNNY", "Grand soleil"],
  ["CLOUDS", "Nuageux"],
  ["RAIN", "Pluie"],
  ["THUNDER", "Orage"],
  ["FOGGY", "Brouillard"],
];

// Une commande pas remise au serveur dans ce délai ne l'est plus (comme l'API).
const EXPIRES = 300;

export function ServerPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [server, setServer] = useState<ServerFull | null>(null);
  const [commands, setCommands] = useState<Command[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [newKey, setNewKey] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [s, c] = await Promise.all([
        api<{ server: ServerFull }>(`/api/servers/${id}`),
        api<{ commands: Command[] }>(`/api/servers/${id}/commands`),
      ]);
      setServer(s.server);
      setCommands(c.commands);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [id]);

  useEffect(() => {
    load();
    const t = window.setInterval(load, 3000);
    return () => window.clearInterval(t);
  }, [load]);

  const send = useCallback(
    async (line: string, done?: string) => {
      setNotice(null);
      try {
        await api(`/api/servers/${id}/commands`, { body: { line } });
        if (done) setNotice(done);
        load();
        return true;
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
        return false;
      }
    },
    [id, load],
  );

  if (!server) {
    return (
      <section className="page">
        <Link className="back" to="/panel">Mes serveurs</Link>
        {error ? <p className="form-error" role="alert">{error}</p> : <p className="muted">Chargement…</p>}
      </section>
    );
  }

  const st = server.state;
  const pending = commands.filter((c) => c.sent_at === null && Date.now() / 1000 - c.created_at < EXPIRES).reverse();

  return (
    <section className="page server-page">
      <Link className="back" to="/panel">Mes serveurs</Link>

      <header className="server-head">
        <Title server={server} onRenamed={load} />
        <div className="server-facts">
          <span className={`status ${server.online ? "on" : "off"}`}>
            <span className={`dot ${server.online ? "on" : "off"}`} aria-hidden="true" />
            {server.online ? "En ligne" : `Hors ligne, vu ${ago(server.last_seen)}`}
          </span>
          {st && (
            <>
              <span>{st.players.length} / {st.max} joueurs</span>
              {st.name && <span>« {st.name} »</span>}
              {server.online && st.uptime > 0 && <span>Allumé depuis {duration(st.uptime)}</span>}
              {st.address && <span>{st.address}:{st.port}</span>}
              {st.version && <span>victory-server {st.version}</span>}
            </>
          )}
        </div>
      </header>

      {!st && (
        <div className="empty">
          <p>
            Ce serveur ne s'est pas encore manifesté. Vérifie que les lignes <code>vyron-url</code> et{" "}
            <code>vyron-key</code> sont dans son <code>server.properties</code>, puis relance-le.
          </p>
        </div>
      )}

      {!server.online && st && (
        <p className="notice">Le serveur est éteint ou injoignable. Les commandes envoyées attendent 5 minutes qu'il revienne.</p>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="notice ok" role="status">{notice}</p>}

      <QuickActions send={send} />

      <div className="server-grid">
        <section className="players" aria-labelledby="joueurs">
          <h2 id="joueurs">Joueurs</h2>
          {st && st.players.length > 0 ? (
            <table>
              <thead>
                <tr>
                  <th scope="col">Pseudo</th>
                  <th scope="col">Position</th>
                  <th scope="col"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {st.players.map((p) => (
                  <tr key={p.id}>
                    <td>
                      {p.name}
                      {p.vehicle && <span className="tag">en véhicule</span>}
                    </td>
                    <td className="num">
                      {p.x != null ? `${Math.round(p.x)}, ${Math.round(p.y ?? 0)}, ${Math.round(p.z ?? 0)}` : "inconnue"}
                    </td>
                    <td className="actions">
                      <ConfirmButton confirm="Confirmer" onConfirm={() => send(`kick ${p.name}`, `${p.name} va être expulsé.`)}>
                        Expulser
                      </ConfirmButton>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="muted">Personne n'est connecté.</p>
          )}
          {st && st.extensions.length > 0 && (
            <>
              <h2>Extensions</h2>
              <ul className="ext-list">
                {st.extensions.map((e) => (
                  <li key={e}>{e}</li>
                ))}
              </ul>
            </>
          )}
        </section>

        <Console log={st?.log ?? []} pending={pending} send={send} />
      </div>

      <section className="key-zone" aria-labelledby="cle">
        <h2 id="cle">Clé API</h2>
        <p>
          Clé actuelle : <code>{server.key_prefix}…</code>. Si elle a fuité, régénère-la : l'ancienne cesse de marcher
          tout de suite et il faudra coller la nouvelle dans <code>server.properties</code>.
        </p>
        {newKey && <KeyReveal apiKey={newKey} onClose={() => setNewKey(null)} />}
        <div className="row">
          <ConfirmButton
            confirm="Confirmer : l'ancienne clé ne marchera plus"
            onConfirm={async () => {
              try {
                const r = await api<{ api_key: string }>(`/api/servers/${id}/key`, { method: "POST" });
                setNewKey(r.api_key);
                load();
              } catch (e) {
                setError(e instanceof Error ? e.message : String(e));
              }
            }}
          >
            Régénérer la clé
          </ConfirmButton>
          <ConfirmButton
            className="btn danger small"
            confirm="Confirmer : retirer ce serveur du panel"
            onConfirm={async () => {
              try {
                await api(`/api/servers/${id}`, { method: "DELETE" });
                navigate("/panel");
              } catch (e) {
                setError(e instanceof Error ? e.message : String(e));
              }
            }}
          >
            Retirer ce serveur
          </ConfirmButton>
        </div>
      </section>
    </section>
  );
}

function Title({ server, onRenamed }: { server: ServerFull; onRenamed: () => void }) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(server.name);
  const [error, setError] = useState<string | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      await api(`/api/servers/${server.id}`, { method: "PATCH", body: { name: name.trim() } });
      setEditing(false);
      onRenamed();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  if (!editing) {
    return (
      <div className="title-row">
        <h1 className="page-title">{server.name}</h1>
        <button
          className="btn ghost small"
          onClick={() => {
            setName(server.name);
            setEditing(true);
          }}
        >
          Renommer
        </button>
      </div>
    );
  }
  return (
    <form className="title-row" onSubmit={save}>
      <label className="sr-only" htmlFor="nom-serveur">Nom du serveur</label>
      <input id="nom-serveur" className="title-input" value={name} onChange={(e) => setName(e.target.value)} maxLength={48} autoFocus />
      <button className="btn primary small" type="submit" disabled={!name.trim()}>Enregistrer</button>
      <button className="btn ghost small" type="button" onClick={() => setEditing(false)}>Annuler</button>
      {error && <p className="form-error" role="alert">{error}</p>}
    </form>
  );
}

function QuickActions({ send }: { send: (line: string, done?: string) => Promise<boolean> }) {
  const [announce, setAnnounce] = useState("");
  const [time, setTime] = useState("12:00");
  const [weather, setWeather] = useState("CLEAR");

  return (
    <div className="quick">
      <form
        className="quick-item grow"
        onSubmit={async (e) => {
          e.preventDefault();
          if (announce.trim() && (await send(`notify ${announce.trim()}`, "Annonce envoyée."))) setAnnounce("");
        }}
      >
        <label className="field grow">
          <span>Annonce à l'écran de tous</span>
          <input value={announce} onChange={(e) => setAnnounce(e.target.value)} maxLength={200} placeholder="Course au port dans 5 minutes" />
        </label>
        <button className="btn ghost" type="submit" disabled={!announce.trim()}>Annoncer</button>
      </form>
      <form
        className="quick-item"
        onSubmit={(e) => {
          e.preventDefault();
          const [h, m] = time.split(":");
          send(`time ${Number(h)} ${Number(m)}`, `Heure du jeu réglée sur ${time}.`);
        }}
      >
        <label className="field">
          <span>Heure du jeu</span>
          <input type="time" value={time} onChange={(e) => setTime(e.target.value)} required />
        </label>
        <button className="btn ghost" type="submit">Régler</button>
      </form>
      <form
        className="quick-item"
        onSubmit={(e) => {
          e.preventDefault();
          send(`weather ${weather}`, "Météo changée.");
        }}
      >
        <label className="field">
          <span>Météo</span>
          <select value={weather} onChange={(e) => setWeather(e.target.value)}>
            {WEATHERS.map(([v, label]) => (
              <option key={v} value={v}>{label}</option>
            ))}
          </select>
        </label>
        <button className="btn ghost" type="submit">Changer</button>
      </form>
      <div className="quick-item end">
        <button className="btn ghost" onClick={() => send("reload", "Extensions et carte rechargées.")}>
          Recharger les extensions
        </button>
      </div>
    </div>
  );
}

function Console({ log, pending, send }: { log: string[]; pending: Command[]; send: (line: string) => Promise<boolean> }) {
  const [line, setLine] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const stick = useRef(true);

  useLayoutEffect(() => {
    const el = box.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [log, pending]);

  return (
    <section className="console" aria-labelledby="console">
      <h2 id="console">Console</h2>
      <div
        className="console-out"
        ref={box}
        tabIndex={0}
        aria-label="Dernières lignes du serveur"
        onScroll={(e) => {
          const el = e.currentTarget;
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 24;
        }}
      >
        {log.length === 0 && pending.length === 0 && <p className="console-empty">Rien pour l'instant.</p>}
        {log.map((l, i) => (
          <div key={i} className="console-line">{l}</div>
        ))}
        {pending.map((c) => (
          <div key={`p${c.id}`} className="console-line pending">{`> ${c.line}   (en attente du serveur)`}</div>
        ))}
      </div>
      <form
        className="console-in"
        onSubmit={async (e) => {
          e.preventDefault();
          const typed = line.trim();
          if (!typed) return;
          // Vidé tout de suite (on peut taper la suivante) ; remis si l'envoi est refusé.
          setLine("");
          stick.current = true;
          if (!(await send(typed))) setLine((now) => now || typed);
        }}
      >
        <label className="sr-only" htmlFor="commande">Commande</label>
        <span className="prompt" aria-hidden="true">&gt;</span>
        <input
          id="commande"
          value={line}
          onChange={(e) => setLine(e.target.value)}
          placeholder="help, list, say bonjour, tp Tommy 0 0 70…"
          maxLength={500}
          autoComplete="off"
          spellCheck={false}
        />
        <button className="btn primary small" type="submit" disabled={!line.trim()}>Envoyer</button>
      </form>
    </section>
  );
}
