import json
import sqlite3

import pytest

from app import blockchain, config, merkle, scellement, service


@pytest.fixture()
def chaine():
    service.initialiser()
    yield
    # Rien à nettoyer : chaque test possède son dossier temporaire.


def _creer_lot(nom: str, fichiers: dict[str, bytes]) -> int:
    detail = service.creer_lot(
        nom,
        "Lot de test",
        [{"nom": n, "contenu": c, "type_mime": "text/plain"} for n, c in fichiers.items()],
    )
    return detail["lot"]["id"]


def _executer_sql(requete: str, parametres: tuple = ()) -> None:
    conn = sqlite3.connect(str(config.chemin_base()))
    try:
        conn.execute(requete, parametres)
        conn.commit()
    finally:
        conn.close()


def test_genese_miné_et_chaine_valide(chaine):
    donnees = service.lister_blockchain()
    assert len(donnees["blocs"]) == 1
    genese = donnees["blocs"][0]
    assert genese["index"] == 0
    assert genese["previousHash"] == blockchain.HASH_GENESE
    assert genese["ancres"] == []
    assert genese["hash"].startswith("000")
    assert genese["signature"]
    assert donnees["audit"]["valide"] is True
    assert donnees["audit"]["hauteur"] == 0
    assert len(donnees["audit"]["blocs"][0]["controles"]) == 7


def test_ancrage_groupe_de_deux_lots(chaine):
    lot_a = _creer_lot("Lot A", {"a.txt": b"alpha", "b.txt": b"beta"})
    lot_b = _creer_lot("Lot B", {"c.txt": b"gamma"})
    resultat = service.miner_bloc()
    bloc = resultat["bloc"]
    assert bloc["index"] == 1
    assert len(bloc["ancres"]) == 2
    assert len(resultat["lots"]) == 2
    assert resultat["lots"][0]["id"] == lot_a
    assert resultat["lots"][1]["id"] == lot_b
    assert bloc["hash"].startswith("000")
    assert bloc["signature"]
    assert len(bloc["preuvesAncres"]) == 2

    # Chaque transaction d'ancrage est prouvée dans l'arbre des ancrages du bloc.
    for index, ancre in enumerate(bloc["ancres"]):
        assert ancre["txHash"] == blockchain.calculer_tx_hash(ancre)
        assert merkle.verifier_preuve(ancre["txHash"], bloc["preuvesAncres"][index], bloc["merkleRootAncres"])

    detail_a = service.detail_lot(lot_a)
    detail_b = service.detail_lot(lot_b)
    assert detail_a["lot"]["statut"] == "ancre"
    assert detail_a["lot"]["blocIndex"] == 1
    assert detail_a["ancrage"]["indexAncre"] == 0
    assert detail_b["ancrage"]["indexAncre"] == 1
    assert detail_b["ancrage"]["txHash"] == bloc["ancres"][1]["txHash"]

    audit = service.auditer_chaine_service()
    assert audit["valide"] is True
    assert audit["hauteur"] == 1
    assert service.lister_blockchain()["mempool"] == []

    with pytest.raises(service.Conflit):
        service.miner_bloc()


def test_deuxieme_bloc_chainage_correct(chaine):
    _creer_lot("Lot A", {"a.txt": b"alpha"})
    premier = service.miner_bloc()["bloc"]
    _creer_lot("Lot C", {"c.txt": b"gamma"})
    deuxieme = service.miner_bloc()["bloc"]
    assert deuxieme["index"] == 2
    assert deuxieme["previousHash"] == premier["hash"]
    chaine_complete = service.lister_blockchain()
    assert [b["index"] for b in chaine_complete["blocs"]] == [0, 1, 2]
    assert chaine_complete["audit"]["valide"] is True


def test_alteration_des_ancres_detectee(chaine):
    lot = _creer_lot("Lot A", {"a.txt": b"alpha"})
    service.miner_bloc()
    donnees = service.lister_blockchain()
    bloc = donnees["blocs"][1]
    ancres = json.loads(json.dumps(bloc["ancres"]))
    ancres[0]["racineLot"] = "f" * 64
    _executer_sql("UPDATE blocs SET ancres_json = ? WHERE idx = 1", (json.dumps(ancres),))
    audit = service.auditer_chaine_service()
    assert lot > 0
    assert audit["valide"] is False
    controles = {c["cle"]: c for c in audit["blocs"][1]["controles"]}
    assert controles["ancres"]["statut"] == "echec"
    assert controles["racineAncres"]["statut"] == "echec"


def test_alteration_du_hash_ou_du_lien_detectee(chaine):
    _creer_lot("Lot A", {"a.txt": b"alpha"})
    service.miner_bloc()
    _executer_sql("UPDATE blocs SET previous_hash = ? WHERE idx = 1", ("0" * 64,))
    audit = service.auditer_chaine_service()
    assert audit["valide"] is False
    controles = {c["cle"]: c for c in audit["blocs"][1]["controles"]}
    assert controles["precedent"]["statut"] == "echec"
    assert controles["hash"]["statut"] == "echec"


def test_signature_ed25519_alteree_detectee(chaine):
    _creer_lot("Lot A", {"a.txt": b"alpha"})
    bloc = service.miner_bloc()["bloc"]
    fausse_signature = ("00" * 64)
    _executer_sql("UPDATE blocs SET signature = ? WHERE idx = 1", (fausse_signature,))
    audit = service.auditer_chaine_service()
    assert audit["valide"] is False
    controles = {c["cle"]: c for c in audit["blocs"][1]["controles"]}
    assert controles["signature"]["statut"] == "echec"
    assert scellement.verifier_signature(bloc["hash"], bloc["signature"]) is True
    assert scellement.verifier_signature(bloc["hash"], fausse_signature) is False


def test_preuve_de_travail_et_difficulte(chaine):
    _creer_lot("Lot A", {"a.txt": b"alpha"})
    bloc = service.miner_bloc()["bloc"]
    assert bloc["hash"].startswith("0" * bloc["difficulte"])
    # Un en-tête modifié sans nouveau minage casse le hash et la preuve de travail.
    _executer_sql("UPDATE blocs SET nonce = ? WHERE idx = 1", (bloc["nonce"] + 1,))
    audit = service.auditer_chaine_service()
    controles = {c["cle"]: c for c in audit["blocs"][1]["controles"]}
    assert controles["hash"]["statut"] == "echec"
    assert controles["travail"]["statut"] == "echec"
    assert audit["valide"] is False


def test_preuve_ancres_rejette_une_transaction_modifiee(chaine):
    _creer_lot("Lot A", {"a.txt": b"alpha"})
    _creer_lot("Lot B", {"b.txt": b"beta"})
    bloc = service.miner_bloc()["bloc"]
    preuve = bloc["preuvesAncres"][0]
    racine = bloc["merkleRootAncres"]
    assert merkle.verifier_preuve(bloc["ancres"][0]["txHash"], preuve, racine)
    assert not merkle.verifier_preuve(bloc["ancres"][1]["txHash"], preuve, racine)
    if preuve:
        preuve_alteree = [dict(preuve[0], hash="a" * 64)] + preuve[1:]
        assert not merkle.verifier_preuve(bloc["ancres"][0]["txHash"], preuve_alteree, racine)
