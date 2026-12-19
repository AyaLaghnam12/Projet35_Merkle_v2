"""Arbre de Merkle et preuves d'inclusion (SHA 256, séparation de domaine).

Conventions :
  empreinte fichier : SHA256(contenu)
  feuille Merkle     : SHA256(0x00 || contenu)
  noeud interne      : SHA256(0x01 || gauche || droite)
  feuille dupliquée  : le dernier noeud est dupliqué lorsque le niveau est impair
"""
from __future__ import annotations

import hashlib
from typing import Iterable, Sequence

PREFIXE_FEUILLE = b"\x00"
PREFIXE_NOEUD = b"\x01"


class PreuveInvalide(ValueError):
    """Erreur de format dans une preuve ou une empreinte."""


def sha256_hex(donnees: bytes) -> str:
    return hashlib.sha256(donnees).hexdigest()


def hacher_fichier(contenu: bytes) -> str:
    """Empreinte standard SHA 256 du contenu d'un fichier."""
    return sha256_hex(contenu)


def hacher_feuille(contenu: bytes) -> str:
    """Feuille Merkle : SHA256(0x00 || contenu)."""
    return sha256_hex(PREFIXE_FEUILLE + contenu)


def hacher_noeud(gauche_hex: str, droite_hex: str) -> str:
    """Noeud interne : SHA256(0x01 || gauche || droite)."""
    try:
        gauche = bytes.fromhex(gauche_hex)
        droite = bytes.fromhex(droite_hex)
    except (TypeError, ValueError) as exc:
        raise PreuveInvalide("Noeud Merkle invalide : hexadécimal attendu.") from exc
    if len(gauche) != 32 or len(droite) != 32:
        raise PreuveInvalide("Noeud Merkle invalide : 32 octets attendus par enfant.")
    return sha256_hex(PREFIXE_NOEUD + gauche + droite)


def _valider_feuille(feuille_hex: str) -> str:
    if not isinstance(feuille_hex, str) or len(feuille_hex) != 64:
        raise PreuveInvalide("Feuille Merkle invalide : 64 caractères hexadécimaux attendus.")
    try:
        bytes.fromhex(feuille_hex)
    except ValueError as exc:
        raise PreuveInvalide("Feuille Merkle invalide : hexadécimal attendu.") from exc
    return feuille_hex.lower()


def construire_niveaux(feuilles: Sequence[str]) -> list[list[dict]]:
    """Construit tous les niveaux de l'arbre, du bas (feuilles) vers la racine.

    Chaque entrée est {"hash": str, "duplique": bool}. Les copies du dernier
    noeud rendu impair sont marquées "duplique": True pour l'affichage.
    """
    if not feuilles:
        raise PreuveInvalide("Au moins une feuille est requise pour construire l'arbre.")
    niveau = [{"hash": _valider_feuille(f), "duplique": False} for f in feuilles]
    niveaux: list[list[dict]] = [niveau]
    while len(niveau) > 1:
        if len(niveau) % 2 == 1:
            niveau = niveau + [{"hash": niveau[-1]["hash"], "duplique": True}]
            niveaux[-1] = niveau
        parents = []
        for i in range(0, len(niveau), 2):
            parents.append(
                {
                    "hash": hacher_noeud(niveau[i]["hash"], niveau[i + 1]["hash"]),
                    "duplique": False,
                }
            )
        niveaux.append(parents)
        niveau = parents
    return niveaux


def racine_merkle(feuilles: Sequence[str]) -> str:
    return construire_niveaux(feuilles)[-1][0]["hash"]


def generer_preuve(feuilles: Sequence[str], index: int) -> list[dict]:
    """Chemin de frères permettant de reconstruire la racine depuis la feuille."""
    if not isinstance(index, int) or index < 0 or index >= len(feuilles):
        raise PreuveInvalide("Position de feuille hors de l'arbre.")
    niveaux = construire_niveaux(feuilles)
    courant = index
    chemin: list[dict] = []
    for niveau in niveaux[:-1]:
        frere_index = courant ^ 1
        frere = niveau[frere_index] if frere_index < len(niveau) else niveau[courant]
        position = "gauche" if courant % 2 == 1 else "droite"
        chemin.append({"position": position, "hash": frere["hash"]})
        courant //= 2
    return chemin


def evaluer_preuve(
    feuille_hex: str, chemin: Iterable[dict], racine_attendue: str | None = None
) -> dict:
    """Rejoue une preuve d'inclusion et détaille chaque étape de hachage."""
    courant = _valider_feuille(feuille_hex)
    feuille_depart = courant
    etapes: list[dict] = []
    if isinstance(chemin, (str, bytes, dict)) or chemin is None:
        raise PreuveInvalide("La preuve doit être une liste d'étapes.")
    chemin_liste = list(chemin)
    for position_index, etape in enumerate(chemin_liste):
        if not isinstance(etape, dict):
            raise PreuveInvalide(f"Étape {position_index + 1} invalide.")
        position = etape.get("position")
        frere = _valider_feuille(etape.get("hash"))
        if position == "gauche":
            gauche, droite = frere, courant
        elif position == "droite":
            gauche, droite = courant, frere
        else:
            raise PreuveInvalide(
                f"Étape {position_index + 1} invalide : position 'gauche' ou 'droite' attendue."
            )
        sortie = hacher_noeud(gauche, droite)
        etapes.append(
            {
                "position": position,
                "frere": frere,
                "entreeGauche": gauche,
                "entreeDroite": droite,
                "sortie": sortie,
            }
        )
        courant = sortie

    resultat = {
        "feuilleDepart": feuille_depart,
        "racineCalculee": courant,
        "profondeur": len(chemin_liste),
        "etapes": etapes,
    }
    if racine_attendue is not None:
        attendue = _valider_feuille(racine_attendue)
        resultat["racineAttendue"] = attendue
        resultat["valide"] = courant == attendue
    return resultat


def verifier_preuve(feuille_hex: str, chemin: Iterable[dict], racine_attendue: str) -> bool:
    return bool(evaluer_preuve(feuille_hex, chemin, racine_attendue).get("valide"))
