import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { Mark } from "../components/Mark";

export function Home() {
  const { user } = useAuth();
  return (
    <>
      <section className="hero">
        <div className="hero-text">
          <h1 className="display">Ton serveur victory-DLSS4, géré depuis le web.</h1>
          <p className="lede">
            Crée ton compte, installe le jeu et le serveur, puis relie ton serveur au panel avec une clé. Tu vois qui
            joue, tu tapes tes commandes, tu changes l'heure et la météo pour tous. Tu n'as aucun port à ouvrir pour
            le panel.
          </p>
          <div className="hero-actions">
            {user ? (
              <>
                <Link className="btn primary" to="/panel">Ouvrir le panel</Link>
                <Link className="btn ghost" to="/telechargements">Téléchargements</Link>
              </>
            ) : (
              <>
                <Link className="btn primary" to="/inscription">Créer un compte</Link>
                <Link className="btn ghost" to="/connexion">Se connecter</Link>
              </>
            )}
          </div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="hero-glow" />
          <Mark className="hero-mark" animate />
        </div>
      </section>

      <section className="steps" aria-labelledby="pour-commencer">
        <h2 id="pour-commencer" className="section-title">Pour commencer</h2>
        <ol className="step-list">
          <li>
            <h3>Crée ton compte</h3>
            <p>Un pseudo, une adresse e-mail et un mot de passe. Les téléchargements et le panel en ont besoin.</p>
          </li>
          <li>
            <h3>Installe le jeu et le serveur</h3>
            <p>
              L'installateur prend la dernière version de victory-DLSS4 sur GitHub, la relie au dossier de ton jeu et
              pose le lanceur Vyron sur le Bureau.
              Le serveur se décompresse sur le PC qui l'héberge.
            </p>
          </li>
          <li>
            <h3>Relie ton serveur</h3>
            <p>Dans le panel, crée une clé pour ton serveur, puis colle ces deux lignes dans son server.properties :</p>
            <pre className="snippet">
              <code>
                vyron-url={window.location.origin}
                {"\n"}vyron-key=vyr_…
              </code>
            </pre>
          </li>
        </ol>
      </section>

      <section className="features" aria-labelledby="le-panel">
        <h2 id="le-panel" className="section-title">Ce que fait le panel</h2>
        <dl className="feature-grid">
          <div>
            <dt>Les joueurs</dt>
            <dd>Qui est connecté, où il se trouve sur la carte et s'il est en véhicule.</dd>
          </div>
          <div>
            <dt>La console</dt>
            <dd>Les dernières lignes du serveur, et toutes ses commandes : say, kick, ban, tp, list…</dd>
          </div>
          <div>
            <dt>Le monde</dt>
            <dd>Une annonce en grand sur l'écran de tous, l'heure du jeu et la météo en un clic.</dd>
          </div>
          <div>
            <dt>Les extensions</dt>
            <dd>Celles qui tournent, et leur rechargement après une modification, sans couper le serveur.</dd>
          </div>
        </dl>
      </section>
    </>
  );
}
