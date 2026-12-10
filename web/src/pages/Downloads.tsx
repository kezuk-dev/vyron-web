import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Download } from "../api";
import { bytes, date } from "../format";

export function Downloads() {
  const [items, setItems] = useState<Download[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<{ downloads: Download[] }>("/api/downloads")
      .then((r) => setItems(r.downloads))
      .catch((e) => setError(e.message));
  }, []);

  return (
    <section className="page">
      <h1 className="page-title">Téléchargements</h1>
      {error && <p className="form-error" role="alert">{error}</p>}
      {!items && !error && <p className="muted">Chargement…</p>}
      {items && (
        <ul className="download-list">
          {items.map((d) => (
            <li key={d.id} className="download">
              <div className="download-text">
                <h2>{d.title}</h2>
                <p>{d.description}</p>
                <p className="download-meta">
                  {d.file}
                  {d.available && <> ({bytes(d.size)}, du {date(d.updated_at)})</>}
                </p>
              </div>
              {d.available ? (
                <a className="btn primary" href={`/api/downloads/${d.id}`} download={d.file}>
                  Télécharger
                </a>
              ) : (
                <span className="unavailable">Pas encore publié sur ce site</span>
              )}
            </li>
          ))}
        </ul>
      )}

      <div className="howto">
        <section>
          <h2>Installer victory-DLSS4</h2>
          <ol>
            <li>Lance l'installateur et choisis où mettre victory-DLSS4.</li>
            <li>
              Indique le dossier de ta copie du jeu, celui qui contient <code>game_scarlett_master.exe</code>. Rien
              n'y est modifié.
            </li>
            <li>L'installateur télécharge la dernière version depuis GitHub. Il refait la même chose à chaque mise à jour.</li>
            <li>Lance Vyron depuis son raccourci sur le Bureau, choisis une version, puis Jouer.</li>
          </ol>
          <p className="muted">Il faut Windows 10 ou 11, 32 Go de mémoire et une carte NVIDIA GeForce RTX.</p>
        </section>
        <section>
          <h2>Héberger le serveur</h2>
          <ol>
            <li>Décompresse le zip sur le PC qui hébergera le serveur, puis lance <code>victory-server.exe</code> une fois.</li>
            <li>
              Il crée <code>server.properties</code> : choisis le nom du serveur (motd), son mot de passe et le
              nombre de joueurs.
            </li>
            <li>Pour jouer par Internet, redirige le port TCP 7777 de ta box vers ce PC.</li>
            <li>
              Pour le gérer d'ici, crée sa clé dans le <Link to="/panel">panel</Link> et colle les deux lignes
              données dans <code>server.properties</code>.
            </li>
          </ol>
        </section>
      </div>
    </section>
  );
}
