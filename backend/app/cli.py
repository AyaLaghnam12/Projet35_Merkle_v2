"""Interface en ligne de commande : vérification hors ligne d'un passeport VeriLot."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import merkle, passeport


def _commande_verifier_passeport(args: argparse.Namespace) -> int:
    chemin_passeport = Path(args.passeport)
    chemin_fichier = Path(args.fichier)
    if not chemin_passeport.is_file():
        print(f"Erreur : passeport introuvable : {chemin_passeport}", file=sys.stderr)
        return 2
    if not chemin_fichier.is_file():
        print(f"Erreur : fichier introuvable : {chemin_fichier}", file=sys.stderr)
        return 2
    try:
        document = json.loads(chemin_passeport.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"Erreur : passeport JSON illisible ({exc}).", file=sys.stderr)
        return 2
    contenu = chemin_fichier.read_bytes()
    try:
        resultat = passeport.verifier_passeport_pur(
            document, contenu, cle_publique_attendue=args.cle_publique
        )
    except passeport.PasseportInvalide as exc:
        print(f"Passeport invalide : {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(resultat, ensure_ascii=False, indent=2))
    else:
        print("VeriLot 2.0 - vérification hors ligne d'un passeport de preuve")
        print("=" * 62)
        print(f"Fichier  : {resultat['fichier']['nom']}")
        print(f"Lot      : {resultat['lot']['nom']} (#{resultat['lot']['id']})")
        print(f"Bloc     : #{resultat['bloc']['index']} ({str(resultat['bloc']['hash'])[:16]}…)")
        print(f"Verdict  : {resultat['verdict'].upper()}")
        print("-" * 62)
        for controle in resultat["controles"]:
            marque = "OK   " if controle["statut"] == "ok" else "ECHEC"
            print(f"[{marque}] {controle['libelle']}")
            print(f"         {controle['detail']}")
        print("-" * 62)
        print(resultat["resume"])
        if args.cle_publique:
            print("Clé d'autorité épinglée par l'option --cle-publique.")
        else:
            print(
                "Astuce : épinglez la clé d'autorité avec --cle-publique pour "
                "une confiance hors ligne complète."
            )
    return 0 if resultat["valide"] else 1


def _commande_empreinte(args: argparse.Namespace) -> int:
    chemin = Path(args.fichier)
    if not chemin.is_file():
        print(f"Erreur : fichier introuvable : {chemin}", file=sys.stderr)
        return 2
    contenu = chemin.read_bytes()
    print(f"Empreinte SHA 256 : {merkle.hacher_fichier(contenu)}")
    print(f"Feuille de Merkle : {merkle.hacher_feuille(contenu)}")
    return 0


def construire_parseur() -> argparse.ArgumentParser:
    parseur = argparse.ArgumentParser(
        prog="verilot",
        description="Outils hors ligne de VeriLot 2.0 (preuves de Merkle et passeports).",
    )
    sous = parseur.add_subparsers(dest="commande", required=True)

    verifier = sous.add_parser(
        "verifier-passeport",
        help="Vérifier un fichier contre un passeport de preuve JSON, sans serveur.",
    )
    verifier.add_argument("passeport", help="Chemin du passeport JSON exporté par VeriLot.")
    verifier.add_argument("fichier", help="Chemin du fichier à vérifier.")
    verifier.add_argument(
        "--cle-publique",
        dest="cle_publique",
        default=None,
        help="Clé publique Ed25519 de l'autorité à épingler (hexadécimal, 64 caractères).",
    )
    verifier.add_argument("--json", action="store_true", help="Afficher le résultat complet en JSON.")
    verifier.set_defaults(fonction=_commande_verifier_passeport)

    empreinte = sous.add_parser("empreinte", help="Afficher l'empreinte SHA 256 et la feuille Merkle d'un fichier.")
    empreinte.add_argument("fichier", help="Chemin du fichier.")
    empreinte.set_defaults(fonction=_commande_empreinte)
    return parseur


def main(argv: list[str] | None = None) -> int:
    parseur = construire_parseur()
    args = parseur.parse_args(argv)
    return int(args.fonction(args))


if __name__ == "__main__":
    raise SystemExit(main())
