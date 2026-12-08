"""L'API de Vyron (FastAPI) et, s'il est construit, le site React.

    uvicorn --factory vyron_api.main:create_app --port 8000          (depuis la racine de vyron-web)

Sur Vercel, c'est api/index.py qui la sert.
"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import auth, downloads, servers
from .config import Settings

MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
MOST_BODY = 1024 * 1024


def create_app(config: Settings | None = None) -> FastAPI:
    config = config or Settings()
    app = FastAPI(title="Vyron", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
    app.state.settings = config

    @app.middleware("http")
    async def same_site_only(request: Request, call_next):
        # Les appels du site qui changent quelque chose portent « X-Vyron: 1 » : un autre site ne peut pas
        # l'ajouter sans que le navigateur demande la permission (CORS), qu'on ne donne pas. Les serveurs liés
        # (/api/agent) s'identifient par leur clé, pas par un cookie.
        path = request.url.path
        # Le corps est lu avant que la clé ou la session soit vérifiée : pas plus de 1 Mo.
        size = request.headers.get("content-length")
        if path.startswith("/api/") and size and size.isdigit() and int(size) > MOST_BODY:
            return JSONResponse({"detail": "requête trop grosse"}, status_code=413)
        if (
            request.method in MUTATING
            and path.startswith("/api/")
            and not path.startswith("/api/agent/")
            and request.headers.get("x-vyron") != "1"
        ):
            return JSONResponse({"detail": "en-tête X-Vyron manquant"}, status_code=403)
        return await call_next(request)

    app.include_router(auth.router)
    app.include_router(servers.router)
    app.include_router(downloads.router)

    @app.get("/api/health")
    def health() -> dict:
        # « temporaire » : SQLite sur un hébergeur sans disque (Vercel sans Postgres) : tout s'efface au redémarrage.
        base = "postgres" if config.database_url else ("temporaire" if str(config.db_path).startswith("/tmp") else "sqlite")
        return {"ok": True, "base": base, "fichiers": "supabase" if config.storage else "dossier"}

    dist = config.web_dist
    if (dist / "index.html").is_file():
        if (dist / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def site(path: str):
            if path.startswith("api/"):
                return JSONResponse({"detail": "introuvable"}, status_code=404)
            target = (dist / path).resolve()
            if path and target.is_file() and dist.resolve() in target.parents:
                return FileResponse(target)
            # Les pages de l'application (/connexion, /panel/3…) : c'est React qui les montre.
            return FileResponse(dist / "index.html")

    return app
