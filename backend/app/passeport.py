"""Passeport de preuve VeriLot : vérification autonome, sans base de données.

Le passeport contient tout ce qu'il faut pour vérifier hors ligne qu'un fichier
appartient à un lot, que la racine du lot est inscrite dans un bloc miné et que
ce bloc est scellé par la clé d'autorité Ed25519.
"""
from __future__ import annotations

from typing import Any

from . import blockchain, merkle, scellement

FORMAT_PASSEPORT = "verilot-passeport"
VERSION_PASSEPORT = 2

CHAMPS_LOT = ("id", "nom", "racine", "nombreFichiers")
CHAMPS_FICHIER = ("nom", "position", "taille", "empreinte", "feuille")
CHAMPS_BLOC = (
    "index",
    "timestamp",
    "previousHash",
    "merkleRootAncres",
    "nonce",
    "difficulte",
    "hash",
    "signature",
)
CHAMPS_TRANSACTION = ("lotId", "nomLot", "racineLot", "nombreFichiers", "txHash")
CHAMPS_ANCRAGE = ("bloc", "transaction", "preuveBloc", "indexAncre", "nombreAncres")


class PasseportInvalide(ValueError):
    """Le passeport est illisible ou incomplet."""


def valider_structure(passeport: Any) -> None:
    if not isinstance(passeport, dict):
        raise PasseportInvalide("Le passeport doit être un objet JSON.")
    if passeport.get("format") != FORMAT_PASSEPORT:
        raise PasseportInvalide("Format inconnu : « verilot-passeport » attendu.")
    if passeport.get("version") != VERSION_PASSEPORT:
        raise PasseportInvalide(f"Version de passeport non prise en charge (attendu {VERSION_PASSEPORT}).")
    lot = passeport.get("lot")
    fichier = passeport.get("fichier")
    preuve = passeport.get("preuve")
    ancrage = passeport.get("ancrage")
    autorite = passeport.get("autorite")
    if not isinstance(lot, dict):
        raise PasseportInvalide("Champ « lot » manquant ou invalide.")
    if not isinstance(fichier, dict):
        raise PasseportInvalide("Champ « fichier » manquant ou invalide.")
    if not isinstance(preuve, list):
        raise PasseportInvalide("Champ « preuve » manquant ou invalide.")
    if not isinstance(ancrage, dict):
        raise PasseportInvalide("Champ « ancrage » manquant ou invalide.")
    if not isinstance(autorite, dict) or not isinstance(autorite.get("clePublique"), str):
        raise PasseportInvalide("Champ « autorite.clePublique » manquant ou invalide.")
    for cle in CHAMPS_LOT:
        if cle not in lot:
            raise PasseportInvalide(f"Champ « lot.{cle} » manquant.")
    for cle in CHAMPS_FICHIER:
        if cle not in fichier:
            raise PasseportInvalide(f"Champ « fichier.{cle} » manquant.")
    for cle in CHAMPS_ANCRAGE:
        if cle not in ancrage:
            raise PasseportInvalide(f"Champ « ancrage.{cle} » manquant.")
    if not isinstance(ancrage.get("bloc"), dict):
        raise PasseportInvalide("Champ « ancrage.bloc » invalide.")
    if not isinstance(ancrage.get("transaction"), dict):
        raise PasseportInvalide("Champ « ancrage.transaction » invalide.")
    if not isinstance(ancrage.get("preuveBloc"), list):
        raise PasseportInvalide("Champ « ancrage.preuveBloc » invalide.")
    for cle in CHAMPS_BLOC:
        if cle not in ancrage["bloc"]:
            raise PasseportInvalide(f"Champ « ancrage.bloc.{cle} » manquant.")
    for cle in CHAMPS_TRANSACTION:
        if cle not in ancrage["transaction"]:
            raise PasseportInvalide(f"Champ « ancrage.transaction.{cle} » manquant.")


def _ajouter(
    controles: list[dict],
    cle: str,
    libelle: str,
    ok: bool,
    detail: str,
    valeurs: dict | None = None,
) -> None:
    entree: dict[str, Any] = {
        "cle": cle,
        "libelle": libelle,
        "statut": "ok" if ok else "echec",
        "detail": detail,
    }
    if valeurs:
        entree["valeurs"] = valeurs
    controles.append(entree)


def verifier_passeport_pur(
    passeport: dict,
    contenu: bytes,
    cle_publique_attendue: str | None = None,
) -> dict:
    """Vérifie un passeport contre le contenu d'un fichier, sans état serveur."""
    valider_structure(passeport)
    lot: dict = passeport["lot"]
    fichier: dict = passeport["fichier"]
    preuve: list = passeport["preuve"]
    ancrage: dict = passeport["ancrage"]
    bloc: dict = ancrage["bloc"]
    transaction: dict = ancrage["transaction"]
    autorite: dict = passeport["autorite"]

    controles: list[dict] = []
    empreinte = merkle.hacher_fichier(contenu)
    feuille = merkle.hacher_feuille(contenu)

    # 1. Empreinte standard du fichier
    empreinte_ok = empreinte == fichier.get("empreinte")
    _ajouter(
        controles,
        "empreinte",
        "Empreinte SHA 256 du fichier",
        empreinte_ok,
        "Empreinte identique à celle déclarée dans le passeport."
        if empreinte_ok
        else "Empreinte différente : le fichier a été modifié ou ne correspond pas.",
        {"calculee": empreinte, "attendue": str(fichier.get("empreinte", ""))},
    )

    # 2. Feuille de Merkle
    feuille_ok = feuille == fichier.get("feuille")
    _ajouter(
        controles,
        "feuille",
        "Feuille de Merkle",
        feuille_ok,
        "Feuille SHA256(0x00 || fichier) conforme."
        if feuille_ok
        else "La feuille recalculée diffère de la feuille déclarée.",
        {"calculee": feuille, "attendue": str(fichier.get("feuille", ""))},
    )

    # 3. Preuve d'inclusion du fichier dans le lot
    etapes_preuve: list[dict] = []
    racine_calculee = ""
    preuve_ok = False
    try:
        evaluation = merkle.evaluer_preuve(feuille, preuve, str(lot.get("racine", "")))
        etapes_preuve = evaluation["etapes"]
        racine_calculee = evaluation["racineCalculee"]
        preuve_ok = bool(evaluation["valide"])
        detail_preuve = (
            "La preuve reconstruit exactement la racine du lot."
            if preuve_ok
            else "La racine reconstruite diffère de la racine du lot."
        )
    except (merkle.PreuveInvalide, ValueError) as exc:
        detail_preuve = f"Preuve illisible : {exc}"
    _ajouter(
        controles,
        "preuve",
        "Preuve d'inclusion du fichier",
        preuve_ok,
        detail_preuve,
        {"calculee": racine_calculee, "attendue": str(lot.get("racine", ""))},
    )

    # 4. Transaction d'ancrage
    try:
        tx_recalcule = blockchain.calculer_tx_hash(transaction)
        tx_hash_ok = transaction.get("txHash") == tx_recalcule
        racine_lot_ok = transaction.get("racineLot") == lot.get("racine")
        lot_id_ok = transaction.get("lotId") == lot.get("id")
        transaction_ok = tx_hash_ok and racine_lot_ok and lot_id_ok
        if transaction_ok:
            detail_transaction = "Transaction d'ancrage cohérente avec la racine du lot."
        elif not tx_hash_ok:
            detail_transaction = "L'empreinte de la transaction d'ancrage est incohérente."
        elif not racine_lot_ok:
            detail_transaction = "La racine inscrite dans la transaction diffère de celle du lot."
        else:
            detail_transaction = "La transaction ne référence pas le bon lot."
    except Exception:
        tx_recalcule = ""
        transaction_ok = False
        detail_transaction = "Transaction d'ancrage illisible."
    _ajouter(
        controles,
        "transaction",
        "Transaction d'ancrage",
        transaction_ok,
        detail_transaction,
        {"txHash": tx_recalcule},
    )

    # 5. Preuve Merkle du bloc (transaction -> racine des ancrages)
    etapes_bloc: list[dict] = []
    racine_bloc_calculee = ""
    preuve_bloc_ok = False
    try:
        if not tx_recalcule:
            raise ValueError("transaction illisible")
        evaluation_bloc = merkle.evaluer_preuve(
            tx_recalcule,
            ancrage.get("preuveBloc", []),
            str(bloc.get("merkleRootAncres", "")),
        )
        etapes_bloc = evaluation_bloc["etapes"]
        racine_bloc_calculee = evaluation_bloc["racineCalculee"]
        preuve_bloc_ok = bool(evaluation_bloc["valide"])
        detail_bloc = (
            "La transaction d'ancrage rejoint la racine Merkle du bloc."
            if preuve_bloc_ok
            else "La transaction ne rejoint pas la racine Merkle du bloc."
        )
    except (merkle.PreuveInvalide, ValueError) as exc:
        detail_bloc = f"Preuve de bloc illisible : {exc}"
    _ajouter(
        controles,
        "preuveBloc",
        "Preuve Merkle du bloc",
        preuve_bloc_ok,
        detail_bloc,
        {"calculee": racine_bloc_calculee, "attendue": str(bloc.get("merkleRootAncres", ""))},
    )

    # 6. Consensus : hash d'en-tête et preuve de travail
    hash_bloc = str(bloc.get("hash", ""))
    consensus_ok = False
    try:
        hash_recalcule = blockchain.calculer_hash_bloc(
            bloc["index"],
            bloc["timestamp"],
            bloc["previousHash"],
            bloc["merkleRootAncres"],
            bloc["difficulte"],
            bloc["nonce"],
        )
        difficulte = bloc.get("difficulte")
        index_bloc = bloc.get("index")
        hash_ok = hash_recalcule == hash_bloc
        travail_ok = (
            isinstance(difficulte, int)
            and 1 <= difficulte <= 8
            and isinstance(hash_bloc, str)
            and hash_bloc.startswith("0" * difficulte)
        )
        index_ok = isinstance(index_bloc, int) and index_bloc >= 1
        consensus_ok = hash_ok and travail_ok and index_ok
        if consensus_ok:
            detail_consensus = (
                f"Bloc #{index_bloc} : en-tête SHA 256 conforme et {difficulte} zéros "
                "hexadécimaux vérifiés."
            )
        elif not hash_ok:
            detail_consensus = "Le hash du bloc ne correspond pas à son en-tête."
        elif not travail_ok:
            detail_consensus = "La preuve de travail annoncée n'est pas satisfaite."
        else:
            detail_consensus = "Un bloc d'ancrage ne peut pas être le bloc génésis."
    except Exception:
        hash_recalcule = ""
        detail_consensus = "En-tête de bloc illisible."
    _ajouter(
        controles,
        "consensus",
        "Preuve de travail du bloc",
        consensus_ok,
        detail_consensus,
        {"hashRecalcule": hash_recalcule, "hashDeclare": hash_bloc},
    )

    # 7. Sceau Ed25519
    cle_autorite = str(autorite.get("clePublique", ""))
    cle_verification = cle_publique_attendue or cle_autorite
    signature_ok = bool(hash_bloc) and scellement.verifier_signature(
        hash_bloc, str(bloc.get("signature", "")), cle_verification
    )
    epinglee = bool(cle_publique_attendue)
    if signature_ok and epinglee:
        detail_signature = "Signature Ed25519 valide pour la clé d'autorité épinglée."
    elif signature_ok:
        detail_signature = (
            "Signature Ed25519 valide avec la clé publique embarquée "
            "(épinglez la clé d'autorité pour une confiance hors ligne)."
        )
    elif epinglee and cle_autorite != cle_publique_attendue:
        detail_signature = "Clé d'autorité du passeport différente de la clé attendue."
    else:
        detail_signature = "Signature Ed25519 absente ou invalide."
    _ajouter(
        controles,
        "signature",
        "Sceau Ed25519 de l'autorité",
        signature_ok,
        detail_signature,
        {"cleUtilisee": cle_verification, "cleEmbarquee": cle_autorite},
    )

    valide = all(c["statut"] == "ok" for c in controles)
    if valide:
        resume = (
            f"Le fichier « {fichier.get('nom', '')} » appartient au lot "
            f"« {lot.get('nom', '')} » et sa preuve rejoint un ancrage scellé "
            f"dans le bloc #{bloc.get('index')}."
        )
    else:
        libelles = [c["libelle"] for c in controles if c["statut"] != "ok"]
        resume = "Contrôles en échec : " + " ; ".join(libelles) + "."

    return {
        "valide": valide,
        "verdict": "Preuve valide" if valide else "Preuve rejetée",
        "resume": resume,
        "controles": controles,
        "etapesPreuve": etapes_preuve,
        "etapesBloc": etapes_bloc,
        "racineCalculee": racine_calculee,
        "racineAttendue": str(lot.get("racine", "")),
        "racineBlocCalculee": racine_bloc_calculee,
        "racineBlocAttendue": str(bloc.get("merkleRootAncres", "")),
        "empreinteCalculee": empreinte,
        "empreinteAttendue": str(fichier.get("empreinte", "")),
        "feuilleCalculee": feuille,
        "feuilleAttendue": str(fichier.get("feuille", "")),
        "signatureEpinglee": epinglee,
        "lot": {
            "id": lot.get("id"),
            "nom": lot.get("nom", ""),
            "racine": lot.get("racine", ""),
            "nombreFichiers": lot.get("nombreFichiers"),
        },
        "fichier": {
            "nom": fichier.get("nom", ""),
            "position": fichier.get("position"),
            "taille": fichier.get("taille"),
        },
        "bloc": {
            "index": bloc.get("index"),
            "hash": bloc.get("hash"),
            "timestamp": bloc.get("timestamp"),
        },
    }
