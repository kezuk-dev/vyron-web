"""Met les fichiers construits par construire.ps1 (dossier fichiers) dans le stockage Supabase du site en ligne.

    vercel env pull .env.local          (une fois : les clés du projet Vercel, gardées hors de git)
    .venv\\Scripts\\python publier-fichiers.py

Le compartiment (« bucket ») est privé : le site donne un lien signé de 2 minutes à qui est connecté.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))


def charger_env() -> None:
    """Les variables de .env.local et .env (celles déjà dans l'environnement passent avant)."""
    for nom in (".env.local", ".env"):
        fichier = ICI / nom
        if not fichier.is_file():
            continue
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if not ligne or ligne.startswith("#") or "=" not in ligne:
                continue
            cle, valeur = ligne.split("=", 1)
            valeur = valeur.strip()
            if len(valeur) >= 2 and valeur[0] == valeur[-1] and valeur[0] in "\"'":
                valeur = valeur[1:-1]
            os.environ.setdefault(cle.strip(), valeur)


def main() -> int:
    charger_env()
    from vyron_api.config import Settings
    from vyron_api.downloads import FILES, Storage

    s = Settings()
    if not s.storage:
        print("Pas de SUPABASE_URL et SUPABASE_SERVICE_ROLE_KEY (ou SUPABASE_SECRET_KEY) : lance d'abord "
              "« vercel env pull .env.local ».")
        return 1
    store = Storage(s)
    store.ensure_bucket()
    publies = 0
    for f in FILES:
        chemin = s.files_dir / f["file"]
        if not chemin.is_file():
            print(f"absent, pas publié : {chemin} (construire.ps1 le fait)")
            continue
        donnees = chemin.read_bytes()
        store.upload(f["file"], donnees)
        publies += 1
        print(f"publié : {f['file']} ({len(donnees) / 1e6:.1f} Mo) dans « {s.bucket} »")
    print(f"{publies} fichier(s). Le site les montre d'ici une minute.")
    return 0 if publies else 1


if __name__ == "__main__":
    sys.exit(main())
