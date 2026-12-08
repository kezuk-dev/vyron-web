"""Les serveurs liés au panel.

Côté site (cookie de session) : créer un serveur et sa clé API, la régénérer, le renommer, le retirer, voir son
état et lui envoyer des commandes.

Côté serveur (en-tête « Authorization: Bearer vyr_… ») : victory-server appelle POST /api/agent/heartbeat avec son
état (joueurs, extensions, dernières lignes de sa console) et reçoit en réponse les commandes tapées dans le panel
depuis son dernier appel, et quand rappeler : toutes les 3 s si quelqu'un regarde sa page, toutes les 15 s sinon.
C'est le serveur qui appelle : rien à ouvrir chez lui.
"""
from __future__ import annotations

import json
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .db import Conn
from .deps import client_ip, current_user, get_db, settings
from .security import new_api_key, token_hash

router = APIRouter(tags=["serveurs"])

# Ce que la console du panel refuse : arrêter le serveur se fait chez lui (comme sur sa page web).
REFUSED = {"stop", "arreter", "arrêter"}
MOST_PENDING = 50
# Une commande pas remise au serveur dans ce délai ne l'est plus (un « kick » ne part pas une heure après).
EXPIRES = 300


class NouveauServeur(BaseModel):
    name: str = Field(min_length=1, max_length=48)


class Commande(BaseModel):
    line: str = Field(min_length=1, max_length=500)


class Joueur(BaseModel):
    id: int
    name: str = Field(max_length=64)
    x: float | None = None
    y: float | None = None
    z: float | None = None
    heading: float | None = None
    vehicle: bool | None = None


class Battement(BaseModel):
    version: str = Field(default="", max_length=32)
    name: str = Field(default="", max_length=200)  # le motd du serveur
    port: int = 0
    max: int = 0
    uptime: float = 0
    players: list[Joueur] = Field(default_factory=list, max_length=256)
    extensions: list[str] = Field(default_factory=list, max_length=200)
    log: list[str] = Field(default_factory=list, max_length=400)


def summary(row, online_seconds: int, full: bool = False) -> dict:
    state = json.loads(row["state"]) if row["state"] else None
    now = time.time()
    out = {
        "id": row["id"],
        "name": row["name"],
        "key_prefix": row["key_prefix"],
        "created_at": row["created_at"],
        "last_seen": row["last_seen"],
        "online": bool(row["last_seen"] and now - row["last_seen"] <= online_seconds),
        "motd": state.get("name") if state else None,
        "players": len(state.get("players", [])) if state else 0,
        "max": state.get("max") if state else None,
        "version": state.get("version") if state else None,
    }
    if full:
        out["state"] = state
    return out


def own_server(db: Conn, user_id: int, server_id: int):
    row = db.one("SELECT * FROM servers WHERE id = ? AND user_id = ?", (server_id, user_id))
    if not row:
        raise HTTPException(404, "serveur introuvable")
    return row


@router.get("/api/servers")
def list_servers(request: Request, user=Depends(current_user), db: Conn = Depends(get_db)) -> dict:
    rows = db.all("SELECT * FROM servers WHERE user_id = ? ORDER BY created_at", (user["id"],))
    return {"servers": [summary(r, settings(request).online_seconds) for r in rows]}


@router.post("/api/servers")
def create_server(body: NouveauServeur, request: Request, user=Depends(current_user), db: Conn = Depends(get_db)) -> dict:
    count = db.one("SELECT COUNT(*) AS n FROM servers WHERE user_id = ?", (user["id"],))["n"]
    if count >= 20:
        raise HTTPException(400, "20 serveurs au plus par compte")
    key = new_api_key()
    row = db.one(
        "INSERT INTO servers (user_id, name, key_hash, key_prefix, created_at) VALUES (?, ?, ?, ?, ?) RETURNING id",
        (user["id"], body.name.strip(), token_hash(key), key[:12], time.time()),
    )
    server = own_server(db, user["id"], row["id"])
    # La clé n'est montrée qu'ici : seule son empreinte est gardée.
    return {"server": summary(server, settings(request).online_seconds), "api_key": key}


@router.get("/api/servers/{server_id}")
def get_server(server_id: int, request: Request, user=Depends(current_user), db: Conn = Depends(get_db)) -> dict:
    row = own_server(db, user["id"], server_id)
    # Quelqu'un regarde : le serveur rappellera souvent pendant une minute.
    db.execute("UPDATE servers SET watched_at = ? WHERE id = ?", (time.time(), server_id))
    return {"server": summary(row, settings(request).online_seconds, full=True)}


@router.patch("/api/servers/{server_id}")
def rename_server(server_id: int, body: NouveauServeur, request: Request, user=Depends(current_user), db: Conn = Depends(get_db)) -> dict:
    own_server(db, user["id"], server_id)
    db.execute("UPDATE servers SET name = ? WHERE id = ?", (body.name.strip(), server_id))
    return {"server": summary(own_server(db, user["id"], server_id), settings(request).online_seconds)}


@router.post("/api/servers/{server_id}/key")
def regenerate_key(server_id: int, request: Request, user=Depends(current_user), db: Conn = Depends(get_db)) -> dict:
    own_server(db, user["id"], server_id)
    key = new_api_key()
    db.execute("UPDATE servers SET key_hash = ?, key_prefix = ? WHERE id = ?", (token_hash(key), key[:12], server_id))
    return {"server": summary(own_server(db, user["id"], server_id), settings(request).online_seconds), "api_key": key}


@router.delete("/api/servers/{server_id}")
def delete_server(server_id: int, user=Depends(current_user), db: Conn = Depends(get_db)) -> dict:
    own_server(db, user["id"], server_id)
    db.execute("DELETE FROM servers WHERE id = ?", (server_id,))
    return {"ok": True}


@router.get("/api/servers/{server_id}/commands")
def list_commands(server_id: int, user=Depends(current_user), db: Conn = Depends(get_db)) -> dict:
    own_server(db, user["id"], server_id)
    rows = db.all(
        "SELECT id, line, created_at, sent_at FROM commands WHERE server_id = ? ORDER BY id DESC LIMIT 30", (server_id,)
    )
    return {"commands": [dict(r) for r in rows]}


@router.post("/api/servers/{server_id}/commands")
def send_command(server_id: int, body: Commande, user=Depends(current_user), db: Conn = Depends(get_db)) -> dict:
    own_server(db, user["id"], server_id)
    line = " ".join(body.line.replace("\r", " ").replace("\n", " ").split())
    word = line.lstrip("/").split(" ", 1)[0].lower()
    if not line:
        raise HTTPException(400, "commande vide")
    if word in REFUSED:
        raise HTTPException(400, "stop se tape dans la console du serveur elle-même")
    pending = db.one(
        "SELECT COUNT(*) AS n FROM commands WHERE server_id = ? AND sent_at IS NULL AND created_at > ?",
        (server_id, time.time() - EXPIRES),
    )["n"]
    if pending >= MOST_PENDING:
        raise HTTPException(429, "trop de commandes en attente : le serveur est-il allumé ?")
    with db.tx():
        row = db.one(
            "INSERT INTO commands (server_id, line, created_at) VALUES (?, ?, ?) RETURNING id", (server_id, line, time.time())
        )
        # On ne garde que les 200 dernières.
        db.execute(
            "DELETE FROM commands WHERE server_id = ? AND id NOT IN "
            "(SELECT id FROM commands WHERE server_id = ? ORDER BY id DESC LIMIT 200)",
            (server_id, server_id),
        )
    return {"command": {"id": row["id"], "line": line, "sent_at": None}}


def bearer(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth[:7].lower() == "bearer ":
        return auth[7:].strip()
    raise HTTPException(401, "clé API manquante (en-tête Authorization: Bearer vyr_…)")


@router.post("/api/agent/heartbeat", tags=["agent"])
def heartbeat(body: Battement, request: Request, db: Conn = Depends(get_db)) -> dict:
    key = bearer(request)
    row = db.one("SELECT id, name, watched_at FROM servers WHERE key_hash = ?", (token_hash(key),))
    if not row:
        raise HTTPException(401, "clé API inconnue ou régénérée depuis : recopie celle du panel")
    s = settings(request)
    now = time.time()
    state = body.model_dump()
    state["log"] = [line[:1000] for line in state["log"][-200:]]
    state["extensions"] = [e[:100] for e in state["extensions"]]
    state["address"] = client_ip(request)
    with db.tx():
        db.execute("UPDATE servers SET last_seen = ?, state = ? WHERE id = ?", (now, json.dumps(state), row["id"]))
        cmds = db.all(
            "SELECT id, line FROM commands WHERE server_id = ? AND sent_at IS NULL AND created_at > ? ORDER BY id LIMIT 20",
            (row["id"], now - EXPIRES),
        )
        if cmds:
            ids = [c["id"] for c in cmds]
            db.execute(f"UPDATE commands SET sent_at = ? WHERE id IN ({','.join('?' * len(ids))})", (now, *ids))
    watched = bool(row["watched_at"] and now - row["watched_at"] < s.watched_seconds)
    return {
        "ok": True,
        "server": {"id": row["id"], "name": row["name"]},
        "interval": s.agent_interval if watched else s.agent_idle_interval,
        "commands": [{"id": c["id"], "line": c["line"]} for c in cmds],
    }
