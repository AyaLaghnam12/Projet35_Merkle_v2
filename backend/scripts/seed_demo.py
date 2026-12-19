#!/usr/bin/env python3
"""Jeu de démonstration VeriLot 2.0 : quatre lots, deux blocs groupés, cinq vérifications.

Usage :
    .venv/bin/python scripts/seed_demo.py --reset
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE_BACKEND = Path(__file__).resolve().parents[1]
if str(RACINE_BACKEND) not in sys.path:
    sys.path.insert(0, str(RACINE_BACKEND))

from app import blockchain, config, scellement, service, stockage  # noqa: E402


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def texte(*lignes: str) -> bytes:
    return ("\n".join(lignes) + "\n").encode("utf-8")


FICHIERS_LOT1 = {
    "cv_aya_laghnam.pdf": texte(
        "CURRICULUM VITAE",
        "Aya Laghnam — Data & intégrité numérique",
        "Formation : Master Ingénierie des données",
        "Compétences : Python, React, cryptographie appliquée, Merkle, blockchain",
        "Expérience : stage 2025 chez VeriLot — conception de preuves d'intégrité",
        "Contact : aya.laghnam@exemple.fr",
    ),
    "lettre_motivation.txt": texte(
        "Madame, Monsieur,",
        "Passionnée par la vérification de l'intégrité des données, je souhaite rejoindre",
        "votre équipe pour concevoir des dispositifs probants et sobres.",
        "Les arbres de Merkle et les journaux scellés me semblent des outils essentiels",
        "pour garantir la confiance sans révéler les données elles-mêmes.",
        "Je reste à votre disposition pour un entretien.",
        "Bien cordialement, Aya Laghnam",
    ),
    "releve_notes.csv": texte(
        "semestre,unite,credits,note",
        "S5,Algorithmique avancée,6,16.5",
        "S5,Bases de données,6,15.0",
        "S5,Cryptographie appliquée,6,17.0",
        "S6,Sécurité des systèmes,6,16.0",
        "S6,Ingénierie logicielle,6,15.5",
        "S6,Projet intégrateur,12,18.0",
    ),
    "attestation_stage.pdf": texte(
        "ATTESTATION DE STAGE",
        "La société VeriLot atteste que Aya Laghnam a effectué un stage de 8 semaines",
        "au sein de l'équipe intégrité et preuves, du 2 juin au 25 juillet 2025.",
        "Missions : conception d'un arbre de Merkle, banc de tests d'altération,",
        "rédaction du dossier technique et présentation des résultats.",
        "Fait à Casablanca, le 28 juillet 2025.",
    ),
}

FICHIERS_LOT2 = {
    "budget_previsionnel.csv": texte(
        "poste,prevu_2026,realise_2025",
        "Logistique,12000,11450",
        "Formation,4800,4200",
        "Communication,3500,3880",
        "Matériel informatique,7200,6950",
        "Fonctionnement,2100,1950",
        "Total,29600,28430",
    ),
    "factures_fournisseurs.csv": texte(
        "fournisseur,montant,échéance,statut",
        "Acme Logistique,3200,2026-01-31,payée",
        "Globex Formation,1500,2026-02-15,en attente",
        "Initech Matériel,2800,2026-02-28,en attente",
        "Umbrella Conseil,900,2026-01-20,payée",
    ),
    "tresorerie_janvier.csv": texte(
        "date,entrées,sorties,solde",
        "2026-01-01,18500,0,18500",
        "2026-01-08,4200,3200,19500",
        "2026-01-15,0,1500,18000",
        "2026-01-22,6500,2800,21700",
        "2026-01-31,0,900,20800",
    ),
    "rapport_financier.txt": texte(
        "RAPPORT FINANCIER ANNUEL 2025",
        "Les ressources de l'association ont progressé de 4,2 % par rapport à 2024.",
        "Les dépenses de fonctionnement restent maîtrisées malgré la hausse des coûts",
        "de logistique. Le résultat de l'exercice est excédentaire de 1 170 euros.",
        "Le budget prévisionnel 2026 consolide les actions de formation et de conseil.",
        "Le conseil d'administration approuve les comptes à l'unanimité.",
    ),
    "modele_courrier.txt": texte(
        "Objet : convocation à l'assemblée générale ordinaire",
        "Madame, Monsieur, membres de l'association,",
        "Vous êtes conviés à l'assemblée générale ordinaire qui se tiendra le",
        "14 mars 2026 à 18 heures au siège de l'association.",
        "Ordre du jour : rapport moral, rapport financier, budget prévisionnel,",
        "renouvellement partiel du conseil d'administration, questions diverses.",
        "Le président, association VeriLot.",
    ),
}

FICHIERS_LOT3 = {
    "temperatures_janvier.csv": texte(
        "horodatage,sonde,temperature_c,humidite_pct",
        "2026-01-15T06:00:00Z,A1,4.2,58",
        "2026-01-15T06:00:00Z,B2,5.1,55",
        "2026-01-15T12:00:00Z,A1,6.8,52",
        "2026-01-15T12:00:00Z,B2,7.3,49",
        "2026-01-15T18:00:00Z,A1,5.4,56",
        "2026-01-15T18:00:00Z,B2,5.9,57",
    ),
    "journal_acces.log": texte(
        "2026-01-15 07:42:11 acces badge #1042 porte nord OK",
        "2026-01-15 08:05:37 acces badge #1188 porte sud OK",
        "2026-01-15 09:17:02 refus badge inconnu porte nord",
        "2026-01-15 11:30:45 acces badge #1042 quai livraison OK",
        "2026-01-15 16:58:19 acces badge #1201 porte sud OK",
        "2026-01-15 18:02:00 fermeture entrepôt",
    ),
    "inventaire_palettes.csv": texte(
        "palette,référence,quantité,emplacement",
        "P-001,BAC-ALIM-25,48,Allée A rangée 2",
        "P-002,BAC-ALIM-25,48,Allée A rangée 3",
        "P-003,CARTON-40,120,Allée B rangée 1",
        "P-004,PRODUIT-X,36,Allée C rangée 4",
        "P-005,PRODUIT-Y,24,Allée C rangée 5",
    ),
}

FICHIERS_LOT4 = {
    "certificat_acme.txt": texte(
        "CERTIFICAT QUALITÉ FOURNISSEUR",
        "Fournisseur : Acme Logistique",
        "Audit réalisé le 9 janvier 2026 — score global 94/100",
        "Points forts : traçabilité, respect de la chaîne du froid, réactivité.",
        "Validité : 12 mois à compter de la date d'audit.",
    ),
    "audit_interne.txt": texte(
        "RAPPORT D'AUDIT INTERNE — ENTREPÔT",
        "Périmètre : réception, stockage, expédition.",
        "Écarts relevés : deux étiquettes illisibles en allée B, corrigées le jour même.",
        "Plan d'action : formation des nouveaux opérateurs en février 2026.",
        "Conclusion : maîtrise satisfaisante des procédures.",
    ),
    "modele_courrier.txt": FICHIERS_LOT2["modele_courrier.txt"],
}


def construire_fichiers(dico: dict[str, bytes]) -> list[dict]:
    resultat = []
    for nom, contenu in dico.items():
        if nom.endswith(".pdf"):
            type_mime = "application/pdf"
        elif nom.endswith(".csv"):
            type_mime = "text/csv"
        else:
            type_mime = "text/plain"
        resultat.append({"nom": nom, "contenu": contenu, "type_mime": type_mime})
    return resultat


def fichier_par_nom(lot_detail: dict, nom: str) -> dict:
    return next(f for f in lot_detail["fichiers"] if f["nom"] == nom)


def main() -> int:
    parseur = argparse.ArgumentParser(description="Jeu de démonstration VeriLot 2.0")
    parseur.add_argument("--reset", action="store_true", help="Effacer la base et la clé avant de générer.")
    args = parseur.parse_args()

    dossier = config.dossier_donnees()
    base = config.chemin_base()
    cle = config.chemin_cle_privee()
    if base.exists() or cle.exists():
        if not args.reset:
            print("Des données existent déjà. Relancez avec --reset pour régénérer la démonstration.")
            return 1
        for chemin in (base, cle, Path(str(base) + "-wal"), Path(str(base) + "-shm")):
            if chemin.exists():
                chemin.unlink()
    scellement._CACHE.clear()

    maintenant = datetime.now(timezone.utc)

    def il_y_a(jours: int, heures: int = 0, minutes: int = 0) -> str:
        return iso(maintenant - timedelta(days=jours, hours=heures, minutes=minutes))

    # Bloc génésis daté d'il y a six jours pour une chronologie lisible.
    stockage.initialiser_schema()
    genese = blockchain.miner_bloc(
        0,
        blockchain.HASH_GENESE,
        [],
        difficulte=config.difficulte_minage(),
        timestamp=il_y_a(6),
    )
    with stockage.base() as conn:
        service._inserer_bloc(conn, genese)
        service._journaliser(
            conn,
            "genese",
            "Bloc génésis scellé",
            f"Chaîne initialisée avec une difficulté de {genese['difficulte']} zéros hexadécimaux.",
            {"index": 0, "hash": genese["hash"]},
            cree_le=genese["timestamp"],
        )

    lot1 = service.creer_lot(
        "Dossier de candidature 2026",
        "Pièces justificatives du dossier de candidature au master ingénierie des données.",
        construire_fichiers(FICHIERS_LOT1),
        timestamp=il_y_a(5, 0, 45),
    )
    lot2 = service.creer_lot(
        "Budget association 2026",
        "Budget prévisionnel, factures, trésorerie et rapport financier de l'association.",
        construire_fichiers(FICHIERS_LOT2),
        timestamp=il_y_a(5, 0, 20),
    )
    service.miner_bloc(timestamp=il_y_a(5))

    # Vérifications du dossier de candidature : original accepté, copie modifiée rejetée.
    releve1 = fichier_par_nom(lot1, "releve_notes.csv")
    contenu_notes = FICHIERS_LOT1["releve_notes.csv"]
    service.verifier_fichier(
        lot1["lot"]["id"], releve1["id"], contenu_notes, "releve_notes.csv", timestamp=il_y_a(4, 0, 48)
    )
    modifie = contenu_notes.replace(b"17.0", b"19.0")
    service.verifier_fichier(
        lot1["lot"]["id"],
        releve1["id"],
        modifie,
        "releve_notes_modifie.csv",
        timestamp=il_y_a(4, 0, 40),
    )

    lot3 = service.creer_lot(
        "Relevés capteurs entrepôt",
        "Températures, journal d'accès et inventaire des palettes de l'entrepôt nord.",
        construire_fichiers(FICHIERS_LOT3),
        timestamp=il_y_a(3, 0, 40),
    )
    service.miner_bloc(timestamp=il_y_a(3, 0, 25))

    lot4 = service.creer_lot(
        "Certificats qualité fournisseurs",
        "Certificats et audits fournisseurs en attente d'ancrage dans le prochain bloc.",
        construire_fichiers(FICHIERS_LOT4),
        timestamp=il_y_a(2, 0, 10),
    )

    budget2 = fichier_par_nom(lot2, "budget_previsionnel.csv")
    service.verifier_fichier(
        lot2["lot"]["id"],
        budget2["id"],
        FICHIERS_LOT2["budget_previsionnel.csv"],
        "budget_previsionnel.csv",
        timestamp=il_y_a(2, 0, 5),
    )
    temperatures = fichier_par_nom(lot3, "temperatures_janvier.csv")
    service.verifier_fichier(
        lot3["lot"]["id"],
        temperatures["id"],
        FICHIERS_LOT3["temperatures_janvier.csv"],
        "temperatures_janvier.csv",
        timestamp=il_y_a(1, 0, 30),
    )

    # Vérification d'un passeport autonome (original du budget).
    passeport = service.construire_passeport(lot2["lot"]["id"], budget2["id"])
    service.verifier_passeport(
        passeport,
        FICHIERS_LOT2["budget_previsionnel.csv"],
        nom_fichier="budget_previsionnel.csv",
        source="passeport",
        timestamp=il_y_a(0, 2, 0),
    )

    analytique = service.analytique()
    print("Démonstration VeriLot 2.0 générée.")
    print(f"  Lots            : {analytique['lots']['total']} ({analytique['lots']['ancres']} ancrés, {analytique['lots']['enAttente']} en attente)")
    print(f"  Fichiers        : {analytique['fichiers']['total']} ({analytique['fichiers']['tailleTotale']} octets)")
    print(f"  Blocs           : {analytique['chaine']['nombreBlocs']} (hauteur {analytique['chaine']['hauteur']}, chaîne valide : {analytique['chaine']['valide']})")
    print(f"  Vérifications   : {analytique['verifications']['total']} (taux de réussite {analytique['verifications']['tauxReussite']} %)")
    print(f"  Doublons        : {analytique['doublons']['groupes']} groupe(s), {analytique['doublons']['fichiers']} fichier(s)")
    print(f"  Racine lot 1    : {lot1['lot']['racine']}")
    print(f"  Racine lot 2    : {lot2['lot']['racine']}")
    print(f"  Racine lot 3    : {lot3['lot']['racine']}")
    print(f"  Racine lot 4    : {lot4['lot']['racine']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
