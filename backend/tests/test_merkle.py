import hashlib

import pytest

from app import merkle


def h(texte: str) -> str:
    return hashlib.sha256(texte.encode()).hexdigest()


def test_separation_de_domaine_feuille_et_noeud():
    contenu = b"budget 2026"
    feuille = merkle.hacher_feuille(contenu)
    assert feuille == hashlib.sha256(b"\x00" + contenu).hexdigest()
    assert feuille != merkle.hacher_fichier(contenu)
    gauche, droite = h("gauche"), h("droite")
    noeud = merkle.hacher_noeud(gauche, droite)
    assert noeud == hashlib.sha256(b"\x01" + bytes.fromhex(gauche) + bytes.fromhex(droite)).hexdigest()
    assert noeud != hashlib.sha256(bytes.fromhex(gauche) + bytes.fromhex(droite)).hexdigest()
    assert merkle.hacher_noeud(gauche, droite) != merkle.hacher_noeud(droite, gauche)


def test_arbre_a_deux_feuilles():
    a, b = h("a"), h("b")
    assert merkle.racine_merkle([a, b]) == merkle.hacher_noeud(a, b)


def test_feuille_impaire_dupliquee_et_marquee():
    a, b, c = h("a"), h("b"), h("c")
    niveaux = merkle.construire_niveaux([a, b, c])
    assert [len(n) for n in niveaux] == [4, 2, 1]
    assert niveaux[0][3] == {"hash": c, "duplique": True}
    assert niveaux[0][2] == {"hash": c, "duplique": False}
    racine = merkle.racine_merkle([a, b, c])
    assert racine == merkle.hacher_noeud(merkle.hacher_noeud(a, b), merkle.hacher_noeud(c, c))


@pytest.mark.parametrize("taille", range(1, 10))
def test_preuves_valides_pour_toutes_les_tailles(taille):
    feuilles = [h(f"fichier-{i}") for i in range(taille)]
    racine = merkle.racine_merkle(feuilles)
    for index, feuille in enumerate(feuilles):
        preuve = merkle.generer_preuve(feuilles, index)
        resultat = merkle.evaluer_preuve(feuille, preuve, racine)
        assert resultat["valide"] is True
        assert resultat["racineCalculee"] == racine
        assert resultat["profondeur"] == len(preuve)
        assert len(resultat["etapes"]) == len(preuve)
        for etape in resultat["etapes"]:
            assert etape["position"] in ("gauche", "droite")
            assert len(etape["sortie"]) == 64


def test_preuve_d_une_seule_feuille_est_vide():
    feuille = h("unique")
    preuve = merkle.generer_preuve([feuille], 0)
    assert preuve == []
    resultat = merkle.evaluer_preuve(feuille, preuve, feuille)
    assert resultat["valide"] is True
    assert resultat["etapes"] == []


def test_fichier_modifie_rejete():
    feuilles = [h(f"f-{i}") for i in range(5)]
    racine = merkle.racine_merkle(feuilles)
    preuve = merkle.generer_preuve(feuilles, 2)
    modifiee = h("f-2-modifie")
    resultat = merkle.evaluer_preuve(modifiee, preuve, racine)
    assert resultat["valide"] is False
    assert resultat["racineCalculee"] != racine


def test_frere_ou_position_alteres_rejetes():
    feuilles = [h(f"f-{i}") for i in range(4)]
    racine = merkle.racine_merkle(feuilles)
    preuve = merkle.generer_preuve(feuilles, 1)
    assert merkle.verifier_preuve(feuilles[1], preuve, racine)

    preuve_frere = [dict(preuve[0], hash=h("intrus"))] + preuve[1:]
    assert not merkle.verifier_preuve(feuilles[1], preuve_frere, racine)

    position_inverse = "droite" if preuve[0]["position"] == "gauche" else "gauche"
    preuve_position = [dict(preuve[0], position=position_inverse)] + preuve[1:]
    assert not merkle.verifier_preuve(feuilles[1], preuve_position, racine)

    assert not merkle.verifier_preuve(feuilles[1], preuve, h("autre-racine"))


def test_evaluation_detaille_les_etapes():
    feuilles = [h("a"), h("b")]
    preuve = merkle.generer_preuve(feuilles, 0)
    resultat = merkle.evaluer_preuve(feuilles[0], preuve)
    assert "valide" not in resultat
    etape = resultat["etapes"][0]
    assert etape["position"] == "droite"
    assert etape["entreeGauche"] == feuilles[0]
    assert etape["entreeDroite"] == feuilles[1]
    assert etape["sortie"] == merkle.hacher_noeud(feuilles[0], feuilles[1])


def test_entrees_invalides():
    with pytest.raises(merkle.PreuveInvalide):
        merkle.racine_merkle([])
    with pytest.raises(merkle.PreuveInvalide):
        merkle.generer_preuve([h("a")], 3)
    with pytest.raises(merkle.PreuveInvalide):
        merkle.generer_preuve([h("a")], -1)
    with pytest.raises(merkle.PreuveInvalide):
        merkle.evaluer_preuve("xyz", [])
    with pytest.raises(merkle.PreuveInvalide):
        merkle.evaluer_preuve(h("a"), [{"position": "milieu", "hash": h("b")}])
    with pytest.raises(merkle.PreuveInvalide):
        merkle.evaluer_preuve(h("a"), "pas-une-liste")  # type: ignore[arg-type]
    with pytest.raises(merkle.PreuveInvalide):
        merkle.hacher_noeud("ab", "cd")
