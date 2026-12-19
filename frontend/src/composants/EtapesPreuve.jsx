import { ArrowDown, ArrowLeft, ArrowRight, CheckCircle2, XCircle } from 'lucide-react'
import { Hash } from './ui.jsx'

export default function EtapesPreuve({ etapes, racineAttendue, racineCalculee, feuilleDepart }) {
  if (!Array.isArray(etapes)) return null

  const correspond = racineAttendue ? racineCalculee === racineAttendue : null

  return (
    <div className="etapes-preuve">
      {feuilleDepart ? (
        <div className="etape-point">
          <span className="etape-point__etiquette">Feuille de départ</span>
          <Hash valeur={feuilleDepart} complet />
        </div>
      ) : null}

      {etapes.length === 0 ? (
        <p className="etapes-preuve__vide">
          Preuve vide : ce lot ne contient qu’un seul fichier, la feuille est la racine.
        </p>
      ) : (
        <ol className="etapes-preuve__liste">
          {etapes.map((etape, index) => (
            <li key={`${index}-${etape.sortie}`} className="etape">
              <div className="etape__numero">{index + 1}</div>
              <div className="etape__contenu">
                <div className="etape__titre">
                  <span>
                    Hachage avec le frère {etape.position === 'gauche' ? 'à gauche' : 'à droite'}
                  </span>
                  <span className={`etape__sens etape__sens--${etape.position}`}>
                    {etape.position === 'gauche' ? <ArrowLeft size={13} /> : <ArrowRight size={13} />}
                    {etape.position}
                  </span>
                </div>
                <div className="etape__lignes">
                  <LigneHash libelle="Entrée gauche" valeur={etape.entreeGauche} />
                  <LigneHash libelle="Entrée droite" valeur={etape.entreeDroite} />
                  <div className="etape__fleche" aria-hidden="true">
                    <ArrowDown size={14} />
                    <span>SHA 256(0x01 || gauche || droite)</span>
                  </div>
                  <LigneHash libelle="Résultat" valeur={etape.sortie} accent />
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}

      {racineCalculee ? (
        <div className={`etape-point etape-point--final ${correspond === false ? 'etape-point--echec' : correspond === true ? 'etape-point--succes' : ''}`}>
          <div className="etape-point__haut">
            <span className="etape-point__etiquette">Racine reconstruite</span>
            {correspond === true ? (
              <span className="etape-point__statut etape-point__statut--ok"><CheckCircle2 size={14} /> identique à la racine attendue</span>
            ) : correspond === false ? (
              <span className="etape-point__statut etape-point__statut--ko"><XCircle size={14} /> différente de la racine attendue</span>
            ) : null}
          </div>
          <Hash valeur={racineCalculee} complet />
          {racineAttendue ? (
            <div className="etape-point__attendue">
              <span>Racine attendue</span>
              <Hash valeur={racineAttendue} complet />
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

function LigneHash({ libelle, valeur, accent = false }) {
  return (
    <div className={`ligne-hash ${accent ? 'ligne-hash--accent' : ''}`}>
      <span className="ligne-hash__libelle">{libelle}</span>
      <Hash valeur={valeur} complet />
    </div>
  )
}
