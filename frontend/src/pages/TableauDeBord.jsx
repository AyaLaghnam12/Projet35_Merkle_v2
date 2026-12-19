import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  Blocks,
  Clock3,
  FileStack,
  Fingerprint,
  HardDrive,
  Layers3,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import { useRegistre } from '../contexte/Registre.jsx'
import { Badge, Bouton, Carte, Chargement, EtatVide, PageHeader } from '../composants/ui.jsx'
import { formatDateHeure, formatNombre, formatOctets, pourcentage, tempsRelatif } from '../utils/format.js'
import { get } from '../api.js'

const ICONES_ACTIVITE = {
  lot_cree: FileStack,
  bloc_mine: Blocks,
  lot_ancre: Layers3,
  verification: ShieldCheck,
  rejet: TriangleAlert,
  genese: Fingerprint,
}

export default function TableauDeBord() {
  const { analytique, chargementInitial, miner, minage } = useRegistre()
  const [journal, setJournal] = useState([])
  const [chargementJournal, setChargementJournal] = useState(true)

  useEffect(() => {
    let actif = true
    get('/journal?limite=8')
      .then((donnees) => {
        if (actif) setJournal(donnees)
      })
      .catch(() => {})
      .finally(() => {
        if (actif) setChargementJournal(false)
      })
    return () => {
      actif = false
    }
  }, [analytique])

  if (chargementInitial && !analytique) {
    return <Chargement texte="Chargement du tableau de bord…" />
  }

  const a = analytique || {}
  const verifs = a.verifications || {}
  const chaine = a.chaine || {}
  const lots = a.lots || {}
  const fichiers = a.fichiers || {}
  const preuves = a.preuves || {}
  const doublons = a.doublons || {}
  const serie = a.serie7Jours || []
  const maxSerie = Math.max(1, ...serie.map((j) => Math.max(j.lots || 0, j.verifications || 0, j.rejets || 0)))

  return (
    <div className="page-tableau">
      <PageHeader
        eyebrow="Vue d’ensemble"
        titre="Tableau de bord"
        sousTitre="Surveillez vos lots, vos ancrages et la santé cryptographique de la chaîne en un coup d’œil."
        actions={
          <Bouton
            icone={Blocks}
            onClick={miner}
            chargement={minage}
            disabled={(lots.enAttente || 0) === 0}
          >
            {(lots.enAttente || 0) > 0 ? `Miner ${lots.enAttente} lot(s)` : 'File d’attente vide'}
          </Bouton>
        }
      />

      <div className="grille-stats">
        <Stat
          icone={FileStack}
          etiquette="Lots suivis"
          valeur={formatNombre(lots.total || 0)}
          detail={`${formatNombre(lots.ancres || 0)} ancrés · ${formatNombre(lots.enAttente || 0)} en attente`}
          ton="vert"
        />
        <Stat
          icone={HardDrive}
          etiquette="Données protégées"
          valeur={formatNombre(fichiers.total || 0)}
          detail={`${formatOctets(fichiers.tailleTotale || 0)} au total`}
          ton="sable"
        />
        <Stat
          icone={ShieldCheck}
          etiquette="Vérifications"
          valeur={formatNombre(verifs.total || 0)}
          detail={
            verifs.total > 0
              ? `${pourcentage(verifs.tauxReussite, 1)} de réussite`
              : 'Aucune vérification encore'
          }
          ton="bleu"
        />
        <Stat
          icone={Activity}
          etiquette="Intégrité de la chaîne"
          valeur={chaine.valide ? 'Intègre' : 'Alerte'}
          detail={`${formatNombre(chaine.controlesOk || 0)}/${formatNombre(chaine.controlesTotal || 0)} contrôles valides`}
          ton={chaine.valide ? 'vert' : 'rouge'}
        />
      </div>

      <div className="grille-tableau">
        <Carte
          titre="Activité des 7 derniers jours"
          sousTitre="Lots créés, vérifications réalisées et rejets détectés."
          icone={Activity}
          className="carte--large"
        >
          <div className="graphique-barres" role="img" aria-label="Activité des sept derniers jours">
            {serie.map((jour) => (
              <div key={jour.date} className="graphique-barres__colonne">
                <div className="graphique-barres__pile">
                  <Barre valeur={jour.verifications} max={maxSerie} classe="graphique-barres__barre--verification" libelle={`${jour.verifications} vérifications`} />
                  <Barre valeur={jour.rejets} max={maxSerie} classe="graphique-barres__barre--rejet" libelle={`${jour.rejets} rejets`} />
                  <Barre valeur={jour.lots} max={maxSerie} classe="graphique-barres__barre--lot" libelle={`${jour.lots} lots`} />
                </div>
                <span className="graphique-barres__jour">{jour.libelle}</span>
              </div>
            ))}
          </div>
          <div className="legende">
            <span className="legende__item"><i className="legende__puce legende__puce--lot" />Lots</span>
            <span className="legende__item"><i className="legende__puce legende__puce--verification" />Vérifications</span>
            <span className="legende__item"><i className="legende__puce legende__puce--rejet" />Rejets</span>
          </div>
        </Carte>

        <Carte titre="Santé cryptographique" sousTitre="Ce que VeriLot garantit en ce moment." icone={Fingerprint}>
          <ul className="liste-sante">
            <SanteLigne
              etiquette="Ancrages en attente"
              valeur={formatNombre(lots.enAttente || 0)}
              ton={(lots.enAttente || 0) > 0 ? 'ambre' : 'vert'}
            />
            <SanteLigne
              etiquette="Profondeur moyenne des preuves"
              valeur={`${preuves.profondeurMoyenne ?? 0} niveau(x)`}
              ton="neutre"
            />
            <SanteLigne
              etiquette="Doublons de contenu détectés"
              valeur={doublons.groupes > 0 ? `${doublons.groupes} groupe(s)` : 'Aucun'}
              ton={doublons.groupes > 0 ? 'ambre' : 'vert'}
            />
            <SanteLigne
              etiquette="Compression de la preuve"
              valeur={preuves.facteurCompression ? `× ${formatNombre(preuves.facteurCompression)}` : '—'}
              ton="neutre"
            />
            <SanteLigne
              etiquette="Poids de la chaîne"
              valeur={formatOctets(preuves.poidsChaineOctets || 0)}
              ton="neutre"
            />
          </ul>
          {a.fileAttente && a.fileAttente.length > 0 ? (
            <div className="file-attente">
              <p className="file-attente__titre">File d’attente d’ancrage</p>
              <ul>
                {a.fileAttente.map((lot) => (
                  <li key={lot.id}>
                    <Link to={`/lots/${lot.id}`}>{lot.nom}</Link>
                    <span>{formatNombre(lot.nombreFichiers)} fichier(s)</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </Carte>
      </div>

      <div className="grille-tableau grille-tableau--bas">
        <Carte
          titre="Activité récente"
          sousTitre="Les derniers événements enregistrés par le registre."
          icone={Clock3}
          actions={
            <Link className="lien-action" to="/blockchain">
              Voir la chaîne <ArrowRight size={14} />
            </Link>
          }
        >
          {chargementJournal ? (
            <Chargement compact texte="Chargement du journal…" />
          ) : journal.length === 0 ? (
            <EtatVide
              icone={Clock3}
              titre="Aucune activité"
              texte="Créez un premier lot pour démarrer le registre."
            />
          ) : (
            <ul className="journal">
              {journal.map((entree) => {
                const Icone = ICONES_ACTIVITE[entree.type] || Activity
                return (
                  <li key={entree.id} className="journal__item">
                    <span className={`journal__icone journal__icone--${entree.type}`}>
                      <Icone size={15} />
                    </span>
                    <div className="journal__corps">
                      <div className="journal__ligne">
                        <strong>{entree.titre}</strong>
                        <span title={formatDateHeure(entree.creeLe)}>{tempsRelatif(entree.creeLe)}</span>
                      </div>
                      <p>{entree.detail}</p>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </Carte>

        <Carte
          titre="Dernières vérifications"
          sousTitre="Les contrôles les plus récents, acceptés ou rejetés."
          icone={ShieldCheck}
          actions={
            <Link className="lien-action" to="/verifier">
              Ouvrir le labo <ArrowRight size={14} />
            </Link>
          }
        >
          {a.dernieresVerifications && a.dernieresVerifications.length > 0 ? (
            <ul className="verifications-liste">
              {a.dernieresVerifications.map((v) => (
                <li key={v.id} className="verifications-liste__item">
                  <div className="verifications-liste__gauche">
                    <span className={`pastille-statut ${v.resultat === 'valide' ? 'pastille-statut--ok' : 'pastille-statut--ko'}`}>
                      {v.resultat === 'valide' ? <ShieldCheck size={13} /> : <TriangleAlert size={13} />}
                    </span>
                    <div>
                      <strong>{v.nomFichier || 'Fichier'}</strong>
                      <span>{v.lotNom || 'Lot inconnu'}</span>
                    </div>
                  </div>
                  <div className="verifications-liste__droite">
                    <Badge variante={v.resultat === 'valide' ? 'vert' : 'rouge'}>
                      {v.resultat === 'valide' ? 'Valide' : 'Rejeté'}
                    </Badge>
                    <span className="verifications-liste__date">{tempsRelatif(v.creeLe)}</span>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <EtatVide icone={ShieldCheck} titre="Aucune vérification" texte="Les résultats des preuves apparaîtront ici." />
          )}
        </Carte>
      </div>
    </div>
  )
}

function Stat({ icone: Icone, etiquette, valeur, detail, ton }) {
  return (
    <article className={`stat stat--${ton}`}>
      <div className="stat__haut">
        <span className="stat__icone">
          <Icone size={18} />
        </span>
        <span className="stat__etiquette">{etiquette}</span>
      </div>
      <p className="stat__valeur">{valeur}</p>
      <p className="stat__detail">{detail}</p>
    </article>
  )
}

function Barre({ valeur, max, classe, libelle }) {
  const hauteur = valeur > 0 ? Math.max(6, (valeur / max) * 100) : 0
  if (valeur <= 0) return <span className="graphique-barres__barre graphique-barres__barre--vide" />
  return (
    <span
      className={`graphique-barres__barre ${classe}`}
      style={{ height: `${hauteur}%` }}
      title={libelle}
      aria-label={libelle}
    />
  )
}

function SanteLigne({ etiquette, valeur, ton }) {
  return (
    <li className="liste-sante__item">
      <span className="liste-sante__etiquette">{etiquette}</span>
      <span className={`liste-sante__valeur liste-sante__valeur--${ton}`}>{valeur}</span>
    </li>
  )
}
