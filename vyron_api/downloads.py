"""Les téléchargements (réservés aux comptes) et la dernière version de victory-DLSS4 sur GitHub.

Les fichiers sont dans le stockage privé de Supabase quand il est configuré (en ligne : un lien signé de 2 minutes
est donné à qui est connecté), sinon dans le dossier `fichiers` (sur un PC).
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse

from .config import Settings
from .deps import current_user, settings

router = APIRouter(tags=["téléchargements"])

# Ce que le site propose ; construire.ps1 les fait, publier-fichiers.py les met dans le stockage.
FILES = [
    {
        "id": "installateur",
        "file": "Vyron-Installateur.exe",
        "title": "Installateur victory-DLSS4 et Vyron",
        "description": "Installe la dernière version de victory-DLSS4 depuis GitHub avec le lanceur Vyron, la relie "
        "au dossier de ton propre jeu et met Vyron sur le Bureau.",
    },
    {
        "id": "serveur",
        "file": "victory-server-windows.zip",
        "title": "victory-server (Windows)",
        "description": "Le serveur multijoueur à héberger : extensions Lua, carte, comptes, et la liaison au panel "
        "Vyron par clé API.",
    },
]


class Storage:
    """Le stockage de Supabase (API REST, clé de service : à ne jamais envoyer au navigateur)."""

    def __init__(self, s: Settings) -> None:
        self.base = s.supabase_url + "/storage/v1"
        self.key = s.supabase_key
        self.bucket = s.bucket

    def _call(self, method: str, path: str, body: object | None = None, data: bytes | None = None,
              content_type: str = "application/json", extra: dict | None = None) -> object:
        headers = {"apikey": self.key, "Authorization": f"Bearer {self.key}", "Content-Type": content_type}
        headers.update(extra or {})
        payload = data if data is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path, data=payload, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
        return json.loads(raw) if raw else None

    def list(self) -> dict[str, dict]:
        items = self._call("POST", f"/object/list/{self.bucket}", {"prefix": "", "limit": 100})
        out = {}
        for it in items or []:
            meta = it.get("metadata") or {}
            out[it["name"]] = {"size": meta.get("size"), "updated_at": it.get("updated_at")}
        return out

    def signed_url(self, name: str, seconds: int = 120) -> str:
        quoted = urllib.parse.quote(name)
        r = self._call("POST", f"/object/sign/{self.bucket}/{quoted}", {"expiresIn": seconds})
        signed = r.get("signedURL") or r.get("signedUrl")
        sep = "&" if "?" in signed else "?"
        return f"{self.base}{signed}{sep}download={urllib.parse.quote(name)}"

    def ensure_bucket(self) -> None:
        try:
            self._call("POST", "/bucket", {"id": self.bucket, "name": self.bucket, "public": False})
        except urllib.error.HTTPError as e:
            if e.code not in (400, 409):  # déjà là
                raise

    def upload(self, name: str, data: bytes) -> None:
        self._call("POST", f"/object/{self.bucket}/{urllib.parse.quote(name)}", data=data,
                   content_type="application/octet-stream", extra={"x-upsert": "true"})


_listing: dict = {"at": 0.0, "value": None}


def stored(s: Settings) -> dict[str, dict]:
    """Ce qu'il y a dans le stockage (gardé une minute)."""
    if time.time() - _listing["at"] < 60 and _listing["value"] is not None:
        return _listing["value"]
    value = Storage(s).list()
    _listing.update(at=time.time(), value=value)
    return value


def _epoch(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


@router.get("/api/downloads")
def list_downloads(request: Request, user=Depends(current_user)) -> dict:
    s = settings(request)
    remote = None
    if s.storage:
        try:
            remote = stored(s)
        except Exception:
            remote = {}
    out = []
    for f in FILES:
        if remote is not None:
            info = remote.get(f["file"])
            ok, size, at = info is not None, (info or {}).get("size"), _epoch((info or {}).get("updated_at"))
        else:
            path = s.files_dir / f["file"]
            ok = path.is_file()
            st = path.stat() if ok else None
            size, at = (st.st_size, st.st_mtime) if st else (None, None)
        out.append({"id": f["id"], "title": f["title"], "file": f["file"], "description": f["description"],
                    "available": ok, "size": size, "updated_at": at})
    return {"downloads": out}


@router.get("/api/downloads/{file_id}")
def download(file_id: str, request: Request, user=Depends(current_user)):
    entry = next((f for f in FILES if f["id"] == file_id), None)
    if not entry:
        raise HTTPException(404, "fichier inconnu")
    s = settings(request)
    if s.storage:
        try:
            return RedirectResponse(Storage(s).signed_url(entry["file"]), status_code=303)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                raise HTTPException(404, "ce fichier n'est pas encore publié sur ce site") from e
            raise HTTPException(502, "le stockage des fichiers ne répond pas : réessaie dans un moment") from e
    path = s.files_dir / entry["file"]
    if not path.is_file():
        raise HTTPException(404, "ce fichier n'est pas encore publié sur ce site")
    return FileResponse(path, filename=entry["file"], media_type="application/octet-stream")


_cache: dict = {"at": 0.0, "repo": None, "value": None}
_cache_lock = threading.Lock()


def _github(url: str) -> object:
    req = urllib.request.Request(url, headers={"User-Agent": "Vyron", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))


def latest_version(repo: str) -> dict | None:
    """La dernière release du dépôt ; sans release, le dernier commit de sa branche par défaut."""
    base = f"https://api.github.com/repos/{repo}"
    try:
        rel = _github(base + "/releases/latest")
        return {"kind": "release", "label": rel.get("tag_name"), "title": rel.get("name") or rel.get("tag_name"),
                "date": rel.get("published_at"), "url": rel.get("html_url")}
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    commits = _github(base + "/commits?per_page=1")
    c = commits[0]
    return {"kind": "commit", "label": c["sha"][:7], "title": c["commit"]["message"].splitlines()[0][:120],
            "date": c["commit"]["committer"]["date"], "url": c.get("html_url")}


@router.get("/api/version")
def version(request: Request) -> dict:
    repo = settings(request).github_repo
    if not repo:
        return {"repo": None, "latest": None}
    with _cache_lock:
        fresh = _cache["repo"] == repo and time.time() - _cache["at"] < 600
        if fresh:
            return {"repo": repo, "latest": _cache["value"]}
    try:
        value = latest_version(repo)
    except Exception:  # GitHub injoignable ou limite atteinte : on garde l'ancienne réponse
        value = _cache["value"] if _cache["repo"] == repo else None
    with _cache_lock:
        _cache.update(at=time.time(), repo=repo, value=value)
    return {"repo": repo, "latest": value}
