import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Calendar,
  FilePlus2,
  Files,
  FolderOpen,
  PackagePlus,
  Search,
} from 'lucide-react'
import { get, postForm } from '../api.js'
import { useToast } from '../contexte/Toast.jsx'
import { useRegistre } from '../contexte/Registre.jsx'
import {
  Badge,
  Bouton,
  Carte,
  Chargement,
  EtatVide,
  Hash,
  Modale,
  PageHeader,
} from '../composants/ui.jsx'
import { UploadZone } from '../composants/UploadZone.jsx'
import { formatDateHeure, formatNombre, formatOctets, pluriel } from '../utils/format.js'

export default function Lots() {
  const { notifier } = useToast()
  const { recharger } = useRegistre()
  const [lots, setLots] = useState([])
  const [chargement, setChargement] = useState(true)
  const [recherche, setRecherche] = useState('')
  const [filtre, setFiltre] = useState('tous')
  const [ouvert, setOuvert] = useState(false)

  const charger = useCallback(async () => {
    setChargement(true)
    try {
      setLots(await get('/lots'))
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
    } finally {
      setChargement(false)
    }
  }, [notifier])

  useEffect(() => {
    charger()
  }, [charger])

  const lotsFiltres = useMemo(() => {
    const terme = recherche.trim().toLowerCase()
    return lots.filter((lot) => {
      if (filtre === 'ancres' && lot.statut !== 'ancre') return false
      if (filtre === 'attente' && lot.statut !== 'en_attente') return false
      if (!terme) return true
      return (
        lot.nom.toLowerCase().includes(terme) ||
        (lot.description || '').toLowerCase().includes(terme) ||
        String(lot.id) === terme
      )
    })
  }, [lots, recherche, filtre])

  async function surCree() {
    setOuvert(false)
    await Promise.all([charger(), recharger()])
  }

  return (
    <div>
      <PageHeader
        eyebrow="Registre des données"
        titre="Lots de données"
        sousTitre="Chaque lot rassemble des fichiers, calcule une racine de Merkle et peut être ancré dans la chaîne."
        actions={
          <Bouton icone={PackagePlus} onClick={() => setOuvert(true)}>
            Nouveau lot
          </Bouton>
        }
      />

      <Carte>
        <div className="barre-outils">
          <label className="champ-recherche">
            <Search size={16} />
            <input
              type="search"
              placeholder="Rechercher un lot par nom ou numéro…"
              value={recherche}
              onChange={(e) => setRecherche(e.target.value)}
            />
          </label>
          <div className="filtres" role="radiogroup" aria-label="Filtrer les lots">
            {[
              ['tous', 'Tous'],
              ['ancres', 'Ancrés'],
              ['attente', 'En attente'],
            ].map(([valeur, libelle]) => (
              <button
                key={valeur}
                type="button"
                role="radio"
                aria-checked={filtre === valeur}
                className={`filtre ${filtre === valeur ? 'filtre--actif' : ''}`}
                onClick={() => setFiltre(valeur)}
              >
                {libelle}
              </button>
            ))}
          </div>
        </div>

        {chargement ? (
          <Chargement texte="Chargement des lots…" />
        ) : lots.length === 0 ? (
          <EtatVide
            icone={FolderOpen}
            titre="Aucun lot pour le moment"
            texte="Créez un lot à partir de vos fichiers : VeriLot calculera leurs empreintes et la racine de Merkle."
            action={
              <Bouton icone={PackagePlus} onClick={() => setOuvert(true)}>
                Créer un lot
              </Bouton>
            }
          />
        ) : lotsFiltres.length === 0 ? (
          <EtatVide
            icone={Search}
            titre="Aucun résultat"
            texte="Aucun lot ne correspond à cette recherche."
          />
        ) : (
          <div className="liste-lots">
            {lotsFiltres.map((lot) => (
              <Link key={lot.id} to={`/lots/${lot.id}`} className="carte-lot">
                <div className="carte-lot__haut">
                  <div className="carte-lot__identite">
                    <span className="carte-lot__numero">Lot #{lot.id}</span>
                    <h3>{lot.nom}</h3>
                    {lot.description ? <p>{lot.description}</p> : null}
                  </div>
                  <Badge variante={lot.statut === 'ancre' ? 'vert' : 'ambre'}>
                    {lot.statut === 'ancre' ? 'Ancré' : 'En attente'}
                  </Badge>
                </div>

                <div className="carte-lot__meta">
                  <span><Files size={14} /> {pluriel(lot.nombreFichiers, 'fichier')}</span>
                  <span><Calendar size={14} /> {formatDateHeure(lot.creeLe)}</span>
                  <span>{formatOctets(lot.tailleTotale)}</span>
                  {lot.doublons > 0 ? <span className="carte-lot__alerte">{lot.doublons} doublon(s)</span> : null}
                </div>

                <div className="carte-lot__racine">
                  <span className="carte-lot__libelle">Racine de Merkle</span>
                  <Hash valeur={lot.racine} debut={14} fin={10} />
                </div>

                <div className="carte-lot__pied">
                  <span className="carte-lot__ancrage">
                    {lot.statut === 'ancre'
                      ? `Ancré dans le bloc #${lot.blocIndex}`
                      : 'En attente d’ancrage dans le prochain bloc'}
                  </span>
                  <span className="carte-lot__ouvrir">
                    Ouvrir <ArrowRight size={14} />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </Carte>

      <ModaleCreation ouverte={ouvert} surFermer={() => setOuvert(false)} surCree={surCree} />
    </div>
  )
}

function ModaleCreation({ ouverte, surFermer, surCree }) {
  const { notifier } = useToast()
  const [nom, setNom] = useState('')
  const [description, setDescription] = useState('')
  const [fichiers, setFichiers] = useState([])
  const [envoi, setEnvoi] = useState(false)

  function reinitialiser() {
    setNom('')
    setDescription('')
    setFichiers([])
  }

  function fermer() {
    if (envoi) return
    reinitialiser()
    surFermer()
  }

  async function soumettre(evenement) {
    evenement.preventDefault()
    if (!nom.trim()) {
      notifier('Le nom du lot est obligatoire.', 'erreur')
      return
    }
    if (fichiers.length === 0) {
      notifier('Ajoutez au moins un fichier au lot.', 'erreur')
      return
    }
    setEnvoi(true)
    try {
      const form = new FormData()
      form.append('nom', nom.trim())
      form.append('description', description.trim())
      for (const fichier of fichiers) form.append('fichiers', fichier)
      const resultat = await postForm('/lots', form)
      notifier(`Lot « ${resultat.lot.nom} » créé (${resultat.fichiers.length} fichier(s)).`, 'succes')
      reinitialiser()
      surCree?.(resultat)
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
    } finally {
      setEnvoi(false)
    }
  }

  return (
    <Modale
      ouverte={ouverte}
      surFermer={fermer}
      titre="Créer un lot de données"
      sousTitre="Les empreintes SHA 256 et l’arbre de Merkle sont calculés automatiquement."
      taille="large"
    >
      <form className="formulaire" onSubmit={soumettre}>
        <label className="champ">
          <span>Nom du lot</span>
          <input
            type="text"
            value={nom}
            onChange={(e) => setNom(e.target.value)}
            placeholder="Ex. Dossier de candidature 2026"
            maxLength={140}
            required
          />
        </label>

        <label className="champ">
          <span>Description <small>(facultative)</small></span>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Contexte, origine ou usage prévu du lot…"
            rows={3}
            maxLength={600}
          />
        </label>

        <div className="champ">
          <span>Fichiers du lot</span>
          <UploadZone
            fichiers={fichiers}
            plusieurs
            libelle="Déposez vos fichiers ici"
            sousLibelle="ou cliquez pour les sélectionner — ils ne quittent pas votre machine pour le calcul de la racine"
            onAjouter={(nouveaux) => setFichiers((courants) => [...courants, ...nouveaux])}
            onRetirer={(index) => setFichiers((courants) => courants.filter((_, i) => i !== index))}
            desactive={envoi}
          />
        </div>

        {fichiers.length > 0 ? (
          <p className="formulaire__resume">
            <FilePlus2 size={15} />
            {pluriel(fichiers.length, 'fichier')} sélectionné(s), {formatOctets(fichiers.reduce((s, f) => s + f.size, 0))} au total.
          </p>
        ) : null}

        <div className="formulaire__actions">
          <Bouton variante="secondaire" onClick={fermer} disabled={envoi}>
            Annuler
          </Bouton>
          <Bouton type="submit" icone={PackagePlus} chargement={envoi}>
            Créer le lot
          </Bouton>
        </div>
      </form>
    </Modale>
  )
}
