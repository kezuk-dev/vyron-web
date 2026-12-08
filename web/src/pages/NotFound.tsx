import { Link } from "react-router-dom";

export function NotFound() {
  return (
    <section className="page">
      <h1 className="page-title">Page introuvable</h1>
      <p className="muted">Cette adresse ne mène nulle part sur Vyron.</p>
      <p>
        <Link className="btn ghost" to="/">Revenir à l'accueil</Link>
      </p>
    </section>
  );
}
