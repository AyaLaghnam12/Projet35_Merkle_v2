# VeriLot 2.0

VeriLot 2.0 est une plateforme de vérification de lots de données par preuves de Merkle, avec ancrage groupé sur blockchain locale, sceaux Ed25519 et passeports de preuve vérifiables hors ligne.

## Ce que la plateforme apporte

- Empreintes SHA 256 des fichiers et construction d'un arbre de Merkle (séparation de domaine `0x00` feuille, `0x01` nœud).
- Ancrage groupé des lots en attente dans un même bloc miné (preuve de travail).
- Arbre de Merkle des transactions d'ancrage inscrit dans l'en-tête du bloc (double niveau de preuve).
- Signature Ed25519 de chaque bloc par une autorité locale.
- Audit d'intégrité de la chaîne (index, chaînage, transactions, racine des ancrages, hash, preuve de travail, signature).
- Passeport de preuve JSON autonome, vérifiable dans l'interface ou hors ligne en ligne de commande.
- Détection des doublons de contenu, tableau de bord analytique, journal d'activité, labo d'altération de preuve.

## Architecture

- `backend/` : API FastAPI, logique Merkle/blockchain, SQLite, tests pytest.
- `frontend/` : interface React (Vite).

## Lancer la plateforme

### Backend

```bash
cd backend
python3 -m venv .venv          # ou uv venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/seed_demo.py --reset
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Frontend (développement)

```bash
cd frontend
npm install
npm run dev
```

Le proxy Vite redirige `/api` vers `http://127.0.0.1:8000`.

### Production locale

```bash
cd frontend && npm run build
cd ../backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Le backend sert automatiquement `frontend/dist` quand il est présent.

## Tests

```bash
cd backend
.venv/bin/python -m pytest -q
```

## Vérification hors ligne d'un passeport

```bash
cd backend
.venv/bin/python -m app verifier-passeport chemin/vers/passeport.json chemin/vers/fichier
```

Option utile : `--cle-publique <hex>` pour épingler la clé d'autorité.

## API

- `GET /api/sante`
- `GET /api/analytique`
- `GET /api/lots` / `POST /api/lots` / `GET /api/lots/{id}`
- `GET /api/lots/{lot_id}/fichiers/{fichier_id}/preuve`
- `GET /api/lots/{lot_id}/fichiers/{fichier_id}/passeport`
- `POST /api/lots/{lot_id}/fichiers/{fichier_id}/verifier`
- `POST /api/preuves/evaluer`
- `POST /api/passeports/verifier`
- `GET /api/blockchain` / `POST /api/blockchain/miner` / `GET /api/blockchain/verifier`
- `GET /api/journal` / `GET /api/verifications`

## Remarque

La blockchain est une simulation locale pédagogique : preuve de travail, chaînage SHA 256, arbre de Merkle des ancrages et signature Ed25519, sans réseau distribué ni cryptomonnaie.
