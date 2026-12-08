"""Mots de passe (scrypt), jetons de session et clés API, limite des essais (en base : elle tient entre instances)."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time

# scrypt : 16 Mo et ~50 ms par essai, dans la bibliothèque standard (rien à compiler).
_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        kind, n, r, p, salt, want = stored.split("$")
        if kind != "scrypt":
            return False
        dk = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(dk.hex(), want)


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def new_api_key() -> str:
    # « vyr_ » : reconnaissable dans un server.properties ou un journal.
    return "vyr_" + secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# Au plus MOST échecs par adresse sur WINDOW secondes (connexion), ou inscriptions.
MOST, WINDOW = 10, 600.0


def blocked(db, what: str, most: int = MOST, window: float = WINDOW) -> bool:
    row = db.one("SELECT COUNT(*) AS n FROM attempts WHERE what = ? AND at > ?", (what, time.time() - window))
    return row["n"] >= most


def fail(db, what: str) -> None:
    now = time.time()
    with db.tx():
        db.execute("INSERT INTO attempts (what, at) VALUES (?, ?)", (what, now))
        db.execute("DELETE FROM attempts WHERE at < ?", (now - 86400,))
