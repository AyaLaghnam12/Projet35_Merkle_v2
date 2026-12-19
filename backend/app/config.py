"""Configuration centrale de VeriLot 2.0."""
from __future__ import annotations

import os
from pathlib import Path

RACINE_BACKEND = Path(__file__).resolve().parent.parent


def dossier_donnees() -> Path:
    """Dossier de persistance, surchargeable pour les tests."""
    chemin = Path(os.environ.get("VERILOT_DATA_DIR", str(RACINE_BACKEND / "data")))
    chemin.mkdir(parents=True, exist_ok=True)
    return chemin


def chemin_base() -> Path:
    return dossier_donnees() / "verilot.db"


def chemin_cle_privee() -> Path:
    return dossier_donnees() / "autorite_ed25519.pem"


def difficulte_minage() -> int:
    return max(1, min(7, int(os.environ.get("VERILOT_DIFFICULTE", "4"))))


def dossier_frontend() -> Path:
    return Path(
        os.environ.get("VERILOT_FRONTEND_DIST", str(RACINE_BACKEND.parent / "frontend" / "dist"))
    )
