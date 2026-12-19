import sys
from pathlib import Path

import pytest

RACINE_BACKEND = Path(__file__).resolve().parents[1]
if str(RACINE_BACKEND) not in sys.path:
    sys.path.insert(0, str(RACINE_BACKEND))


@pytest.fixture(autouse=True)
def environnement_isole(tmp_path, monkeypatch):
    """Chaque test dispose de son propre dossier de données et d'une difficulté rapide."""
    monkeypatch.setenv("VERILOT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("VERILOT_DIFFICULTE", "3")
    yield


@pytest.fixture()
def client(environnement_isole):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
