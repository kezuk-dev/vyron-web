# Vyron : le site de victory-DLSS4

Un compte, les téléchargements (l'installateur et le serveur), et un panel pour gérer ses serveurs
victory-server depuis le web, reliés par une clé API.

```
api/index.py       le point d'entrée de l'API sur Vercel
vyron_api/         l'API en Python (FastAPI) : SQLite sur un PC, Postgres en ligne
web/               le site en React (Vite + TypeScript)
tests/             les essais de l'API (pytest)
installateur/      Vyron-Installateur.exe (C#/WPF, compilé par le csc de Windows)
serveur/           ce qui accompagne victory-server.exe dans son zip
construire.ps1     construit l'installateur, le zip du serveur et le site
publier-fichiers.py  met l'installateur et le zip du serveur dans le stockage du site en ligne
lancer-api.ps1     lance l'API (et le site) sur ce PC
vercel.json        la mise en ligne sur Vercel
```

Côté serveur de jeu (dépôt `victory-DLSS4`) : `apps/victory-server/src/vyron.rs` et les réglages
`vyron-url` / `vyron-key` de `server.properties`.

## En ligne : Vercel + Supabase

Vercel construit le site (`web/dist`, servi par son CDN) et fait de `api/index.py` une fonction Python
qui répond à tout `/api/*`. Une fonction n'a pas de disque : les comptes et les serveurs vont dans
Postgres, les fichiers à télécharger dans le stockage, les deux chez Supabase (gratuit pour commencer).

1. Sur Vercel, importer le dépôt `kezuk-dev/vyron-web` (rien à régler : `vercel.json` dit tout).
2. Dans le projet Vercel, **Storage → Supabase** : il crée la base et ajoute ses variables au projet
   (`POSTGRES_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`…). Redéployer.
3. `https://<le-site>/api/health` doit dire `"base": "postgres"` et `"fichiers": "supabase"`.
   Les tables se créent seules au premier appel.
4. Les fichiers à télécharger, depuis ce PC :

   ```powershell
   npx vercel link
   npx vercel env pull .env.local
   .venv\Scripts\python.exe publier-fichiers.py
   ```

   Ils vont dans le compartiment privé `vyron-fichiers` ; le site donne un lien signé de 2 minutes à
   qui est connecté. `.env.local` contient la clé de service de Supabase : il reste hors de git.

Chaque push sur `main` remet le site en ligne. Les réglages, en variables d'environnement :

| Variable | Pour |
|---|---|
| `POSTGRES_URL` (ou `DATABASE_URL`, `VYRON_DATABASE_URL`) | la base ; sans elle, SQLite |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` (ou `SUPABASE_SECRET_KEY`) | le stockage des fichiers ; sans eux, le dossier `fichiers` |
| `VYRON_BUCKET` | le compartiment (`vyron-fichiers`) |
| `VYRON_DEPOT_GITHUB` | le dépôt dont le site montre la dernière version (`kezuk-dev/victory-DLSS4`) |
| `VYRON_INTERVALLE_REPOS` | les secondes entre deux appels d'un serveur dont personne ne regarde la page (15) |

Sans Postgres, l'API tourne quand même sur Vercel, mais sur une base SQLite dans `/tmp` qui s'efface :
`/api/health` dit alors `"base": "temporaire"`.

## Sur ce PC

```powershell
powershell -ExecutionPolicy Bypass -File construire.ps1
powershell -ExecutionPolicy Bypass -File lancer-api.ps1
```

Puis http://127.0.0.1:8000. La première fois, `lancer-api.ps1` crée `.venv` et y installe les paquets
(Python 3.10 ou plus). La base est `vyron.db` (SQLite) et les téléchargements viennent du dossier
`fichiers`, où `construire.ps1` met `Vyron-Installateur.exe` et `victory-server-windows.zip`.
`construire.ps1` prend le dépôt `victory-DLSS4` à côté de `vyron-web` ; ailleurs : `-Depot D:\victory-DLSS4`.

Pour travailler sur le site avec rechargement à chaud : l'API d'un côté (`lancer-api.ps1`), et
`npm run dev` dans `web` (http://localhost:5173 ; `/api` va à l'API).

Les essais : `.venv\Scripts\python.exe -m pytest -q`. Sur Postgres plutôt que SQLite, chacun dans un
schéma à part qui est effacé ensuite : `$env:VYRON_ESSAI_POSTGRES = '<adresse postgres>'` avant.
Côté serveur : `cargo test -p victory-server` dans `victory-DLSS4`.

## Comment ça marche

**Comptes.** Pseudo, e-mail, mot de passe (haché avec scrypt). La session est un cookie `httpOnly`
de 30 jours ; seule son empreinte est gardée en base. Les appels du site qui changent quelque chose
portent l'en-tête `X-Vyron: 1`, qu'un autre site ne peut pas ajouter. Les connexions ratées et les
inscriptions sont limitées à 10 par adresse et par 10 minutes (compté en base, donc entre toutes les
instances).

**Téléchargements.** Réservés aux comptes : `GET /api/downloads/installateur` et
`GET /api/downloads/serveur`.

**Clés API et panel.** Dans le panel, « Créer sa clé » fait une clé `vyr_…` montrée une seule fois
(seule son empreinte SHA-256 est gardée). Le serveur la met dans `server.properties` avec
`vyron-url=https://<le-site>` et appelle `POST /api/agent/heartbeat` avec
`Authorization: Bearer vyr_…` :

```json
{ "version": "0.1.0", "name": "motd", "port": 7777, "max": 8, "uptime": 120.5,
  "players": [{ "id": 1, "name": "Tommy", "x": 1.5, "y": 2, "z": 3, "heading": 0, "vehicle": false }],
  "extensions": ["roleplay"], "log": ["[12:00:00] ..."] }
```

La réponse donne les commandes tapées dans le panel depuis l'appel d'avant, et quand rappeler :
toutes les 3 secondes si quelqu'un regarde la page du serveur dans le panel (dans la dernière
minute), toutes les 15 sinon.

```json
{ "ok": true, "server": { "id": 1, "name": "Mon serveur" }, "interval": 3,
  "commands": [{ "id": 4, "line": "say bonjour" }] }
```

Le serveur les exécute comme si elles étaient tapées dans sa console, sauf `stop`. Une commande qui
n'a pas été remise au serveur en 5 minutes ne l'est plus. Un serveur est « en ligne » s'il a appelé
dans les 45 dernières secondes.

**L'installateur.** Il prend la dernière release de `kezuk-dev/victory-DLSS4` (le `.zip` joint
dont le nom contient « windows », sinon le zip des sources) ; sans release, le dernier commit de la
branche par défaut. Il copie tout dans le dossier choisi et écrit `game_dir` dans `victory.toml` :
c'est le dossier de la copie du jeu de la personne, qui doit contenir `game_scarlett_master.exe`.
Le jeu n'est jamais téléchargé ni copié. Relancé plus tard, il met à jour la même installation.

Tant que le dépôt n'a pas de release avec `victory.exe` déjà construit, le premier lancement
construit la couche sur le PC du joueur : il lui faut Rust et les Build Tools de Visual Studio.
`construire.ps1 -Release` fait `release\victory-dlss4-windows.zip` (les sources de HEAD et
`victory.exe` construit depuis HEAD pour tout PC avec AVX2), à joindre à une release GitHub.

Sans fenêtre, pour un essai :

```powershell
Vyron-Installateur.exe --auto --dossier D:\essai\victory-DLSS4 --jeu D:\MaCopie --journal D:\essai\journal.txt
```
