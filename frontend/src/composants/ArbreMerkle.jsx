import { useMemo } from 'react'
import { Hash } from './ui.jsx'

/**
 * Visualisation compacte d'un arbre de Merkle.
 * `niveaux` : tableau du bas (feuilles) vers le haut (racine),
 * chaque noeud = { hash, duplique }.
 */
export default function ArbreMerkle({
  niveaux,
  feuilleActive = null,
  titre = 'Arbre de Merkle',
}) {
  const niveauxAffiches = useMemo(() => {
    if (!Array.isArray(niveaux) || niveaux.length === 0) return []
    // Afficher du haut (racine) vers le bas (feuilles) pour la lecture.
    return [...niveaux].reverse()
  }, [niveaux])

  if (niveauxAffiches.length === 0) {
    return <p className="arbre-vide">Aucun arbre à afficher.</p>
  }

  const profondeur = niveauxAffiches.length - 1

  return (
    <div className="arbre-merkle">
      <div className="arbre-merkle__entete">
        <span className="arbre-merkle__titre">{titre}</span>
        <span className="arbre-merkle__meta">
          {profondeur} niveau{profondeur > 1 ? 'x' : ''} de hachage
        </span>
      </div>
      <div className="arbre-merkle__niveaux">
        {niveauxAffiches.map((niveau, indexRenverse) => {
          const hauteur = profondeur - indexRenverse // 0 = feuilles
          const estRacine = hauteur === profondeur
          const estFeuilles = hauteur === 0
          const libelle = estRacine ? 'Racine' : estFeuilles ? 'Feuilles' : `Niveau ${hauteur}`
          return (
            <div
              key={`${hauteur}-${niveau.length}`}
              className={`arbre-niveau ${estRacine ? 'arbre-niveau--racine' : ''} ${estFeuilles ? 'arbre-niveau--feuilles' : ''}`}
            >
              <div className="arbre-niveau__etiquette">
                <span className="arbre-niveau__nom">{libelle}</span>
                <span className="arbre-niveau__nombre">{niveau.length}</span>
              </div>
              <div className="arbre-niveau__noeuds">
                {niveau.map((noeud, index) => {
                  const actif = estFeuilles && feuilleActive !== null && index === feuilleActive
                  return (
                    <div
                      key={`${hauteur}-${index}-${noeud.hash.slice(0, 8)}`}
                      className={`noeud-merkle ${estRacine ? 'noeud-merkle--racine' : ''} ${estFeuilles ? 'noeud-merkle--feuille' : ''} ${actif ? 'noeud-merkle--actif' : ''} ${noeud.duplique ? 'noeud-merkle--duplique' : ''}`}
                      title={noeud.hash}
                    >
                      <div className="noeud-merkle__sommet">
                        <span className="noeud-merkle__index">
                          {estRacine ? 'R' : estFeuilles ? `F${index + 1}` : `N${index + 1}`}
                        </span>
                        {noeud.duplique ? <span className="noeud-merkle__doublon">dupliqué</span> : null}
                        {actif ? <span className="noeud-merkle__cible">cible</span> : null}
                      </div>
                      <Hash valeur={noeud.hash} debut={8} fin={6} className="noeud-merkle__hash" />
                    </div>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
