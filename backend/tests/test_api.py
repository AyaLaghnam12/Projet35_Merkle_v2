import json

from app import cli

FICHIERS = {
    "budget_2026.csv": b"poste,montant\nlogistique,12000\nformation,4800\n",
    "rapport_financier.txt": b"Rapport financier annuel 2026 - association VeriLot.",
    "factures.csv": b"fournisseur,montant\nAcme,3200\nGlobex,1500\n",
    "lettre.txt": b"Lettre de motivation pour le dossier de candidature 2026.",
}


def _multipart(fichiers: dict[str, bytes]):
    return [("fichiers", (nom, contenu, "text/plain")) for nom, contenu in fichiers.items()]


def _creer_lot(client, nom: str, fichiers: dict[str, bytes], description: str = "Lot de démonstration"):
    reponse = client.post(
        "/api/lots",
        data={"nom": nom, "description": description},
        files=_multipart(fichiers),
    )
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


def _verifier_fichier(client, lot_id: int, fichier_id: int, nom: str, contenu: bytes):
    return client.post(
        f"/api/lots/{lot_id}/fichiers/{fichier_id}/verifier",
        files={"fichier": (nom, contenu, "text/plain")},
    )


def test_sante_et_demarrage(client):
    sante = client.get("/api/sante").json()
    assert sante["statut"] == "ok"
    assert sante["algorithmeHachage"] == "SHA-256"
    assert sante["signature"] == "Ed25519"
    assert len(sante["clePublique"]) == 64

    analytique = client.get("/api/analytique").json()
    assert analytique["lots"] == {"total": 0, "ancres": 0, "enAttente": 0}
    assert analytique["chaine"]["valide"] is True
    assert analytique["chaine"]["nombreBlocs"] == 1
    assert analytique["verifications"]["total"] == 0
    assert analytique["verifications"]["tauxReussite"] is None
    assert len(analytique["serie7Jours"]) == 7


def test_flux_complet_preuve_verification_et_passeport(client, tmp_path, capsys):
    lot = _creer_lot(client, "Dossier de candidature 2026", FICHIERS)
    lot_id = lot["lot"]["id"]
    assert lot["lot"]["statut"] == "en_attente"
    assert lot["lot"]["nombreFichiers"] == 4
    assert len(lot["lot"]["racine"]) == 64
    assert lot["ancrage"] is None
    assert lot["doublons"] == []
    assert lot["arbre"]["profondeur"] == 2
    assert [len(niveau) for niveau in lot["arbre"]["niveaux"]] == [4, 2, 1]
    fichier_budget = next(f for f in lot["fichiers"] if f["nom"] == "budget_2026.csv")

    # Passeport indisponible avant ancrage, minage possible.
    assert client.get(f"/api/lots/{lot_id}/fichiers/{fichier_budget['id']}/passeport").status_code == 409
    minage = client.post("/api/blockchain/miner")
    assert minage.status_code == 200, minage.text
    bloc = minage.json()["bloc"]
    assert bloc["index"] == 1
    assert len(bloc["ancres"]) == 1
    assert bloc["hash"].startswith("000")

    detail = client.get(f"/api/lots/{lot_id}").json()
    assert detail["lot"]["statut"] == "ancre"
    assert detail["lot"]["blocIndex"] == 1
    assert detail["ancrage"]["txHash"] == bloc["ancres"][0]["txHash"]
    assert len(detail["ancrage"]["preuveBloc"]) == 0  # un seul ancrage dans le bloc

    # Preuve d'inclusion + évaluation libre (labo d'altération).
    preuve = client.get(f"/api/lots/{lot_id}/fichiers/{fichier_budget['id']}/preuve").json()
    assert preuve["profondeur"] == 2
    assert preuve["racine"] == lot["lot"]["racine"]
    evaluation = client.post(
        "/api/preuves/evaluer",
        json={
            "feuille": fichier_budget["feuille"],
            "chemin": preuve["preuve"],
            "racineAttendue": lot["lot"]["racine"],
        },
    )
    assert evaluation.status_code == 200
    assert evaluation.json()["valide"] is True
    assert len(evaluation.json()["etapes"]) == 2

    altere = client.post(
        "/api/preuves/evaluer",
        json={
            "feuille": "0" * 64,
            "chemin": preuve["preuve"],
            "racineAttendue": lot["lot"]["racine"],
        },
    ).json()
    assert altere["valide"] is False
    assert altere["racineCalculee"] != lot["lot"]["racine"]

    # Vérification du fichier original : valide.
    original = _verifier_fichier(client, lot_id, fichier_budget["id"], "budget_2026.csv", FICHIERS["budget_2026.csv"])
    assert original.status_code == 200, original.text
    original = original.json()
    assert original["valide"] is True
    assert original["verdict"] == "Fichier authentique"
    assert [c["statut"] for c in original["controles"]] == ["ok"] * 5
    assert original["racineCalculee"] == lot["lot"]["racine"]
    assert len(original["etapes"]) == 2
    assert original["verificationId"] > 0

    # Vérification d'une copie modifiée : rejetée avec diagnostic par couche.
    modifie = FICHIERS["budget_2026.csv"].replace(b"12000", b"12001")
    rejete = _verifier_fichier(client, lot_id, fichier_budget["id"], "budget_2026.csv", modifie)
    assert rejete.status_code == 200
    rejete = rejete.json()
    assert rejete["valide"] is False
    assert rejete["verdict"] == "Fichier rejeté"
    controles = {c["cle"]: c["statut"] for c in rejete["controles"]}
    assert controles["empreinte"] == "echec"
    assert controles["feuille"] == "echec"
    assert controles["preuve"] == "echec"
    assert controles["ancrage"] == "ok"
    assert controles["blockchain"] == "ok"
    assert rejete["racineCalculee"] != rejete["racineAttendue"]

    # Passeport de preuve autonome.
    reponse_passeport = client.get(f"/api/lots/{lot_id}/fichiers/{fichier_budget['id']}/passeport")
    assert reponse_passeport.status_code == 200
    assert "attachment" in reponse_passeport.headers["content-disposition"]
    passeport = reponse_passeport.json()
    assert passeport["format"] == "verilot-passeport"
    assert passeport["version"] == 2
    assert passeport["lot"]["racine"] == lot["lot"]["racine"]
    assert passeport["ancrage"]["transaction"]["txHash"] == bloc["ancres"][0]["txHash"]
    assert passeport["autorite"]["algorithme"] == "Ed25519"

    def verifier_passeport(document, contenu, nom="budget_2026.csv"):
        return client.post(
            "/api/passeports/verifier",
            files={
                "passeport": ("passeport.json", json.dumps(document).encode(), "application/json"),
                "fichier": (nom, contenu, "text/plain"),
            },
        )

    passeport_ok = verifier_passeport(passeport, FICHIERS["budget_2026.csv"]).json()
    assert passeport_ok["valide"] is True
    assert passeport_ok["signatureEpinglee"] is True
    assert all(c["statut"] == "ok" for c in passeport_ok["controles"])

    passeport_modifie = verifier_passeport(passeport, modifie).json()
    assert passeport_modifie["valide"] is False
    echecs = {c["cle"] for c in passeport_modifie["controles"] if c["statut"] != "ok"}
    assert {"empreinte", "feuille", "preuve"} <= echecs

    # Passeport falsifié : nonce altéré -> consensus et signature en échec.
    falsifie = json.loads(json.dumps(passeport))
    falsifie["ancrage"]["bloc"]["nonce"] += 1
    resultat_falsifie = verifier_passeport(falsifie, FICHIERS["budget_2026.csv"]).json()
    assert resultat_falsifie["valide"] is False
    echecs = {c["cle"] for c in resultat_falsifie["controles"] if c["statut"] != "ok"}
    assert "consensus" in echecs

    # Transaction altérée -> contrôle transaction en échec.
    falsifie2 = json.loads(json.dumps(passeport))
    falsifie2["ancrage"]["transaction"]["nomLot"] = "Lot usurpé"
    resultat_falsifie2 = verifier_passeport(falsifie2, FICHIERS["budget_2026.csv"]).json()
    assert resultat_falsifie2["valide"] is False
    echecs = {c["cle"] for c in resultat_falsifie2["controles"] if c["statut"] != "ok"}
    assert "transaction" in echecs

    # Vérification hors ligne en ligne de commande (sans serveur).
    chemin_passeport = tmp_path / "passeport.json"
    chemin_passeport.write_text(json.dumps(passeport), encoding="utf-8")
    chemin_original = tmp_path / "budget_2026.csv"
    chemin_original.write_bytes(FICHIERS["budget_2026.csv"])
    chemin_modifie = tmp_path / "budget_modifie.csv"
    chemin_modifie.write_bytes(modifie)
    assert cli.main(["verifier-passeport", str(chemin_passeport), str(chemin_original)]) == 0
    assert "PREUVE VALIDE" in capsys.readouterr().out
    assert cli.main(["verifier-passeport", str(chemin_passeport), str(chemin_modifie)]) == 1
    assert "PREUVE REJETÉE" in capsys.readouterr().out
    assert (
        cli.main(
            [
                "verifier-passeport",
                str(chemin_passeport),
                str(chemin_original),
                "--cle-publique",
                passeport["autorite"]["clePublique"],
                "--json",
            ]
        )
        == 0
    )
    resultat_cli = json.loads(capsys.readouterr().out)
    assert resultat_cli["valide"] is True
    assert resultat_cli["signatureEpinglee"] is True

    # Audit de la chaîne, journal et analytique.
    audit = client.get("/api/blockchain/verifier").json()
    assert audit["valide"] is True
    assert audit["nombreBlocs"] == 2
    assert all(len(b["controles"]) == 7 for b in audit["blocs"])

    journal = client.get("/api/journal").json()
    types = {entree["type"] for entree in journal}
    assert {"genese", "lot_cree", "bloc_mine", "lot_ancre", "verification", "rejet"} <= types

    verifications = client.get("/api/verifications").json()
    assert len(verifications) == 6
    assert sum(1 for v in verifications if v["resultat"] == "valide") == 2
    assert sum(1 for v in verifications if v["resultat"] == "rejete") == 4

    analytique = client.get("/api/analytique").json()
    assert analytique["lots"] == {"total": 1, "ancres": 1, "enAttente": 0}
    assert analytique["fichiers"]["total"] == 4
    assert analytique["chaine"]["valide"] is True
    assert analytique["chaine"]["hauteur"] == 1
    assert analytique["chaine"]["controlesOk"] == analytique["chaine"]["controlesTotal"]
    assert analytique["verifications"]["total"] == 6
    assert analytique["verifications"]["valides"] == 2
    assert analytique["verifications"]["rejetes"] == 4
    assert analytique["verifications"]["tauxReussite"] == 33.3
    assert analytique["preuves"]["profondeurMoyenne"] == 2.0
    assert analytique["preuves"]["facteurCompression"] is not None
    assert sum(jour["lots"] for jour in analytique["serie7Jours"]) == 1
    assert sum(jour["verifications"] for jour in analytique["serie7Jours"]) == 6
    assert analytique["dernieresVerifications"]


def test_ancrage_groupe_et_preuve_de_bloc(client):
    lot_a = _creer_lot(client, "Lot Alpha", {"a.txt": b"alpha"})
    lot_b = _creer_lot(client, "Lot Beta", {"b.txt": b"beta", "c.txt": b"gamma"})
    assert lot_a["lot"]["statut"] == "en_attente"
    assert lot_b["lot"]["statut"] == "en_attente"
    reponse = client.post("/api/blockchain/miner")
    assert reponse.status_code == 200
    bloc = reponse.json()["bloc"]
    assert len(bloc["ancres"]) == 2
    assert [a["lotId"] for a in bloc["ancres"]] == [lot_a["lot"]["id"], lot_b["lot"]["id"]]
    assert len(bloc["preuvesAncres"][0]) == 1
    assert len(bloc["preuvesAncres"][1]) == 1

    chaine = client.get("/api/blockchain").json()
    assert len(chaine["blocs"]) == 2
    assert chaine["mempool"] == []
    exlorateur = chaine["blocs"][1]
    assert exlorateur["previousHash"] == chaine["blocs"][0]["hash"]
    assert exlorateur["merkleRootAncres"] == bloc["merkleRootAncres"]
    assert exlorateur["audit"] if "audit" in exlorateur else True
    assert chaine["audit"]["valide"] is True

    # Passeport du lot Beta : preuve de bloc vers la racine des ancrages.
    fichier_b = lot_b["fichiers"][0]
    passeport = client.get(
        f"/api/lots/{lot_b['lot']['id']}/fichiers/{fichier_b['id']}/passeport"
    ).json()
    assert passeport["ancrage"]["indexAncre"] == 1
    assert passeport["ancrage"]["nombreAncres"] == 2
    assert len(passeport["ancrage"]["preuveBloc"]) == 1
    resultat = client.post(
        "/api/passeports/verifier",
        files={
            "passeport": ("p.json", json.dumps(passeport).encode(), "application/json"),
            "fichier": ("b.txt", b"beta", "text/plain"),
        },
    ).json()
    assert resultat["valide"] is True

    # Un troisième lot part dans un nouveau bloc.
    _creer_lot(client, "Lot Gamma", {"d.txt": b"delta"})
    assert client.post("/api/blockchain/miner").json()["bloc"]["index"] == 2
    assert client.get("/api/lots").json()[0]["nom"] == "Lot Gamma"


def test_detection_des_doublons(client):
    lot_a = _creer_lot(client, "Lot A", {"modele.txt": b"contenu identique", "unique.txt": b"seul"})
    lot_b = _creer_lot(client, "Lot B", {"copie.txt": b"contenu identique", "autre.txt": b"autre"})
    assert lot_a["doublons"] == []
    assert lot_b["doublons"][0]["autreLotId"] == lot_a["lot"]["id"]
    assert lot_b["doublons"][0]["memeLot"] is False
    assert lot_b["fichiers"][0]["doublon"] is True
    detail_a = client.get(f"/api/lots/{lot_a['lot']['id']}").json()
    assert detail_a["fichiers"][0]["doublon"] is True
    assert detail_a["doublons"][0]["autreFichierId"] == lot_b["fichiers"][0]["id"]

    analytique = client.get("/api/analytique").json()
    assert analytique["doublons"] == {"fichiers": 2, "groupes": 1}


def test_fichier_vide_accepte_et_verifiable(client):
    lot = _creer_lot(client, "Lot vide", {"vide.bin": b""})
    fichier = lot["fichiers"][0]
    assert fichier["taille"] == 0
    assert fichier["feuille"] == "6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d"
    # Preuve vide : la racine du lot à une feuille est la feuille elle-même.
    client.post("/api/blockchain/miner")
    resultat = _verifier_fichier(client, lot["lot"]["id"], fichier["id"], "vide.bin", b"").json()
    assert resultat["valide"] is True


def test_erreurs_et_validations(client):
    assert client.get("/api/lots/9999").status_code == 404
    assert client.post("/api/blockchain/miner").status_code == 409
    lot = _creer_lot(client, "Lot A", {"a.txt": b"alpha"})
    assert client.get(f"/api/lots/{lot['lot']['id']}/fichiers/9999/preuve").status_code == 404
    assert client.post(
        f"/api/lots/{lot['lot']['id']}/fichiers/9999/verifier",
        files={"fichier": ("x", b"x", "text/plain")},
    ).status_code == 404
    assert client.post("/api/lots", data={"nom": "Sans fichier"}, files=[]).status_code == 422
    assert client.post("/api/lots", data={"nom": "   "}, files=_multipart({"a.txt": b"a"})).status_code == 422
    assert client.get(f"/api/lots/{lot['lot']['id']}/fichiers/{lot['fichiers'][0]['id']}/passeport").status_code == 409
    assert client.post("/api/preuves/evaluer", json={"feuille": "xyz", "chemin": []}).status_code == 422
    assert client.post("/api/preuves/evaluer", json={"feuille": "a" * 64, "chemin": [{"position": "haut", "hash": "b" * 64}]}).status_code == 422
    reponse_json_invalide = client.post(
        "/api/passeports/verifier",
        files={
            "passeport": ("p.json", b"pas du json", "application/json"),
            "fichier": ("a.txt", b"alpha", "text/plain"),
        },
    )
    assert reponse_json_invalide.status_code == 422
    reponse_format = client.post(
        "/api/passeports/verifier",
        files={
            "passeport": ("p.json", json.dumps({"format": "autre"}).encode(), "application/json"),
            "fichier": ("a.txt", b"alpha", "text/plain"),
        },
    )
    assert reponse_format.status_code == 422


def test_lot_non_ancre_verification_incomplete(client):
    lot = _creer_lot(client, "Lot en attente", {"a.txt": b"alpha"})
    fichier = lot["fichiers"][0]
    resultat = _verifier_fichier(client, lot["lot"]["id"], fichier["id"], "a.txt", b"alpha").json()
    assert resultat["valide"] is False
    controles = {c["cle"]: c["statut"] for c in resultat["controles"]}
    assert controles["empreinte"] == "ok"
    assert controles["preuve"] == "ok"
    assert controles["ancrage"] == "echec"
    assert controles["blockchain"] == "echec"
