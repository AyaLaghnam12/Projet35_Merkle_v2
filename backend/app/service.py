"""Logique métier de VeriLot 2.0 : lots, preuves, ancrage, passeports, audit."""
from __future__ import annotations

import json
import math
import threading
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from . import blockchain, config, merkle, passeport, scellement, stockage


class Introuvable(ValueError):
    """Ressource absente."""


class Conflit(ValueError):
    """Opération impossible dans l'état courant."""


class Invalide(ValueError):
    """Données fournies invalides."""


_VERROU_MINAGE = threading.Lock()
_JOURS_COURTS = ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim.")


# ---------------------------------------------------------------------------
# Initialisation et conversions
# ---------------------------------------------------------------------------
def initialiser() -> None:
    """Prépare le schéma SQLite et mine le bloc génésis s'il n'existe pas."""
    stockage.initialiser_schema()
    with _VERROU_MINAGE:
        with stockage.base() as conn:
            existe = conn.execute("SELECT COUNT(*) AS c FROM blocs").fetchone()["c"]
            if existe:
                return
            bloc = blockchain.miner_bloc(
                0, blockchain.HASH_GENESE, [], difficulte=config.difficulte_minage()
            )
            _inserer_bloc(conn, bloc)
            _journaliser(
                conn,
                "genese",
                "Bloc génésis scellé",
                f"Chaîne initialisée avec une difficulté de {bloc['difficulte']} zéros hexadécimaux.",
                {"index": 0, "hash": bloc["hash"]},
            )


def _lot_depuis_ligne(ligne) -> dict:
    cles = ligne.keys() if hasattr(ligne, "keys") else []
    lot = {
        "id": ligne["id"],
        "nom": ligne["nom"],
        "description": ligne["description"],
        "creeLe": ligne["cree_le"],
        "racine": ligne["racine"],
        "nombreFichiers": ligne["nombre_fichiers"],
        "tailleTotale": ligne["taille_totale"],
        "statut": ligne["statut"],
        "blocIndex": ligne["bloc_index"],
    }
    if "bloc_hash" in cles:
        lot["blocHash"] = ligne["bloc_hash"]
    if "bloc_timestamp" in cles:
        lot["blocTimestamp"] = ligne["bloc_timestamp"]
    return lot


def _fichier_depuis_ligne(ligne) -> dict:
    return {
        "id": ligne["id"],
        "lotId": ligne["lot_id"],
        "position": ligne["position"],
        "nom": ligne["nom"],
        "taille": ligne["taille"],
        "typeMime": ligne["type_mime"],
        "empreinte": ligne["empreinte"],
        "feuille": ligne["feuille"],
    }


def _bloc_depuis_ligne(ligne) -> dict:
    return {
        "index": ligne["idx"],
        "timestamp": ligne["timestamp"],
        "previousHash": ligne["previous_hash"],
        "merkleRootAncres": ligne["merkle_root"],
        "nonce": ligne["nonce"],
        "difficulte": ligne["difficulte"],
        "hash": ligne["hash"],
        "signature": ligne["signature"],
        "ancres": json.loads(ligne["ancres_json"]),
        "tempsMinageMs": ligne["temps_minage_ms"],
    }


def _inserer_bloc(conn, bloc: dict) -> None:
    conn.execute(
        """
        INSERT INTO blocs (idx, timestamp, previous_hash, merkle_root, nonce, difficulte,
                           hash, signature, ancres_json, temps_minage_ms)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            bloc["index"],
            bloc["timestamp"],
            bloc["previousHash"],
            bloc["merkleRootAncres"],
            bloc["nonce"],
            bloc["difficulte"],
            bloc["hash"],
            bloc["signature"],
            json.dumps(bloc["ancres"], ensure_ascii=False),
            bloc.get("tempsMinageMs", 0.0),
        ),
    )


def _journaliser(conn, type_: str, titre: str, detail: str = "", meta: dict | None = None, cree_le: str | None = None) -> None:
    conn.execute(
        "INSERT INTO activite (cree_le, type, titre, detail, meta_json) VALUES (?, ?, ?, ?, ?)",
        (
            cree_le or blockchain.maintenant_iso(),
            type_,
            titre,
            detail,
            json.dumps(meta or {}, ensure_ascii=False),
        ),
    )


def _charger_blocs(conn) -> list[dict]:
    lignes = conn.execute("SELECT * FROM blocs ORDER BY idx ASC").fetchall()
    return [_bloc_depuis_ligne(ligne) for ligne in lignes]


def _ligne_lot(conn, lot_id: int):
    ligne = conn.execute(
        """
        SELECT l.*, b.hash AS bloc_hash, b.timestamp AS bloc_timestamp
        FROM lots l LEFT JOIN blocs b ON b.idx = l.bloc_index
        WHERE l.id = ?
        """,
        (lot_id,),
    ).fetchone()
    if ligne is None:
        raise Introuvable("Lot introuvable.")
    return ligne


def _ligne_fichier(conn, lot_id: int, fichier_id: int):
    ligne = conn.execute(
        "SELECT * FROM fichiers WHERE id = ? AND lot_id = ?", (fichier_id, lot_id)
    ).fetchone()
    if ligne is None:
        raise Introuvable("Fichier introuvable dans ce lot.")
    return ligne


def _doublons_par_fichier(conn) -> dict[int, list[dict]]:
    """Détecte les contenus identiques (même empreinte SHA 256) entre fichiers."""
    lignes = conn.execute(
        """
        SELECT f.id, f.lot_id, f.nom, f.empreinte, l.nom AS lot_nom
        FROM fichiers f JOIN lots l ON l.id = f.lot_id
        ORDER BY f.id ASC
        """
    ).fetchall()
    groupes: dict[str, list[dict]] = defaultdict(list)
    for ligne in lignes:
        groupes[ligne["empreinte"]].append(
            {
                "fichierId": ligne["id"],
                "lotId": ligne["lot_id"],
                "nom": ligne["nom"],
                "lotNom": ligne["lot_nom"],
            }
        )
    resultat: dict[int, list[dict]] = {}
    for membres in groupes.values():
        if len(membres) < 2:
            continue
        for membre in membres:
            resultat[membre["fichierId"]] = [
                {
                    "fichierId": autre["fichierId"],
                    "lotId": autre["lotId"],
                    "nom": autre["nom"],
                    "lotNom": autre["lotNom"],
                    "memeLot": autre["lotId"] == membre["lotId"],
                }
                for autre in membres
                if autre["fichierId"] != membre["fichierId"]
            ]
    return resultat


def _ancrage_pour_lot(conn, lot_ligne) -> dict | None:
    if lot_ligne["bloc_index"] is None:
        return None
    ligne_bloc = conn.execute("SELECT * FROM blocs WHERE idx = ?", (lot_ligne["bloc_index"],)).fetchone()
    if ligne_bloc is None:
        return None
    bloc = _bloc_depuis_ligne(ligne_bloc)
    ancres = bloc["ancres"]
    position = next((i for i, a in enumerate(ancres) if a.get("lotId") == lot_ligne["id"]), None)
    if position is None:
        return None
    ancre = ancres[position]
    return {
        "blocIndex": bloc["index"],
        "blocHash": bloc["hash"],
        "blocTimestamp": bloc["timestamp"],
        "previousHash": bloc["previousHash"],
        "merkleRootAncres": bloc["merkleRootAncres"],
        "nonce": bloc["nonce"],
        "difficulte": bloc["difficulte"],
        "signature": bloc["signature"],
        "indexAncre": position,
        "nombreAncres": len(ancres),
        "transaction": ancre,
        "txHash": ancre["txHash"],
        "preuveBloc": blockchain.preuve_ancres(ancres, position),
    }


# ---------------------------------------------------------------------------
# Lots
# ---------------------------------------------------------------------------
def _construire_detail_lot(conn, lot_id: int) -> dict:
    lot_ligne = _ligne_lot(conn, lot_id)
    lot = _lot_depuis_ligne(lot_ligne)
    fichiers_lignes = conn.execute(
        "SELECT * FROM fichiers WHERE lot_id = ? ORDER BY position ASC, id ASC", (lot_id,)
    ).fetchall()
    doublons_map = _doublons_par_fichier(conn)
    fichiers = []
    for ligne in fichiers_lignes:
        fichier = _fichier_depuis_ligne(ligne)
        fichier["doublon"] = fichier["id"] in doublons_map
        fichier["doublons"] = doublons_map.get(fichier["id"], [])
        fichiers.append(fichier)

    paires_vues: set[tuple[int, int]] = set()
    doublons: list[dict] = []
    for fichier in fichiers:
        for autre in fichier["doublons"]:
            cle = tuple(sorted((fichier["id"], autre["fichierId"])))
            if cle in paires_vues:
                continue
            paires_vues.add(cle)
            doublons.append(
                {
                    "fichierId": fichier["id"],
                    "nom": fichier["nom"],
                    "autreFichierId": autre["fichierId"],
                    "autreNom": autre["nom"],
                    "autreLotId": autre["lotId"],
                    "autreLotNom": autre["lotNom"],
                    "memeLot": autre["memeLot"],
                }
            )

    niveaux = merkle.construire_niveaux([f["feuille"] for f in fichiers])
    ancrage = _ancrage_pour_lot(conn, lot_ligne)
    return {
        "lot": lot,
        "fichiers": fichiers,
        "arbre": {
            "niveaux": niveaux,
            "racine": niveaux[-1][0]["hash"],
            "profondeur": len(niveaux) - 1,
            "nombreFeuilles": len(fichiers),
        },
        "ancrage": ancrage,
        "doublons": doublons,
    }


def detail_lot(lot_id: int) -> dict:
    with stockage.base() as conn:
        return _construire_detail_lot(conn, lot_id)


def creer_lot(nom: str, description: str, fichiers: list[dict], timestamp: str | None = None) -> dict:
    nom = (nom or "").strip()
    description = (description or "").strip()
    if not nom:
        raise Invalide("Le nom du lot est obligatoire.")
    if len(nom) > 140:
        raise Invalide("Le nom du lot ne doit pas dépasser 140 caractères.")
    if len(description) > 600:
        raise Invalide("La description ne doit pas dépasser 600 caractères.")
    if not fichiers:
        raise Invalide("Ajoutez au moins un fichier au lot.")
    if len(fichiers) > 300:
        raise Invalide("Un lot est limité à 300 fichiers.")

    entrees = []
    for index, fichier in enumerate(fichiers):
        contenu = fichier.get("contenu", b"")
        if not isinstance(contenu, (bytes, bytearray)):
            raise Invalide("Contenu de fichier invalide.")
        nom_fichier = (fichier.get("nom") or f"fichier_{index + 1}").replace("\\", "/").split("/")[-1].strip()
        nom_fichier = nom_fichier[:200] or f"fichier_{index + 1}"
        type_mime = (fichier.get("type_mime") or "application/octet-stream")[:120]
        entrees.append(
            {
                "position": index,
                "nom": nom_fichier,
                "taille": len(contenu),
                "type_mime": type_mime,
                "contenu": bytes(contenu),
                "empreinte": merkle.hacher_fichier(bytes(contenu)),
                "feuille": merkle.hacher_feuille(bytes(contenu)),
            }
        )

    racine = merkle.racine_merkle([e["feuille"] for e in entrees])
    taille_totale = sum(e["taille"] for e in entrees)
    cree_le = timestamp or blockchain.maintenant_iso()

    with stockage.base() as conn:
        curseur = conn.execute(
            """
            INSERT INTO lots (nom, description, cree_le, racine, nombre_fichiers, taille_totale, statut)
            VALUES (?, ?, ?, ?, ?, ?, 'en_attente')
            """,
            (nom, description, cree_le, racine, len(entrees), taille_totale),
        )
        lot_id = int(curseur.lastrowid)
        for entree in entrees:
            conn.execute(
                """
                INSERT INTO fichiers (lot_id, position, nom, taille, type_mime, empreinte, feuille)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lot_id,
                    entree["position"],
                    entree["nom"],
                    entree["taille"],
                    entree["type_mime"],
                    entree["empreinte"],
                    entree["feuille"],
                ),
            )
        doublons_map = _doublons_par_fichier(conn)
        nouveaux_ids = [
            r["id"] for r in conn.execute("SELECT id FROM fichiers WHERE lot_id = ?", (lot_id,)).fetchall()
        ]
        nb_doublons = sum(1 for fid in nouveaux_ids if fid in doublons_map)
        detail_doublons = " aucun doublon de contenu détecté." if not nb_doublons else f" {nb_doublons} doublon(s) de contenu détecté(s)."
        _journaliser(
            conn,
            "lot_cree",
            f"Lot créé : {nom}",
            f"{len(entrees)} fichier(s) haché(s), racine {racine[:12]}…,{detail_doublons}",
            {"lotId": lot_id, "nombreFichiers": len(entrees), "doublons": nb_doublons},
            cree_le=cree_le,
        )
        return _construire_detail_lot(conn, lot_id)


def lister_lots() -> list[dict]:
    with stockage.base() as conn:
        lignes = conn.execute(
            """
            SELECT l.*, b.hash AS bloc_hash, b.timestamp AS bloc_timestamp
            FROM lots l LEFT JOIN blocs b ON b.idx = l.bloc_index
            ORDER BY l.cree_le DESC, l.id DESC
            """
        ).fetchall()
        doublons_map = _doublons_par_fichier(conn)
        ids_par_lot: dict[int, list[int]] = defaultdict(list)
        for ligne in conn.execute("SELECT id, lot_id FROM fichiers").fetchall():
            ids_par_lot[ligne["lot_id"]].append(ligne["id"])
        lots = []
        for ligne in lignes:
            lot = _lot_depuis_ligne(ligne)
            lot["doublons"] = sum(1 for fid in ids_par_lot[lot["id"]] if fid in doublons_map)
            lot["profondeurPreuve"] = (
                math.ceil(math.log2(lot["nombreFichiers"])) if lot["nombreFichiers"] > 1 else 0
            )
            lots.append(lot)
        return lots


# ---------------------------------------------------------------------------
# Preuves et passeports
# ---------------------------------------------------------------------------
def obtenir_preuve(lot_id: int, fichier_id: int) -> dict:
    with stockage.base() as conn:
        lot_ligne = _ligne_lot(conn, lot_id)
        lot = _lot_depuis_ligne(lot_ligne)
        lignes = conn.execute(
            "SELECT * FROM fichiers WHERE lot_id = ? ORDER BY position ASC, id ASC", (lot_id,)
        ).fetchall()
        cible = next((l for l in lignes if l["id"] == fichier_id), None)
        if cible is None:
            raise Introuvable("Fichier introuvable dans ce lot.")
        feuilles = [l["feuille"] for l in lignes]
        preuve = merkle.generer_preuve(feuilles, cible["position"])
        ancrage = _ancrage_pour_lot(conn, lot_ligne)
        return {
            "lot": lot,
            "fichier": _fichier_depuis_ligne(cible),
            "preuve": preuve,
            "profondeur": len(preuve),
            "racine": lot["racine"],
            "ancrage": ancrage,
        }


def construire_passeport(lot_id: int, fichier_id: int) -> dict:
    with stockage.base() as conn:
        lot_ligne = _ligne_lot(conn, lot_id)
        lot = _lot_depuis_ligne(lot_ligne)
        if lot_ligne["bloc_index"] is None:
            raise Conflit("Ce lot n'est pas encore ancré : le passeport sera disponible après minage.")
        lignes = conn.execute(
            "SELECT * FROM fichiers WHERE lot_id = ? ORDER BY position ASC, id ASC", (lot_id,)
        ).fetchall()
        cible = next((l for l in lignes if l["id"] == fichier_id), None)
        if cible is None:
            raise Introuvable("Fichier introuvable dans ce lot.")
        preuve = merkle.generer_preuve([l["feuille"] for l in lignes], cible["position"])
        ligne_bloc = conn.execute("SELECT * FROM blocs WHERE idx = ?", (lot_ligne["bloc_index"],)).fetchone()
        if ligne_bloc is None:
            raise Conflit("Bloc d'ancrage introuvable.")
        bloc = _bloc_depuis_ligne(ligne_bloc)
        ancres = bloc["ancres"]
        position = next((i for i, a in enumerate(ancres) if a.get("lotId") == lot_id), None)
        if position is None:
            raise Conflit("Transaction d'ancrage introuvable pour ce lot.")
        return {
            "format": passeport.FORMAT_PASSEPORT,
            "version": passeport.VERSION_PASSEPORT,
            "genereLe": blockchain.maintenant_iso(),
            "lot": {
                "id": lot["id"],
                "nom": lot["nom"],
                "racine": lot["racine"],
                "nombreFichiers": lot["nombreFichiers"],
            },
            "fichier": {
                "nom": cible["nom"],
                "position": cible["position"],
                "taille": cible["taille"],
                "empreinte": cible["empreinte"],
                "feuille": cible["feuille"],
            },
            "preuve": preuve,
            "ancrage": {
                "indexAncre": position,
                "nombreAncres": len(ancres),
                "transaction": ancres[position],
                "preuveBloc": blockchain.preuve_ancres(ancres, position),
                "bloc": {
                    "index": bloc["index"],
                    "timestamp": bloc["timestamp"],
                    "previousHash": bloc["previousHash"],
                    "merkleRootAncres": bloc["merkleRootAncres"],
                    "difficulte": bloc["difficulte"],
                    "nonce": bloc["nonce"],
                    "hash": bloc["hash"],
                    "signature": bloc["signature"],
                },
            },
            "autorite": {
                "algorithme": "Ed25519",
                "clePublique": scellement.cle_publique_hex(),
            },
        }


def evaluer_preuve_libre(feuille: str, chemin: list, racine_attendue: str | None) -> dict:
    if not isinstance(feuille, str) or not isinstance(chemin, list):
        raise Invalide("Champs attendus : « feuille » (texte) et « chemin » (liste).")
    if racine_attendue is not None and not isinstance(racine_attendue, str):
        raise Invalide("Champ « racineAttendue » invalide.")
    return merkle.evaluer_preuve(feuille, chemin, racine_attendue)


# ---------------------------------------------------------------------------
# Vérifications
# ---------------------------------------------------------------------------
def _ajouter_controle(
    controles: list[dict],
    cle: str,
    libelle: str,
    ok: bool,
    detail: str,
    valeurs: dict | None = None,
) -> None:
    entree = {
        "cle": cle,
        "libelle": libelle,
        "statut": "ok" if ok else "echec",
        "detail": detail,
    }
    if valeurs:
        entree["valeurs"] = valeurs
    controles.append(entree)


def _enregistrer_verification(
    conn,
    *,
    lot_id: int | None,
    fichier_id: int | None,
    nom_fichier: str,
    valide: bool,
    source: str,
    empreinte_calculee: str,
    empreinte_attendue: str,
    racine_calculee: str,
    racine_attendue: str,
    controles: list[dict],
    etapes: list[dict],
    cree_le: str | None = None,
) -> tuple[int, str]:
    cree_le = cree_le or blockchain.maintenant_iso()
    curseur = conn.execute(
        """
        INSERT INTO verifications (cree_le, lot_id, fichier_id, nom_fichier, resultat, source,
            empreinte_calculee, empreinte_attendue, racine_calculee, racine_attendue,
            controles_json, etapes_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            cree_le,
            lot_id,
            fichier_id,
            nom_fichier,
            "valide" if valide else "rejete",
            source,
            empreinte_calculee,
            empreinte_attendue,
            racine_calculee,
            racine_attendue,
            json.dumps(controles, ensure_ascii=False),
            json.dumps(etapes, ensure_ascii=False),
        ),
    )
    return int(curseur.lastrowid), cree_le


def verifier_fichier(
    lot_id: int,
    fichier_id: int,
    contenu: bytes,
    nom_fichier: str = "",
    source: str = "interface",
    timestamp: str | None = None,
) -> dict:
    """Vérifie un fichier en cinq couches, de l'empreinte jusqu'au sceau du bloc."""
    if not isinstance(contenu, (bytes, bytearray)):
        raise Invalide("Contenu de fichier invalide.")
    with stockage.base() as conn:
        lot_ligne = _ligne_lot(conn, lot_id)
        lot = _lot_depuis_ligne(lot_ligne)
        lignes = conn.execute(
            "SELECT * FROM fichiers WHERE lot_id = ? ORDER BY position ASC, id ASC", (lot_id,)
        ).fetchall()
        cible = next((l for l in lignes if l["id"] == fichier_id), None)
        if cible is None:
            raise Introuvable("Fichier introuvable dans ce lot.")
        nom = (nom_fichier or cible["nom"])[:200]

        empreinte = merkle.hacher_fichier(bytes(contenu))
        feuille = merkle.hacher_feuille(bytes(contenu))
        preuve = merkle.generer_preuve([l["feuille"] for l in lignes], cible["position"])
        evaluation = merkle.evaluer_preuve(feuille, preuve, lot["racine"])

        controles: list[dict] = []
        _ajouter_controle(
            controles,
            "empreinte",
            "Empreinte SHA 256 du fichier",
            empreinte == cible["empreinte"],
            "Empreinte identique à celle enregistrée lors de la création du lot."
            if empreinte == cible["empreinte"]
            else "Empreinte différente : le fichier a été modifié ou ne correspond pas.",
            {"calculee": empreinte, "attendue": cible["empreinte"]},
        )
        _ajouter_controle(
            controles,
            "feuille",
            "Feuille de Merkle",
            feuille == cible["feuille"],
            "Feuille SHA256(0x00 || fichier) conforme."
            if feuille == cible["feuille"]
            else "La feuille recalculée diffère de la feuille enregistrée.",
            {"calculee": feuille, "attendue": cible["feuille"]},
        )
        _ajouter_controle(
            controles,
            "preuve",
            "Preuve d'inclusion dans le lot",
            bool(evaluation["valide"]),
            "La preuve reconstruit exactement la racine enregistrée du lot."
            if evaluation["valide"]
            else "La racine reconstruite depuis le fichier diffère de la racine du lot.",
            {"calculee": evaluation["racineCalculee"], "attendue": lot["racine"]},
        )

        # Ancrage du lot dans le bloc
        ancrage_ok = False
        if lot_ligne["bloc_index"] is None:
            detail_ancrage = "Le lot n'est pas encore ancré : la preuve s'arrête à la racine du lot."
        else:
            try:
                ligne_bloc = conn.execute(
                    "SELECT * FROM blocs WHERE idx = ?", (lot_ligne["bloc_index"],)
                ).fetchone()
                if ligne_bloc is None:
                    raise ValueError("bloc absent")
                bloc = _bloc_depuis_ligne(ligne_bloc)
                ancres = bloc["ancres"]
                position = next(i for i, a in enumerate(ancres) if a.get("lotId") == lot_id)
                ancre = ancres[position]
                preuve_bloc = blockchain.preuve_ancres(ancres, position)
                eval_ancrage = merkle.evaluer_preuve(
                    ancre["txHash"], preuve_bloc, bloc["merkleRootAncres"]
                )
                transaction_ok = (
                    ancre["txHash"] == blockchain.calculer_tx_hash(ancre)
                    and ancre.get("racineLot") == lot["racine"]
                    and ancre.get("nombreFichiers") == lot["nombreFichiers"]
                )
                ancrage_ok = bool(eval_ancrage["valide"]) and transaction_ok
                if ancrage_ok:
                    detail_ancrage = (
                        f"Racine du lot inscrite dans le bloc #{bloc['index']} "
                        f"(transaction {ancre['txHash'][:12]}…, preuve d'ancrage vérifiée)."
                    )
                else:
                    detail_ancrage = "L'ancrage du lot dans le bloc est incohérent."
            except Exception:
                ancrage_ok = False
                detail_ancrage = "Aucune transaction d'ancrage valide pour ce lot dans le bloc."
        _ajouter_controle(
            controles, "ancrage", "Ancrage de la racine dans la chaîne", ancrage_ok, detail_ancrage
        )

        # Audit de la chaîne (hash, lien, preuve de travail, signature, arbre des ancrages)
        blocs = _charger_blocs(conn)
        audit = blockchain.auditer_chaine(blocs)
        bc_ok = audit["valide"] and lot_ligne["bloc_index"] is not None
        if audit["valide"] and lot_ligne["bloc_index"] is not None:
            detail_bc = (
                f"Chaîne valide : {audit['nombreBlocs']} bloc(s), chaînage, preuve de travail "
                "et sceaux Ed25519 vérifiés."
            )
        elif lot_ligne["bloc_index"] is None:
            detail_bc = "Aucun bloc d'ancrage à auditer tant que le lot n'est pas miné."
        else:
            detail_bc = "Audit de la chaîne en échec : " + (audit["erreurs"][0] if audit["erreurs"] else "inconnu")
        _ajouter_controle(controles, "blockchain", "Audit de la chaîne", bc_ok, detail_bc)

        valide = all(c["statut"] == "ok" for c in controles)
        if valide:
            resume = (
                f"Le fichier « {nom} » est authentique : empreinte, preuve d'inclusion, "
                f"ancrage dans le bloc #{lot_ligne['bloc_index']} et sceau de la chaîne sont conformes."
            )
        else:
            echecs = " ; ".join(c["libelle"] for c in controles if c["statut"] != "ok")
            resume = f"Le fichier « {nom} » est rejeté. Contrôles en échec : {echecs}."

        verification_id, cree_le = _enregistrer_verification(
            conn,
            lot_id=lot_id,
            fichier_id=fichier_id,
            nom_fichier=nom,
            valide=valide,
            source=source,
            empreinte_calculee=empreinte,
            empreinte_attendue=cible["empreinte"],
            racine_calculee=evaluation["racineCalculee"],
            racine_attendue=lot["racine"],
            controles=controles,
            etapes=evaluation["etapes"],
            cree_le=timestamp,
        )
        if valide:
            _journaliser(
                conn,
                "verification",
                f"Fichier vérifié : {nom}",
                f"Lot « {lot['nom']} » — preuve conforme jusqu'au bloc #{lot_ligne['bloc_index']}.",
                {"lotId": lot_id, "fichierId": fichier_id, "valide": True, "source": source},
                cree_le=cree_le,
            )
        else:
            echecs = " ; ".join(c["libelle"] for c in controles if c["statut"] != "ok")
            _journaliser(
                conn,
                "rejet",
                f"Vérification rejetée : {nom}",
                f"Lot « {lot['nom']} » — contrôles en échec : {echecs}.",
                {"lotId": lot_id, "fichierId": fichier_id, "valide": False, "source": source},
                cree_le=cree_le,
            )

        return {
            "valide": valide,
            "verdict": "Fichier authentique" if valide else "Fichier rejeté",
            "resume": resume,
            "lot": {
                "id": lot["id"],
                "nom": lot["nom"],
                "racine": lot["racine"],
                "statut": lot["statut"],
                "blocIndex": lot["blocIndex"],
            },
            "fichier": {
                "id": cible["id"],
                "nom": nom,
                "position": cible["position"],
                "taille": len(contenu),
                "empreinte": cible["empreinte"],
                "feuille": cible["feuille"],
            },
            "controles": controles,
            "etapes": evaluation["etapes"],
            "racineCalculee": evaluation["racineCalculee"],
            "racineAttendue": lot["racine"],
            "empreinteCalculee": empreinte,
            "empreinteAttendue": cible["empreinte"],
            "feuilleCalculee": feuille,
            "feuilleAttendue": cible["feuille"],
            "verificationId": verification_id,
            "creeLe": cree_le,
        }


def verifier_passeport(
    passeport_dict: dict,
    contenu: bytes,
    nom_fichier: str = "",
    source: str = "passeport",
    timestamp: str | None = None,
) -> dict:
    """Vérifie un passeport autonome, épinglé sur la clé d'autorité locale."""
    try:
        resultat = passeport.verifier_passeport_pur(
            passeport_dict, bytes(contenu), cle_publique_attendue=scellement.cle_publique_hex()
        )
    except passeport.PasseportInvalide:
        raise
    nom = (nom_fichier or resultat["fichier"].get("nom") or "fichier")[:200]
    lot_id = resultat["lot"].get("id") if isinstance(resultat["lot"].get("id"), int) else None
    with stockage.base() as conn:
        if lot_id is not None:
            existe = conn.execute("SELECT 1 FROM lots WHERE id = ?", (lot_id,)).fetchone()
            if existe is None:
                lot_id = None
        verification_id, cree_le = _enregistrer_verification(
            conn,
            lot_id=lot_id,
            fichier_id=None,
            nom_fichier=nom,
            valide=resultat["valide"],
            source=source,
            empreinte_calculee=resultat["empreinteCalculee"],
            empreinte_attendue=resultat["empreinteAttendue"],
            racine_calculee=resultat["racineCalculee"],
            racine_attendue=resultat["racineAttendue"],
            controles=resultat["controles"],
            etapes=resultat["etapesPreuve"],
            cree_le=timestamp,
        )
        bloc_index = resultat["bloc"].get("index")
        if resultat["valide"]:
            _journaliser(
                conn,
                "verification",
                f"Passeport vérifié : {nom}",
                f"Lot « {resultat['lot'].get('nom', '')} » — preuve autonome et sceau du bloc #{bloc_index} conformes.",
                {"lotId": lot_id, "valide": True, "source": source},
                cree_le=cree_le,
            )
        else:
            echecs = " ; ".join(
                c["libelle"] for c in resultat["controles"] if c["statut"] != "ok"
            )
            _journaliser(
                conn,
                "rejet",
                f"Passeport rejeté : {nom}",
                f"Contrôles en échec : {echecs}.",
                {"lotId": lot_id, "valide": False, "source": source},
                cree_le=cree_le,
            )
        resultat["verificationId"] = verification_id
        resultat["creeLe"] = cree_le
        resultat["source"] = source
    return resultat


# ---------------------------------------------------------------------------
# Blockchain
# ---------------------------------------------------------------------------
def _resume_lot_file(ligne) -> dict:
    return {
        "id": ligne["id"],
        "nom": ligne["nom"],
        "racine": ligne["racine"],
        "nombreFichiers": ligne["nombre_fichiers"],
        "tailleTotale": ligne["taille_totale"],
        "creeLe": ligne["cree_le"],
    }


def lister_blockchain() -> dict:
    with stockage.base() as conn:
        blocs = _charger_blocs(conn)
        audit = blockchain.auditer_chaine(blocs, scellement.cle_publique_hex())
        blocs_publics = []
        for bloc in blocs:
            preuves = [
                blockchain.preuve_ancres(bloc["ancres"], i)
                for i in range(len(bloc["ancres"]))
            ]
            blocs_publics.append({**bloc, "preuvesAncres": preuves})
        mempool = [
            _resume_lot_file(ligne)
            for ligne in conn.execute(
                "SELECT * FROM lots WHERE statut = 'en_attente' ORDER BY id ASC"
            ).fetchall()
        ]
        return {
            "blocs": blocs_publics,
            "mempool": mempool,
            "audit": audit,
            "difficulte": config.difficulte_minage(),
            "autorite": {
                "algorithme": "Ed25519",
                "clePublique": scellement.cle_publique_hex(),
            },
        }


def auditer_chaine_service() -> dict:
    with stockage.base() as conn:
        blocs = _charger_blocs(conn)
    audit = blockchain.auditer_chaine(blocs, scellement.cle_publique_hex())
    audit["clePublique"] = scellement.cle_publique_hex()
    return audit


def miner_bloc(timestamp: str | None = None) -> dict:
    """Mine un bloc regroupant tous les lots en attente (ancrage par lot)."""
    horodatage = timestamp or blockchain.maintenant_iso()
    with _VERROU_MINAGE:
        with stockage.base() as conn:
            en_attente = conn.execute(
                "SELECT * FROM lots WHERE statut = 'en_attente' ORDER BY id ASC"
            ).fetchall()
            if not en_attente:
                raise Conflit("Aucun lot en attente d'ancrage dans la file.")
            dernier = conn.execute("SELECT * FROM blocs ORDER BY idx DESC LIMIT 1").fetchone()
            if dernier is None:
                raise Conflit("Chaîne non initialisée : bloc génésis absent.")
            ancres = [
                {
                    "lotId": ligne["id"],
                    "nomLot": ligne["nom"],
                    "racineLot": ligne["racine"],
                    "nombreFichiers": ligne["nombre_fichiers"],
                }
                for ligne in en_attente
            ]
            bloc = blockchain.miner_bloc(
                dernier["idx"] + 1,
                dernier["hash"],
                ancres,
                difficulte=config.difficulte_minage(),
                timestamp=horodatage,
            )
            _inserer_bloc(conn, bloc)
            for ligne in en_attente:
                conn.execute(
                    "UPDATE lots SET statut = 'ancre', bloc_index = ? WHERE id = ?",
                    (bloc["index"], ligne["id"]),
                )
            noms = ", ".join(ligne["nom"] for ligne in en_attente)
            _journaliser(
                conn,
                "bloc_mine",
                f"Bloc #{bloc['index']} miné",
                f"{len(ancres)} lot(s) ancré(s) en une transaction groupée : {noms}. "
                f"Nonce {bloc['nonce']}, {bloc['tempsMinageMs']} ms.",
                {"index": bloc["index"], "hash": bloc["hash"], "lots": [l["id"] for l in en_attente]},
                cree_le=horodatage,
            )
            for ligne in en_attente:
                _journaliser(
                    conn,
                    "lot_ancre",
                    f"Lot ancré : {ligne['nom']}",
                    f"Racine inscrite dans le bloc #{bloc['index']} avec {len(ancres)} ancrage(s) groupé(s).",
                    {"lotId": ligne["id"], "blocIndex": bloc["index"]},
                    cree_le=horodatage,
                )
            lots = [_resume_lot_file(ligne) for ligne in en_attente]
            return {
                "bloc": {**bloc, "preuvesAncres": [blockchain.preuve_ancres(bloc["ancres"], i) for i in range(len(ancres))]},
                "lots": lots,
                "message": f"Bloc #{bloc['index']} miné : {len(ancres)} lot(s) ancré(s) en {bloc['tempsMinageMs']} ms.",
            }


# ---------------------------------------------------------------------------
# Analytique et journal
# ---------------------------------------------------------------------------
def _formater_activite(ligne) -> dict:
    return {
        "id": ligne["id"],
        "creeLe": ligne["cree_le"],
        "type": ligne["type"],
        "titre": ligne["titre"],
        "detail": ligne["detail"],
        "meta": json.loads(ligne["meta_json"] or "{}"),
    }


def _formater_verification(ligne) -> dict:
    cles = ligne.keys()
    return {
        "id": ligne["id"],
        "creeLe": ligne["cree_le"],
        "lotId": ligne["lot_id"],
        "lotNom": ligne["lot_nom"] if "lot_nom" in cles else None,
        "fichierId": ligne["fichier_id"],
        "nomFichier": ligne["nom_fichier"],
        "resultat": ligne["resultat"],
        "source": ligne["source"],
        "empreinteCalculee": ligne["empreinte_calculee"],
        "racineCalculee": ligne["racine_calculee"],
        "racineAttendue": ligne["racine_attendue"],
    }


def analytique() -> dict:
    maintenant = datetime.now(timezone.utc)
    aujourdhui = maintenant.date()
    with stockage.base() as conn:
        lots_lignes = conn.execute(
            """
            SELECT l.*, b.hash AS bloc_hash, b.timestamp AS bloc_timestamp
            FROM lots l LEFT JOIN blocs b ON b.idx = l.bloc_index
            ORDER BY l.cree_le ASC, l.id ASC
            """
        ).fetchall()
        blocs = _charger_blocs(conn)
        audit = blockchain.auditer_chaine(blocs, scellement.cle_publique_hex())
        fichiers = conn.execute("SELECT id, lot_id, empreinte, taille FROM fichiers").fetchall()
        verifs = conn.execute("SELECT id, cree_le, resultat, lot_id FROM verifications").fetchall()
        doublons_map = _doublons_par_fichier(conn)
        file_attente = [
            _resume_lot_file(l)
            for l in lots_lignes
            if l["statut"] == "en_attente"
        ]
        activite = [
            _formater_activite(l)
            for l in conn.execute(
                "SELECT * FROM activite ORDER BY cree_le DESC, id DESC LIMIT 8"
            ).fetchall()
        ]
        dernieres_verifs = [
            _formater_verification(l)
            for l in conn.execute(
                """
                SELECT v.*, l.nom AS lot_nom
                FROM verifications v LEFT JOIN lots l ON l.id = v.lot_id
                ORDER BY v.cree_le DESC, v.id DESC LIMIT 6
                """
            ).fetchall()
        ]

        lots = [_lot_depuis_ligne(l) for l in lots_lignes]
        lots_ancres = [l for l in lots if l["statut"] == "ancre"]
        total_fichiers = len(fichiers)
        taille_totale = sum(l["taille_totale"] for l in lots_lignes)
        lots_avec_fichiers = [l for l in lots if l["nombreFichiers"] > 0]
        profondeurs = [
            math.ceil(math.log2(l["nombreFichiers"])) if l["nombreFichiers"] > 1 else 0
            for l in lots_avec_fichiers
        ]
        profondeur_moyenne = round(sum(profondeurs) / len(profondeurs), 1) if profondeurs else 0.0

        valides = sum(1 for v in verifs if v["resultat"] == "valide")
        rejetes = sum(1 for v in verifs if v["resultat"] == "rejete")
        total_verifs = valides + rejetes

        poids_chaine = len(
            json.dumps(
                [
                    {k: v for k, v in b.items() if k != "tempsMinageMs"}
                    for b in blocs
                ],
                ensure_ascii=False,
            ).encode("utf-8")
        )
        facteur = round(taille_totale / poids_chaine, 1) if poids_chaine and taille_totale else None

        groupes_doublons = conn.execute(
            "SELECT COUNT(*) AS c FROM (SELECT empreinte FROM fichiers GROUP BY empreinte HAVING COUNT(*) > 1)"
        ).fetchone()["c"]
        controles = [c for b in audit["blocs"] for c in b["controles"]]
        controles_ok = sum(1 for c in controles if c["statut"] == "ok")

        compte_lots = Counter(l["cree_le"][:10] for l in lots_lignes)
        compte_verifs = Counter(v["cree_le"][:10] for v in verifs)
        compte_rejets = Counter(v["cree_le"][:10] for v in verifs if v["resultat"] == "rejete")
        serie = []
        for decalage in range(6, -1, -1):
            jour = aujourdhui - timedelta(days=decalage)
            cle = jour.isoformat()
            serie.append(
                {
                    "date": cle,
                    "libelle": f"{_JOURS_COURTS[jour.weekday()]} {jour.day:02d}",
                    "lots": compte_lots.get(cle, 0),
                    "verifications": compte_verifs.get(cle, 0),
                    "rejets": compte_rejets.get(cle, 0),
                }
            )

        return {
            "lots": {
                "total": len(lots),
                "ancres": len(lots_ancres),
                "enAttente": len(file_attente),
            },
            "fichiers": {"total": total_fichiers, "tailleTotale": taille_totale},
            "chaine": {
                "valide": audit["valide"],
                "hauteur": len(blocs) - 1 if blocs else 0,
                "nombreBlocs": len(blocs),
                "controlesOk": controles_ok,
                "controlesTotal": len(controles),
                "erreurs": audit["erreurs"],
            },
            "verifications": {
                "total": total_verifs,
                "valides": valides,
                "rejetes": rejetes,
                "tauxReussite": round(valides / total_verifs * 100, 1) if total_verifs else None,
            },
            "doublons": {
                "fichiers": len(doublons_map),
                "groupes": groupes_doublons,
            },
            "preuves": {
                "profondeurMoyenne": profondeur_moyenne,
                "poidsChaineOctets": poids_chaine,
                "facteurCompression": facteur,
            },
            "serie7Jours": serie,
            "fileAttente": file_attente,
            "activiteRecente": activite,
            "dernieresVerifications": dernieres_verifs,
            "difficulte": config.difficulte_minage(),
            "autorite": "Ed25519",
        }


def lister_activite(limite: int = 80) -> list[dict]:
    limite = max(1, min(300, int(limite)))
    with stockage.base() as conn:
        lignes = conn.execute(
            "SELECT * FROM activite ORDER BY cree_le DESC, id DESC LIMIT ?", (limite,)
        ).fetchall()
        return [_formater_activite(ligne) for ligne in lignes]


def lister_verifications(limite: int = 60) -> list[dict]:
    limite = max(1, min(300, int(limite)))
    with stockage.base() as conn:
        lignes = conn.execute(
            """
            SELECT v.*, l.nom AS lot_nom
            FROM verifications v LEFT JOIN lots l ON l.id = v.lot_id
            ORDER BY v.cree_le DESC, v.id DESC LIMIT ?
            """,
            (limite,),
        ).fetchall()
        return [_formater_verification(ligne) for ligne in lignes]
