import { useRef, useState } from 'react'
import { FileText, Plus, UploadCloud, X } from 'lucide-react'
import { formatOctets } from '../utils/format.js'

export function UploadZone({
  fichiers = [],
  onAjouter,
  onRetirer,
  plusieurs = false,
  accept,
  libelle = 'Déposez un fichier ici',
  sousLibelle = 'ou cliquez pour parcourir vos dossiers',
  compact = false,
  desactive = false,
}) {
  const [survol, setSurvol] = useState(false)
  const entree = useRef(null)

  function traiter(liste) {
    if (desactive) return
    const valides = Array.from(liste || []).filter((fichier) => fichier && fichier.size >= 0)
    if (valides.length > 0) onAjouter?.(plusieurs ? valides : [valides[0]])
  }

  function surDepot(evenement) {
    evenement.preventDefault()
    setSurvol(false)
    traiter(evenement.dataTransfer?.files)
  }

  function surSelection(evenement) {
    traiter(evenement.target.files)
    evenement.target.value = ''
  }

  function ouvrirSelecteur(evenement) {
    evenement.preventDefault()
    if (!desactive) entree.current?.click()
  }

  return (
    <div className={`zone-fichiers ${compact ? 'zone-fichiers--compact' : ''}`}>
      <div
        role="button"
        tabIndex={desactive ? -1 : 0}
        aria-disabled={desactive}
        className={`zone-depot ${survol ? 'zone-depot--survol' : ''} ${desactive ? 'zone-depot--desactive' : ''}`}
        onClick={ouvrirSelecteur}
        onKeyDown={(evenement) => {
          if (evenement.key === 'Enter' || evenement.key === ' ') ouvrirSelecteur(evenement)
        }}
        onDragEnter={(evenement) => {
          evenement.preventDefault()
          if (!desactive) setSurvol(true)
        }}
        onDragOver={(evenement) => evenement.preventDefault()}
        onDragLeave={(evenement) => {
          if (!evenement.currentTarget.contains(evenement.relatedTarget)) setSurvol(false)
        }}
        onDrop={surDepot}
      >
        <span className="zone-depot__icone">
          <UploadCloud size={compact ? 19 : 24} />
        </span>
        <div className="zone-depot__texte">
          <strong>{libelle}</strong>
          <span>{sousLibelle}</span>
        </div>
        <span className="zone-depot__bouton">
          <Plus size={14} /> Parcourir
        </span>
        <input
          ref={entree}
          type="file"
          className="sr-only"
          accept={accept}
          multiple={plusieurs}
          onChange={surSelection}
          disabled={desactive}
          tabIndex={-1}
        />
      </div>

      {fichiers.length > 0 ? (
        <ul className="liste-fichiers">
          {fichiers.map((fichier, index) => (
            <li key={`${fichier.name}-${fichier.size}-${index}`} className="liste-fichiers__item">
              <span className="liste-fichiers__icone">
                <FileText size={16} />
              </span>
              <span className="liste-fichiers__nom" title={fichier.name}>
                {fichier.name}
              </span>
              <span className="liste-fichiers__taille">{formatOctets(fichier.size)}</span>
              {onRetirer ? (
                <button
                  type="button"
                  className="bouton-icone bouton-icone--petit"
                  onClick={() => onRetirer(index)}
                  aria-label={`Retirer ${fichier.name}`}
                  disabled={desactive}
                >
                  <X size={14} />
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  )
}
