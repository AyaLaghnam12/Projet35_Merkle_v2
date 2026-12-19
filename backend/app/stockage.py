"""Persistance SQLite : lots, fichiers, blocs, vérifications et journal."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS lots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    cree_le TEXT NOT NULL,
    racine TEXT NOT NULL,
    nombre_fichiers INTEGER NOT NULL,
    taille_totale INTEGER NOT NULL,
    statut TEXT NOT NULL DEFAULT 'en_attente',
    bloc_index INTEGER
);

CREATE TABLE IF NOT EXISTS fichiers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL REFERENCES lots(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    nom TEXT NOT NULL,
    taille INTEGER NOT NULL,
    type_mime TEXT NOT NULL DEFAULT '',
    empreinte TEXT NOT NULL,
    feuille TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS blocs (
    idx INTEGER PRIMARY KEY,
    timestamp TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    merkle_root TEXT NOT NULL,
    nonce INTEGER NOT NULL,
    difficulte INTEGER NOT NULL,
    hash TEXT NOT NULL,
    signature TEXT NOT NULL,
    ancres_json TEXT NOT NULL,
    temps_minage_ms REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS verifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cree_le TEXT NOT NULL,
    lot_id INTEGER,
    fichier_id INTEGER,
    nom_fichier TEXT NOT NULL DEFAULT '',
    resultat TEXT NOT NULL,
    source TEXT NOT NULL,
    empreinte_calculee TEXT NOT NULL DEFAULT '',
    empreinte_attendue TEXT NOT NULL DEFAULT '',
    racine_calculee TEXT NOT NULL DEFAULT '',
    racine_attendue TEXT NOT NULL DEFAULT '',
    controles_json TEXT NOT NULL DEFAULT '[]',
    etapes_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS activite (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cree_le TEXT NOT NULL,
    type TEXT NOT NULL,
    titre TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    meta_json TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_fichiers_lot ON fichiers(lot_id);
CREATE INDEX IF NOT EXISTS idx_fichiers_empreinte ON fichiers(empreinte);
CREATE INDEX IF NOT EXISTS idx_verifications_cree ON verifications(cree_le);
CREATE INDEX IF NOT EXISTS idx_activite_cree ON activite(cree_le);
"""


def initialiser_schema() -> None:
    with base() as conn:
        conn.executescript(SCHEMA)


@contextmanager
def base() -> Iterator[sqlite3.Connection]:
    """Connexion courte durée, commit automatique et rollback en cas d'erreur."""
    conn = sqlite3.connect(str(config.chemin_base()), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
