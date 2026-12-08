"""Ce que les routes partagent : la base, l'utilisateur connecté, l'adresse de l'appelant."""
from __future__ import annotations

import time
from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request

from . import db as dbmod
from .config import Settings
from .security import token_hash

COOKIE = "vyron_session"


def settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[dbmod.Conn]:
    con = dbmod.connect(request.app.state.settings)
    try:
        yield con
    finally:
        con.close()


def client_ip(request: Request) -> str:
    if settings(request).behind_proxy:
        real = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0]
        if real.strip():
            return real.strip()
    return request.client.host if request.client else "?"


def current_user(request: Request, db: dbmod.Conn = Depends(get_db)):
    token = request.cookies.get(COOKIE)
    if token:
        row = db.one(
            "SELECT u.id, u.username, u.email, u.created_at FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (token_hash(token), time.time()),
        )
        if row:
            return row
    raise HTTPException(401, "connecte-toi d'abord")
