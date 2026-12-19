"""API FastAPI de VeriLot 2.0 et service du frontend React compilé."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import blockchain, config, merkle, passeport, scellement, service


@asynccontextmanager
async def cycle_de_vie(application: FastAPI):
    service.initialiser()
    yield


app = FastAPI(
    title="VeriLot 2.0",
    version="2.0.0",
    description=(
        "Vérification de lots de données par preuves de Merkle, ancrage groupé sur "
        "blockchain locale, sceaux Ed25519 et passeports de preuve autonomes."
    ),
    lifespan=cycle_de_vie,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Gestion homogène des erreurs métier
# ---------------------------------------------------------------------------
@app.exception_handler(service.Introuvable)
async def _introuvable(request, exc: service.Introuvable):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(service.Conflit)
async def _conflit(request, exc: service.Conflit):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(service.Invalide)
async def _invalide(request, exc: service.Invalide):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(merkle.PreuveInvalide)
async def _preuve_invalide(request, exc: merkle.PreuveInvalide):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(passeport.PasseportInvalide)
async def _passeport_invalide(request, exc: passeport.PasseportInvalide):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


# ---------------------------------------------------------------------------
# Modèles
# ---------------------------------------------------------------------------
class DemandeEvaluation(BaseModel):
    feuille: str = Field(..., description="Feuille de Merkle en hexadécimal (64 caractères)")
    chemin: list[dict[str, Any]] = Field(default_factory=list)
    racineAttendue: str | None = None


# ---------------------------------------------------------------------------
# Santé et tableau de bord
# ---------------------------------------------------------------------------
@app.get("/api/sante", tags=["système"])
def sante() -> dict:
    return {
        "statut": "ok",
        "application": "VeriLot",
        "version": "2.0",
        "algorithmeHachage": "SHA-256",
        "signature": "Ed25519",
        "difficulte": config.difficulte_minage(),
        "clePublique": scellement.cle_publique_hex(),
        "heure": blockchain.maintenant_iso(),
    }


@app.get("/api/analytique", tags=["tableau de bord"])
def analytique() -> dict:
    return service.analytique()


# ---------------------------------------------------------------------------
# Lots et fichiers
# ---------------------------------------------------------------------------
@app.get("/api/lots", tags=["lots"])
def lister_lots() -> list[dict]:
    return service.lister_lots()


@app.post("/api/lots", status_code=201, tags=["lots"])
async def creer_lot(
    nom: str = Form(...),
    description: str = Form(""),
    fichiers: list[UploadFile] = File(...),
) -> dict:
    if not fichiers:
        raise service.Invalide("Ajoutez au moins un fichier au lot.")
    contenus: list[dict] = []
    for upload in fichiers:
        contenu = await upload.read()
        contenus.append(
            {
                "nom": upload.filename or "fichier",
                "type_mime": upload.content_type or "application/octet-stream",
                "contenu": contenu,
            }
        )
        await upload.close()
    return service.creer_lot(nom, description, contenus)


@app.get("/api/lots/{lot_id}", tags=["lots"])
def detail_lot(lot_id: int) -> dict:
    return service.detail_lot(lot_id)


@app.get("/api/lots/{lot_id}/fichiers/{fichier_id}/preuve", tags=["preuves"])
def preuve_fichier(lot_id: int, fichier_id: int) -> dict:
    return service.obtenir_preuve(lot_id, fichier_id)


@app.get("/api/lots/{lot_id}/fichiers/{fichier_id}/passeport", tags=["preuves"])
def passeport_fichier(lot_id: int, fichier_id: int) -> JSONResponse:
    document = service.construire_passeport(lot_id, fichier_id)
    nom_telechargement = f"passeport_verilot_lot{lot_id}_fichier{fichier_id}.json"
    return JSONResponse(
        content=document,
        headers={"Content-Disposition": f'attachment; filename="{nom_telechargement}"'},
    )


@app.post("/api/lots/{lot_id}/fichiers/{fichier_id}/verifier", tags=["preuves"])
async def verifier_fichier(
    lot_id: int, fichier_id: int, fichier: UploadFile = File(...)
) -> dict:
    contenu = await fichier.read()
    nom = fichier.filename or ""
    await fichier.close()
    return service.verifier_fichier(lot_id, fichier_id, contenu, nom_fichier=nom, source="interface")


@app.post("/api/preuves/evaluer", tags=["preuves"])
def evaluer_preuve(demande: DemandeEvaluation) -> dict:
    return service.evaluer_preuve_libre(demande.feuille, demande.chemin, demande.racineAttendue)


@app.post("/api/passeports/verifier", tags=["preuves"])
async def verifier_passeport(
    passeport_fichier: UploadFile = File(..., alias="passeport"),
    fichier: UploadFile = File(...),
) -> dict:
    brut = await passeport_fichier.read()
    contenu = await fichier.read()
    nom = fichier.filename or ""
    await passeport_fichier.close()
    await fichier.close()
    if len(brut) > 2_000_000:
        raise passeport.PasseportInvalide("Le passeport dépasse la taille maximale autorisée (2 Mo).")
    try:
        document = json.loads(brut.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise passeport.PasseportInvalide("Le fichier fourni n'est pas un JSON valide.") from exc
    return service.verifier_passeport(document, contenu, nom_fichier=nom, source="passeport")


# ---------------------------------------------------------------------------
# Blockchain
# ---------------------------------------------------------------------------
@app.get("/api/blockchain", tags=["blockchain"])
def blockchain_complete() -> dict:
    return service.lister_blockchain()


@app.get("/api/blockchain/verifier", tags=["blockchain"])
def verifier_chaine() -> dict:
    return service.auditer_chaine_service()


@app.post("/api/blockchain/miner", tags=["blockchain"])
def miner() -> dict:
    return service.miner_bloc()


# ---------------------------------------------------------------------------
# Journal et vérifications
# ---------------------------------------------------------------------------
@app.get("/api/journal", tags=["journal"])
def journal(limite: int = Query(80, ge=1, le=300)) -> list[dict]:
    return service.lister_activite(limite)


@app.get("/api/verifications", tags=["journal"])
def verifications(limite: int = Query(60, ge=1, le=300)) -> list[dict]:
    return service.lister_verifications(limite)


# ---------------------------------------------------------------------------
# Frontend React compilé (service en production locale)
# ---------------------------------------------------------------------------
from fastapi.responses import FileResponse

_dossier_frontend = config.dossier_frontend()
if (_dossier_frontend / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=str(_dossier_frontend / "assets")), name="assets")

    @app.get("/{chemin_complet:path}", include_in_schema=False)
    def spa_fallback(chemin_complet: str):
        candidat = (_dossier_frontend / chemin_complet).resolve()
        try:
            candidat.relative_to(_dossier_frontend.resolve())
        except ValueError:
            return FileResponse(_dossier_frontend / "index.html")
        if chemin_complet and candidat.is_file():
            return FileResponse(candidat)
        return FileResponse(_dossier_frontend / "index.html")
else:

    @app.get("/", include_in_schema=False)
    def racine_dev() -> dict:
        return {
            "message": "Frontend non compilé. Lancez « npm run build » dans frontend/ ou le serveur Vite.",
            "documentation": "/docs",
        }
