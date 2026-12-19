"""Chaîne de blocs locale : ancrages groupés, preuve de travail et sceau Ed25519.

Chaque bloc regroupe plusieurs ancrages de lots. Les transactions d'ancrage
forment elles-mêmes un arbre de Merkle dont la racine est inscrite dans l'en-tête
du bloc : une double imbrication Merkle (fichiers -> lot -> ancrages -> bloc).
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

from . import config, merkle, scellement

HASH_GENESE = "0" * 64
RACINE_ANCRES_VIDE = merkle.sha256_hex(b"bloc\x00genese")
CHAMPS_ANCRE = ("lotId", "nomLot", "racineLot", "nombreFichiers")
CHAMPS_ENTETE = ("index", "timestamp", "previousHash", "merkleRootAncres", "difficulte", "nonce")


def maintenant_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def json_canonique(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def calculer_tx_hash(ancre: dict) -> str:
    charge = {cle: ancre.get(cle) for cle in CHAMPS_ANCRE}
    return merkle.sha256_hex(b"ancre\x00" + json_canonique(charge).encode("utf-8"))


def normaliser_ancre(ancre: dict) -> dict:
    normalisee = {cle: ancre[cle] for cle in CHAMPS_ANCRE}
    normalisee["txHash"] = calculer_tx_hash(normalisee)
    return normalisee


def racine_ancres(ancres: list[dict]) -> str:
    if not ancres:
        return RACINE_ANCRES_VIDE
    return merkle.racine_merkle([calculer_tx_hash(a) for a in ancres])


def preuve_ancres(ancres: list[dict], index: int) -> list[dict]:
    if not ancres:
        raise merkle.PreuveInvalide("Aucun ancrage dans ce bloc.")
    return merkle.generer_preuve([calculer_tx_hash(a) for a in ancres], index)


def calculer_hash_bloc(
    index: int,
    timestamp: str,
    previous_hash: str,
    merkle_root_ancres: str,
    difficulte: int,
    nonce: int,
) -> str:
    charge = {
        "index": index,
        "timestamp": timestamp,
        "previousHash": previous_hash,
        "merkleRootAncres": merkle_root_ancres,
        "difficulte": difficulte,
        "nonce": nonce,
    }
    return merkle.sha256_hex(b"bloc\x00" + json_canonique(charge).encode("utf-8"))


def miner_bloc(
    index: int,
    previous_hash: str,
    ancres: list[dict],
    difficulte: int | None = None,
    timestamp: str | None = None,
    nonce_depart: int = 0,
) -> dict:
    """Minage d'un bloc par recherche incrémentale de nonce."""
    difficulte = int(difficulte if difficulte is not None else config.difficulte_minage())
    timestamp = timestamp or maintenant_iso()
    ancres_normalisees = [normaliser_ancre(a) for a in ancres]
    racine = racine_ancres(ancres_normalisees)
    cible = "0" * difficulte
    nonce = nonce_depart
    debut = time.perf_counter()
    while True:
        empreinte = calculer_hash_bloc(
            index, timestamp, previous_hash, racine, difficulte, nonce
        )
        if empreinte.startswith(cible):
            break
        nonce += 1
    duree_ms = round((time.perf_counter() - debut) * 1000, 2)
    return {
        "index": index,
        "timestamp": timestamp,
        "previousHash": previous_hash,
        "merkleRootAncres": racine,
        "nonce": nonce,
        "difficulte": difficulte,
        "hash": empreinte,
        "signature": scellement.signer(empreinte),
        "ancres": ancres_normalisees,
        "tempsMinageMs": duree_ms,
    }


def _controle(controles: list[dict], cle: str, libelle: str, ok: bool, detail: str) -> None:
    controles.append(
        {
            "cle": cle,
            "libelle": libelle,
            "statut": "ok" if ok else "echec",
            "detail": detail,
        }
    )


def verifier_ancres(ancres: object) -> tuple[bool, str, str]:
    """Vérifie les transactions et la racine Merkle des ancrages d'un bloc."""
    if not isinstance(ancres, list):
        return False, "La liste des ancrages est illisible.", ""
    transactions_ok = True
    detail_transactions = f"{len(ancres)} transaction(s) d'ancrage cohérente(s)."
    for position, ancre in enumerate(ancres):
        if not isinstance(ancre, dict) or not all(cle in ancre for cle in CHAMPS_ANCRE):
            transactions_ok = False
            detail_transactions = f"Transaction {position + 1} incomplète."
            break
        attendu = calculer_tx_hash(ancre)
        if ancre.get("txHash") != attendu:
            transactions_ok = False
            detail_transactions = f"Transaction {position + 1} altérée : empreinte incohérente."
            break
    try:
        racine = racine_ancres(ancres)  # type: ignore[arg-type]
    except Exception:
        racine = ""
    return transactions_ok, detail_transactions, racine


def verifier_bloc(
    bloc: dict,
    precedent: dict | None = None,
    index_attendu: int | None = None,
    cle_publique: str | None = None,
) -> dict:
    """Contrôle tous les invariants d'un bloc, sans faire confiance aux données."""
    controles: list[dict] = []
    index = bloc.get("index")
    attendu_index = (
        index_attendu
        if index_attendu is not None
        else (precedent.get("index", -1) + 1 if isinstance(precedent, dict) else 0)
    )

    _controle(
        controles,
        "index",
        "Numérotation",
        isinstance(index, int) and index == attendu_index,
        f"Bloc #{index} à la position attendue."
        if isinstance(index, int) and index == attendu_index
        else f"Index {index} au lieu de {attendu_index}.",
    )

    lien_attendu = precedent.get("hash") if isinstance(precedent, dict) else HASH_GENESE
    lien_ok = bloc.get("previousHash") == lien_attendu
    _controle(
        controles,
        "precedent",
        "Chaînage",
        lien_ok,
        "Rattachement au bloc précédent vérifié."
        if lien_ok
        else "Le hash du bloc précédent ne correspond pas.",
    )

    ancres = bloc.get("ancres")
    transactions_ok, detail_transactions, racine_recalculee = verifier_ancres(ancres)
    _controle(controles, "ancres", "Transactions d'ancrage", transactions_ok, detail_transactions)
    if not isinstance(ancres, list):
        racine_recalculee = ""
    racine_ok = bool(racine_recalculee) and racine_recalculee == bloc.get("merkleRootAncres")
    if isinstance(index, int) and index == 0 and isinstance(ancres, list) and not ancres:
        racine_ok = bloc.get("merkleRootAncres") == RACINE_ANCRES_VIDE
        detail_racine = "Bloc génésis sans ancrage, racine conventionnelle vérifiée."
    else:
        detail_racine = (
            f"Racine Merkle des {len(ancres) if isinstance(ancres, list) else 0} ancrage(s) reconstruite."
            if racine_ok
            else "La racine Merkle des ancrages ne correspond pas aux transactions."
        )
    _controle(controles, "racineAncres", "Arbre des ancrages", racine_ok, detail_racine)

    try:
        hash_recalcule = calculer_hash_bloc(
            index,  # type: ignore[arg-type]
            bloc.get("timestamp"),  # type: ignore[arg-type]
            bloc.get("previousHash"),  # type: ignore[arg-type]
            bloc.get("merkleRootAncres"),  # type: ignore[arg-type]
            bloc.get("difficulte"),  # type: ignore[arg-type]
            bloc.get("nonce"),  # type: ignore[arg-type]
        )
    except Exception:
        hash_recalcule = ""
    hash_ok = bool(hash_recalcule) and hash_recalcule == bloc.get("hash")
    _controle(
        controles,
        "hash",
        "Empreinte du bloc",
        hash_ok,
        "En-tête SHA 256 recomposé et identique."
        if hash_ok
        else "Le hash recalculé diffère de l'en-tête enregistré.",
    )

    difficulte = bloc.get("difficulte")
    hash_stocke = bloc.get("hash")
    politique = config.difficulte_minage()
    travail_ok = (
        isinstance(difficulte, int)
        and difficulte >= politique
        and isinstance(hash_stocke, str)
        and hash_stocke.startswith("0" * difficulte)
        and hash_ok
    )
    if isinstance(difficulte, int) and difficulte < politique:
        detail_travail = f"Difficulté {difficulte} inférieure à la politique locale ({politique})."
    elif travail_ok:
        detail_travail = f"Preuve de travail vérifiée : {difficulte} zéros hexadécimaux en tête."
    else:
        detail_travail = "La preuve de travail ne satisfait pas la difficulté annoncée."
    _controle(controles, "travail", "Preuve de travail", travail_ok, detail_travail)

    signature_ok = isinstance(hash_stocke, str) and scellement.verifier_signature(
        hash_stocke, str(bloc.get("signature", "")), cle_publique
    )
    _controle(
        controles,
        "signature",
        "Sceau Ed25519",
        signature_ok,
        "Signature Ed25519 valide pour la clé d'autorité."
        if signature_ok
        else "Signature Ed25519 absente ou invalide.",
    )

    return {
        "index": index,
        "hash": hash_stocke,
        "valide": all(c["statut"] == "ok" for c in controles),
        "controles": controles,
    }


def auditer_chaine(blocs: list[dict], cle_publique: str | None = None) -> dict:
    """Audit complet de la chaîne, bloc par bloc et maillon par maillon."""
    resultats: list[dict] = []
    precedent: dict | None = None
    erreurs: list[str] = []
    for position, bloc in enumerate(blocs):
        resultat = verifier_bloc(bloc, precedent, index_attendu=position, cle_publique=cle_publique)
        resultats.append(resultat)
        for controle in resultat["controles"]:
            if controle["statut"] != "ok":
                erreurs.append(f"Bloc #{bloc.get('index')} : {controle['detail']}")
        precedent = bloc
    if not blocs:
        erreurs.append("La chaîne ne contient aucun bloc.")
    valide = bool(blocs) and all(r["valide"] for r in resultats)
    return {
        "valide": valide,
        "nombreBlocs": len(blocs),
        "hauteur": (max((b.get("index", 0) for b in blocs), default=0)),
        "blocs": resultats,
        "erreurs": erreurs,
    }
