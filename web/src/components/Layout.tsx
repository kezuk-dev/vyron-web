import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { api, type Version } from "../api";
import { useAuth } from "../auth";
import { date } from "../format";
import { Mark } from "./Mark";

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [version, setVersion] = useState<Version | null>(null);

  useEffect(() => {
    api<Version>("/api/version").then(setVersion).catch(() => setVersion(null));
  }, []);

  return (
    <div className="shell">
      <a className="skip" href="#contenu">Aller au contenu</a>
      <header className="topbar">
        <Link to="/" className="brand" aria-label="Vyron, accueil">
          <Mark className="brand-mark" />
          <span className="wordmark">VYRON</span>
        </Link>
        <nav className="nav" aria-label="Navigation">
          <NavLink to="/telechargements">Téléchargements</NavLink>
          <NavLink to="/panel">Panel</NavLink>
        </nav>
        <div className="account">
          {user ? (
            <>
              <span className="who">{user.username}</span>
              <button
                className="btn ghost small"
                onClick={async () => {
                  await logout();
                  navigate("/");
                }}
              >
                Se déconnecter
              </button>
            </>
          ) : (
            <>
              <Link className="btn ghost small" to="/connexion">Se connecter</Link>
              <Link className="btn primary small" to="/inscription">Créer un compte</Link>
            </>
          )}
        </div>
      </header>

      <main id="contenu">
        <Outlet />
      </main>

      <footer className="footer">
        <div className="footer-inner">
          <p>
            Vyron ne fournit aucun fichier du jeu : chaque joueur installe victory-DLSS4 sur sa propre copie.
          </p>
          {version?.latest && (
            <p className="footer-version">
              Dernière version de victory-DLSS4 sur GitHub :{" "}
              <a href={version.latest.url} target="_blank" rel="noreferrer">
                {version.latest.kind === "release" ? version.latest.label : `commit ${version.latest.label}`}
              </a>
              , du {date(version.latest.date)}
            </p>
          )}
        </div>
      </footer>
    </div>
  );
}
