import { AlertTriangle, BadgeCheck, CheckCircle2, Circle, ShieldAlert, XCircle } from 'lucide-react'
import { Hash } from './ui.jsx'

const ICONES = {
  empreinte: BadgeCheck,
  feuille: Circle,
  preuve: CheckCircle2,
  transaction: Circle,
  preuveBloc: Circle,
  ancrage: ShieldAlert,
  consensus: ShieldAlert,
  blockchain: ShieldAlert,
  signature: BadgeCheck,
}

export default function ResultatVerification({ resultat, titre }) {
  if (!resultat) return null
  const valide = Boolean(resultat.valide)
  const controles = resultat.controles || []

  return (
    <div className={`resultat ${valide ? 'resultat--valide' : 'resultat--rejete'}`}>
      <div className="resultat__banniere">
        <span className="resultat__icone">
          {valide ? <CheckCircle2 size={28} /> : <XCircle size={28} />}
        </span>
        <div className="resultat__texte">
          <p className="resultat__sur-titre">{titre || 'Résultat de la vérification'}</p>
          <h3>{resultat.verdict || (valide ? 'Preuve valide' : 'Preuve rejetée')}</h3>
          <p>{resultat.resume}</p>
        </div>
      </div>

      {controles.length > 0 ? (
        <div className="resultat__controles">
          {controles.map((controle) => {
            const Icone = ICONES[controle.cle] || (controle.statut === 'ok' ? CheckCircle2 : AlertTriangle)
            const ok = controle.statut === 'ok'
            return (
              <div key={controle.cle} className={`controle ${ok ? 'controle--ok' : 'controle--echec'}`}>
                <span className="controle__icone">
                  <Icone size={16} />
                </span>
                <div className="controle__corps">
                  <div className="controle__haut">
                    <strong>{controle.libelle}</strong>
                    <span className={`controle__statut ${ok ? 'controle__statut--ok' : 'controle__statut--ko'}`}>
                      {ok ? 'Conforme' : 'Échec'}
                    </span>
                  </div>
                  <p>{controle.detail}</p>
                  {controle.valeurs ? <Valeurs valeurs={controle.valeurs} /> : null}
                </div>
              </div>
            )
          })}
        </div>
      ) : null}

      <div className="resultat__empreintes">
        {resultat.empreinteCalculee ? (
          <Empreinte libelle="Empreinte calculée" valeur={resultat.empreinteCalculee} />
        ) : null}
        {resultat.empreinteAttendue ? (
          <Empreinte libelle="Empreinte attendue" valeur={resultat.empreinteAttendue} />
        ) : null}
        {resultat.racineCalculee ? (
          <Empreinte libelle="Racine calculée" valeur={resultat.racineCalculee} />
        ) : null}
        {resultat.racineAttendue ? (
          <Empreinte libelle="Racine attendue" valeur={resultat.racineAttendue} />
        ) : null}
      </div>
    </div>
  )
}

function Empreinte({ libelle, valeur }) {
  return (
    <div className="resultat__empreinte">
      <span>{libelle}</span>
      <Hash valeur={valeur} complet />
    </div>
  )
}

function Valeurs({ valeurs }) {
  const entrees = Object.entries(valeurs).filter(([, valeur]) => valeur !== null && valeur !== undefined && valeur !== '')
  if (entrees.length === 0) return null
  return (
    <div className="controle__valeurs">
      {entrees.map(([cle, valeur]) => (
        <div key={cle} className="controle__valeur">
          <span className="controle__valeur-cle">{cle}</span>
          {typeof valeur === 'string' && /^[0-9a-f]{16,}$/i.test(valeur) ? (
            <Hash valeur={valeur} debut={12} fin={8} />
          ) : (
            <code>{String(valeur)}</code>
          )}
        </div>
      ))}
    </div>
  )
}
