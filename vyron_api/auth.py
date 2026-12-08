"""Les comptes du site : inscription, connexion, déconnexion, qui est connecté."""
from __future__ import annotations

import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import security
from .db import Conn
from .deps import COOKIE, client_ip, current_user, get_db, settings
from .security import hash_password, new_session_token, token_hash, verify_password

router = APIRouter(prefix="/api/auth", tags=["comptes"])

USERNAME = re.compile(r"^[A-Za-z0-9_.-]{3,24}$")
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")


class Inscription(BaseModel):
    username: str = Field(max_length=64)
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class Connexion(BaseModel):
    login: str = Field(max_length=254)  # pseudo ou e-mail
    password: str = Field(max_length=256)


def public(user) -> dict:
    return {"id": user["id"], "username": user["username"], "email": user["email"], "created_at": user["created_at"]}


def open_session(request: Request, response: Response, db: Conn, user_id: int) -> None:
    s = settings(request)
    token = new_session_token()
    now = time.time()
    with db.tx():
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        db.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token_hash(token), user_id, now, now + s.session_days * 86400),
        )
    response.set_cookie(
        COOKIE, token, max_age=s.session_days * 86400, httponly=True, samesite="lax", secure=s.cookie_secure, path="/"
    )


@router.post("/register")
def register(body: Inscription, request: Request, response: Response, db: Conn = Depends(get_db)) -> dict:
    what = "register:" + client_ip(request)
    if security.blocked(db, what):
        raise HTTPException(429, "trop d'inscriptions depuis cette adresse : réessaie plus tard")
    username = body.username.strip()
    email = body.email.strip()
    if not USERNAME.match(username):
        raise HTTPException(400, "pseudo : 3 à 24 caractères, lettres, chiffres, _ . ou -")
    if not EMAIL.match(email):
        raise HTTPException(400, "adresse e-mail invalide")
    if len(body.password) < 8:
        raise HTTPException(400, "mot de passe : 8 caractères au moins")
    taken = db.one(
        "SELECT username FROM users WHERE lower(username) = lower(?) OR lower(email) = lower(?)", (username, email)
    )
    if taken:
        what_taken = "ce pseudo" if taken["username"].lower() == username.lower() else "cette adresse e-mail"
        raise HTTPException(409, f"{what_taken} a déjà un compte")
    try:
        row = db.one(
            "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?) RETURNING id",
            (username, email, hash_password(body.password), time.time()),
        )
    except Exception as e:  # deux inscriptions au même nom en même temps : l'index unique tranche
        if "unique" in str(e).lower():
            raise HTTPException(409, "ce pseudo ou cette adresse e-mail a déjà un compte") from e
        raise
    # Chaque inscription compte : pas plus de quelques comptes par adresse et par 10 minutes.
    security.fail(db, what)
    open_session(request, response, db, row["id"])
    user = db.one("SELECT id, username, email, created_at FROM users WHERE id = ?", (row["id"],))
    return {"user": public(user)}


@router.post("/login")
def login(body: Connexion, request: Request, response: Response, db: Conn = Depends(get_db)) -> dict:
    what = "login:" + client_ip(request)
    if security.blocked(db, what):
        raise HTTPException(429, "trop d'essais : attends quelques minutes")
    who = body.login.strip()
    user = db.one(
        "SELECT id, username, email, created_at, password_hash FROM users "
        "WHERE lower(username) = lower(?) OR lower(email) = lower(?)",
        (who, who),
    )
    if not user or not verify_password(body.password, user["password_hash"]):
        security.fail(db, what)
        raise HTTPException(401, "pseudo ou mot de passe faux")
    open_session(request, response, db, user["id"])
    return {"user": public(user)}


@router.post("/logout")
def logout(request: Request, response: Response, db: Conn = Depends(get_db)) -> dict:
    token = request.cookies.get(COOKIE)
    if token:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user=Depends(current_user)) -> dict:
    return {"user": public(user)}
