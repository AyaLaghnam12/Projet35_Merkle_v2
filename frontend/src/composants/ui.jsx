import { useEffect, useId, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Check, Copy, Inbox, Loader2, X } from 'lucide-react'

export function Badge({ variante = 'neutre', icone: Icone, children, className = '' }) {
  return (
    <span className={`badge badge--${variante} ${className}`}>
      {Icone ? <Icone size={12.5} strokeWidth={2.4} /> : null}
      <span>{children}</span>
    </span>
  )
}

export function Hash({
  valeur,
  debut = 10,
  fin = 6,
  complet = false,
  copiable = true,
  className = '',
}) {
  const [copie, setCopie] = useState(false)
  const minuteur = useRef(null)

  useEffect(() => () => window.clearTimeout(minuteur.current), [])

  if (!valeur) return <span className={`hash hash--vide ${className}`}>—</span>

  const texte = complet ? valeur : valeur.length <= debut + fin + 1 ? valeur : `${valeur.slice(0, debut)}…${valeur.slice(-fin)}`

  async function copier(evenement) {
    evenement.preventDefault()
    evenement.stopPropagation()
    let succes = false
    try {
      await navigator.clipboard.writeText(valeur)
      succes = true
    } catch {
      try {
        const zone = document.createElement('textarea')
        zone.value = valeur
        zone.style.position = 'fixed'
        zone.style.opacity = '0'
        document.body.appendChild(zone)
        zone.select()
        succes = document.execCommand('copy')
        document.body.removeChild(zone)
      } catch {
        succes = false
      }
    }
    if (succes) {
      setCopie(true)
      window.clearTimeout(minuteur.current)
      minuteur.current = window.setTimeout(() => setCopie(false), 1400)
    }
  }

  return (
    <span className={`hash ${complet ? 'hash--complet' : ''} ${className}`} title={valeur}>
      <span className="hash__texte">{texte}</span>
      {copiable ? (
        <button
          type="button"
          className="hash__copier"
          onClick={copier}
          aria-label={copie ? 'Hash copié' : 'Copier le hash'}
          title={copie ? 'Copié !' : 'Copier'}
        >
          {copie ? <Check size={13} /> : <Copy size={12.5} />}
        </button>
      ) : null}
    </span>
  )
}

export function Bouton({
  variante = 'primaire',
  taille = 'moyen',
  icone: Icone,
  chargement = false,
  children,
  className = '',
  type = 'button',
  disabled,
  ...props
}) {
  const tailleIcone = taille === 'petit' ? 14 : 16
  return (
    <button
      type={type}
      className={`btn btn--${variante} btn--${taille} ${className}`}
      disabled={disabled || chargement}
      {...props}
    >
      {chargement ? (
        <Loader2 size={tailleIcone} className="tourne" aria-hidden="true" />
      ) : Icone ? (
        <Icone size={tailleIcone} strokeWidth={2.2} aria-hidden="true" />
      ) : null}
      {children ? <span>{children}</span> : null}
    </button>
  )
}

export function Carte({
  titre,
  sousTitre,
  icone: Icone,
  actions,
  children,
  className = '',
  corpsClasse = '',
}) {
  return (
    <section className={`carte ${className}`}>
      {titre || actions ? (
        <header className="carte__entete">
          <div className="carte__titre-bloc">
            {Icone ? (
              <span className="carte__icone">
                <Icone size={17} />
              </span>
            ) : null}
            <div>
              {titre ? <h2 className="carte__titre">{titre}</h2> : null}
              {sousTitre ? <p className="carte__sous-titre">{sousTitre}</p> : null}
            </div>
          </div>
          {actions ? <div className="carte__actions">{actions}</div> : null}
        </header>
      ) : null}
      <div className={`carte__corps ${corpsClasse}`}>{children}</div>
    </section>
  )
}

export function Chargement({ texte = 'Chargement des données…', compact = false }) {
  return (
    <div className={`chargement ${compact ? 'chargement--compact' : ''}`} role="status">
      <Loader2 size={compact ? 17 : 24} className="tourne" />
      <span>{texte}</span>
    </div>
  )
}

export function EtatVide({ icone: Icone = Inbox, titre, texte, action }) {
  return (
    <div className="etat-vide">
      <span className="etat-vide__icone">
        <Icone size={24} />
      </span>
      <h3>{titre}</h3>
      {texte ? <p>{texte}</p> : null}
      {action ? <div className="etat-vide__action">{action}</div> : null}
    </div>
  )
}

export function Modale({ ouverte, surFermer, titre, sousTitre, children, taille = 'moyenne' }) {
  const idTitre = useId()
  const refFermeture = useRef(null)

  useEffect(() => {
    if (!ouverte) return undefined
    const surTouche = (evenement) => {
      if (evenement.key === 'Escape') surFermer?.()
    }
    document.addEventListener('keydown', surTouche)
    const ancien = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', surTouche)
      document.body.style.overflow = ancien
    }
  }, [ouverte, surFermer])

  if (!ouverte) return null

  return createPortal(
    <div
      className="modale-fond"
      onMouseDown={(evenement) => {
        if (evenement.target === refFermeture.current) surFermer?.()
      }}
    >
      <div
        ref={refFermeture}
        className={`modale modale--${taille}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={idTitre}
      >
        <header className="modale__entete">
          <div>
            <h2 id={idTitre}>{titre}</h2>
            {sousTitre ? <p>{sousTitre}</p> : null}
          </div>
          <button
            type="button"
            className="bouton-icone"
            onClick={surFermer}
            aria-label="Fermer la fenêtre"
          >
            <X size={18} />
          </button>
        </header>
        <div className="modale__corps">{children}</div>
      </div>
    </div>,
    document.body,
  )
}

export function Onglets({ onglets, actif, onChange }) {
  return (
    <div className="onglets" role="tablist" aria-label="Sections">
      {onglets.map((onglet) => {
        const Icone = onglet.icone
        return (
          <button
            key={onglet.id}
            type="button"
            role="tab"
            aria-selected={actif === onglet.id}
            className={`onglet ${actif === onglet.id ? 'onglet--actif' : ''}`}
            onClick={() => onChange(onglet.id)}
          >
            {Icone ? <Icone size={16} /> : null}
            <span>{onglet.libelle}</span>
            {onglet.badge !== undefined && onglet.badge !== null ? (
              <span className="onglet__badge">{onglet.badge}</span>
            ) : null}
          </button>
        )
      })}
    </div>
  )
}

export function PageHeader({ eyebrow, titre, sousTitre, actions, retour }) {
  return (
    <header className="entete-page">
      <div className="entete-page__texte">
        {retour ? <div className="entete-page__retour">{retour}</div> : null}
        {eyebrow ? <p className="surtitre">{eyebrow}</p> : null}
        <h1>{titre}</h1>
        {sousTitre ? <p className="entete-page__sous-titre">{sousTitre}</p> : null}
      </div>
      {actions ? <div className="entete-page__actions">{actions}</div> : null}
    </header>
  )
}

export function PastilleSource({ source }) {
  if (source === 'passeport') {
    return <Badge variante="violet">Passeport</Badge>
  }
  if (source === 'api') {
    return <Badge variante="bleu">API</Badge>
  }
  return <Badge variante="neutre">Interface</Badge>
}
