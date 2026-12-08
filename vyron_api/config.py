"""Les réglages de l'API Vyron, lus dans l'environnement (VYRON_*, et ceux que Vercel et Supabase donnent)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# La racine du dépôt vyron-web.
ICI = Path(__file__).resolve().parent.parent


def _env(*names: str) -> str:
    for n in names:
        v = os.environ.get(n, "").strip()
        if v:
            return v
    return ""


def _vrai(v: str | None) -> bool:
    return (v or "").strip().lower() in ("1", "true", "yes", "oui")


ON_VERCEL = bool(os.environ.get("VERCEL"))


@dataclass
class Settings:
    # En ligne : Postgres (Supabase, ou toute base Postgres). Vide : SQLite dans db_path.
    database_url: str = field(default_factory=lambda: _env("VYRON_DATABASE_URL", "DATABASE_URL", "POSTGRES_URL"))
    # Sur Vercel, seul /tmp s'écrit : une base SQLite y serait perdue à chaque redémarrage (en attendant Postgres).
    db_path: Path = field(
        default_factory=lambda: Path(_env("VYRON_DB") or ("/tmp/vyron.db" if ON_VERCEL else ICI / "vyron.db"))
    )
    # Les fichiers proposés au téléchargement : le stockage Supabase (privé) s'il est configuré, sinon ce dossier.
    files_dir: Path = field(default_factory=lambda: Path(_env("VYRON_FICHIERS") or ICI / "fichiers"))
    supabase_url: str = field(default_factory=lambda: _env("SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_URL").rstrip("/"))
    supabase_key: str = field(default_factory=lambda: _env("SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY"))
    bucket: str = field(default_factory=lambda: _env("VYRON_BUCKET") or "vyron-fichiers")
    # Le site React construit (npm run build) : servi par l'API s'il existe (sur Vercel, c'est le CDN qui le sert).
    web_dist: Path = field(default_factory=lambda: Path(_env("VYRON_WEB") or ICI / "web" / "dist"))
    # Cookie de session « Secure » : toujours sur Vercel (HTTPS), à mettre derrière tout autre HTTPS.
    cookie_secure: bool = field(default_factory=lambda: ON_VERCEL or _vrai(os.environ.get("VYRON_COOKIE_SECURE")))
    # L'adresse du visiteur vient de l'en-tête du proxy (Vercel en met un).
    behind_proxy: bool = field(default_factory=lambda: ON_VERCEL or _vrai(os.environ.get("VYRON_PROXY")))
    session_days: int = 30
    # Le dépôt dont l'installateur prend la dernière version ; vide : pas de question à GitHub.
    github_repo: str = field(default_factory=lambda: os.environ.get("VYRON_DEPOT_GITHUB", "kezuk-dev/victory-DLSS4"))
    # Un serveur est « en ligne » s'il s'est manifesté depuis ce nombre de secondes.
    online_seconds: int = 45
    # Tous les combien un serveur lié se manifeste : souvent quand quelqu'un regarde sa page dans le panel,
    # rarement sinon (chaque appel compte dans les quotas de l'hébergeur).
    agent_interval: int = 3
    agent_idle_interval: int = field(default_factory=lambda: int(_env("VYRON_INTERVALLE_REPOS") or 15))
    watched_seconds: int = 60

    @property
    def storage(self) -> bool:
        return bool(self.supabase_url and self.supabase_key)
