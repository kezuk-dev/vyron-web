"""Les essais de l'API Vyron : pytest -q, depuis la racine de vyron-web.

Par défaut sur SQLite. Avec VYRON_ESSAI_POSTGRES=<adresse postgres en mode session> (chez Supabase :
POSTGRES_URL_NON_POOLING, port 5432), les mêmes essais tournent sur Postgres, chacun dans un schéma à lui, effacé
ensuite (les tables du site n'y sont pas touchées ; si le schéma ne prend pas, l'essai s'arrête avant d'écrire).
"""
from __future__ import annotations

import os
import secrets

import pytest
from fastapi.testclient import TestClient

from vyron_api import db as dbmod
from vyron_api.config import Settings
from vyron_api.main import create_app

H = {"X-Vyron": "1"}
PG = os.environ.get("VYRON_ESSAI_POSTGRES", "")


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    files = tmp_path / "fichiers"
    files.mkdir()
    settings = Settings(database_url="", db_path=tmp_path / "vyron.db", files_dir=files, supabase_url="",
                        supabase_key="", web_dist=tmp_path / "pas-de-site", github_repo="")
    if not PG:
        yield settings
        return
    import psycopg

    schema = "essai_" + secrets.token_hex(6)
    real_connect = psycopg.connect

    def connect_in_schema(*args, **kwargs):
        # Chaque connexion de l'API passe dans le schéma de l'essai (les poolers comme celui de Supabase ignorent
        # « options=-c search_path » dans l'adresse). Il faut une adresse en mode session (port 5432), pas
        # transaction : le SET y tient pour toute la connexion.
        conn = real_connect(*args, **kwargs)
        conn.execute(f"SET search_path TO {schema}")
        row = conn.execute("SELECT current_schema() AS s").fetchone()
        current = row["s"] if isinstance(row, dict) else row[0]
        if current != schema:
            conn.close()
            raise RuntimeError(f"le schéma d'essai n'a pas pris ({current}) : essai arrêté, rien n'est écrit")
        return conn

    with real_connect(dbmod.clean_url(PG), autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        monkeypatch.setattr(psycopg, "connect", connect_in_schema)
        settings.database_url = PG + ("&" if "?" in PG else "?") + "application_name=" + schema
        try:
            yield settings
        finally:
            monkeypatch.undo()
            admin.execute(f"DROP SCHEMA {schema} CASCADE")


@pytest.fixture
def make(cfg):
    def new() -> TestClient:
        return TestClient(create_app(cfg))

    return new


@pytest.fixture
def client(make):
    return make()


def register(c: TestClient, name="kenshin", email="k@exemple.fr", password="motdepasse1"):
    return c.post("/api/auth/register", json={"username": name, "email": email, "password": password}, headers=H)


def test_inscription_connexion_deconnexion(client):
    r = register(client)
    assert r.status_code == 200, r.text
    assert r.json()["user"]["username"] == "kenshin"
    assert client.get("/api/auth/me").json()["user"]["email"] == "k@exemple.fr"

    assert client.post("/api/auth/logout", headers=H).status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    assert client.post("/api/auth/login", json={"login": "k@exemple.fr", "password": "faux-faux"}, headers=H).status_code == 401
    r = client.post("/api/auth/login", json={"login": "KENSHIN", "password": "motdepasse1"}, headers=H)
    assert r.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_inscription_refusee(client):
    assert register(client, name="ab").status_code == 400
    assert register(client, email="pas-une-adresse").status_code == 400
    assert register(client, password="court").status_code == 400
    assert register(client).status_code == 200
    assert register(client, email="autre@exemple.fr").status_code == 409  # même pseudo
    assert register(client, name="autre").status_code == 409  # même e-mail


def test_en_tete_obligatoire(client):
    r = client.post("/api/auth/register", json={"username": "kenshin", "email": "k@exemple.fr", "password": "motdepasse1"})
    assert r.status_code == 403


def test_trop_d_essais(client):
    register(client)
    for _ in range(10):
        client.post("/api/auth/login", json={"login": "kenshin", "password": "mauvais-mdp"}, headers=H)
    r = client.post("/api/auth/login", json={"login": "kenshin", "password": "motdepasse1"}, headers=H)
    assert r.status_code == 429


def test_cle_api_et_panel(client):
    register(client)
    r = client.post("/api/servers", json={"name": "Mon serveur RP"}, headers=H)
    assert r.status_code == 200, r.text
    key = r.json()["api_key"]
    sid = r.json()["server"]["id"]
    assert key.startswith("vyr_")
    listed = client.get("/api/servers").json()["servers"]
    assert listed[0]["online"] is False
    assert "api_key" not in listed[0] and key not in str(listed)

    # Le serveur se manifeste avec une mauvaise clé, puis la bonne.
    beat = {"version": "0.1", "name": "Serveur VIctory", "port": 7777, "max": 32,
            "players": [{"id": 1, "name": "Tommy", "x": 1.5, "y": 2, "z": 3}], "extensions": ["roleplay"],
            "log": ["[12:00:00] prêt"]}
    assert client.post("/api/agent/heartbeat", json=beat).status_code == 401
    assert client.post("/api/agent/heartbeat", json=beat, headers={"Authorization": "Bearer vyr_faux"}).status_code == 401
    r = client.post("/api/agent/heartbeat", json=beat, headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 200
    assert r.json()["commands"] == []

    s = client.get(f"/api/servers/{sid}").json()["server"]
    assert s["online"] is True and s["players"] == 1 and s["motd"] == "Serveur VIctory"
    assert s["state"]["players"][0]["name"] == "Tommy"

    # Une commande du panel est remise une seule fois.
    assert client.post(f"/api/servers/{sid}/commands", json={"line": "/say bonjour\na tous"}, headers=H).status_code == 200
    assert client.post(f"/api/servers/{sid}/commands", json={"line": "stop"}, headers=H).status_code == 400
    r = client.post("/api/agent/heartbeat", json=beat, headers={"Authorization": f"Bearer {key}"})
    assert [c["line"] for c in r.json()["commands"]] == ["/say bonjour a tous"]
    r = client.post("/api/agent/heartbeat", json=beat, headers={"Authorization": f"Bearer {key}"})
    assert r.json()["commands"] == []
    sent = client.get(f"/api/servers/{sid}/commands").json()["commands"]
    assert sent[0]["sent_at"] is not None

    # Une clé régénérée remplace l'ancienne.
    new_key = client.post(f"/api/servers/{sid}/key", headers=H).json()["api_key"]
    assert new_key != key
    assert client.post("/api/agent/heartbeat", json=beat, headers={"Authorization": f"Bearer {key}"}).status_code == 401
    assert client.post("/api/agent/heartbeat", json=beat, headers={"Authorization": f"Bearer {new_key}"}).status_code == 200

    assert client.patch(f"/api/servers/{sid}", json={"name": "Renommé"}, headers=H).json()["server"]["name"] == "Renommé"
    assert client.delete(f"/api/servers/{sid}", headers=H).status_code == 200
    assert client.post("/api/agent/heartbeat", json=beat, headers={"Authorization": f"Bearer {new_key}"}).status_code == 401


def test_serveur_d_un_autre(make):
    a, b = make(), make()
    register(a)
    sid = a.post("/api/servers", json={"name": "A"}, headers=H).json()["server"]["id"]
    register(b, name="autre", email="b@exemple.fr")
    assert b.get(f"/api/servers/{sid}").status_code == 404
    assert b.post(f"/api/servers/{sid}/commands", json={"line": "say x"}, headers=H).status_code == 404
    assert b.delete(f"/api/servers/{sid}", headers=H).status_code == 404
    assert b.get("/api/servers").json()["servers"] == []


def test_telechargements(client, cfg):
    assert client.get("/api/downloads").status_code == 401
    assert client.get("/api/downloads/serveur").status_code == 401
    register(client)
    items = {d["id"]: d for d in client.get("/api/downloads").json()["downloads"]}
    assert items["serveur"]["available"] is False
    assert client.get("/api/downloads/serveur").status_code == 404

    (cfg.files_dir / "victory-server-windows.zip").write_bytes(b"PK\x03\x04essai")
    items = {d["id"]: d for d in client.get("/api/downloads").json()["downloads"]}
    assert items["serveur"]["available"] is True and items["serveur"]["size"] == 9
    r = client.get("/api/downloads/serveur")
    assert r.status_code == 200 and r.content == b"PK\x03\x04essai"
    assert "victory-server-windows.zip" in r.headers["content-disposition"]
    assert client.get("/api/downloads/../../vyron.db").status_code == 404


def test_commande_trop_vieille(client, cfg):
    register(client)
    r = client.post("/api/servers", json={"name": "S"}, headers=H).json()
    sid, key = r["server"]["id"], r["api_key"]
    client.post(f"/api/servers/{sid}/commands", json={"line": "kick Tommy"}, headers=H)
    con = dbmod.connect(cfg)
    con.execute("UPDATE commands SET created_at = created_at - 3600")
    con.close()
    r = client.post("/api/agent/heartbeat", json={}, headers={"Authorization": f"Bearer {key}"})
    assert r.json()["commands"] == []


def test_corps_trop_gros(client):
    r = client.post("/api/agent/heartbeat", content=b"x" * (1024 * 1024 + 1),
                    headers={"Authorization": "Bearer vyr_x", "Content-Type": "application/json"})
    assert r.status_code == 413
