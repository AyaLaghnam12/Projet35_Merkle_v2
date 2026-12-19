import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  BadgeCheck,
  Blocks,
  Download,
  FileCheck2,
  FileSearch,
  Files,
  GitBranch,
  Hash as HashIcon,
  ShieldCheck,
} from 'lucide-react'
import { get, postForm, urlPasseport } from '../api.js'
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
import ArbreMerkle from '../composants/ArbreMerkle.jsx'
import EtapesPreuve from '../composants/EtapesPreuve.jsx'
import ResultatVerification from '../composants/ResultatVerification.jsx'
import { formatDateHeure, formatNombre, formatOctets, pluriel } from '../utils/format.js'

export default function DetailLot() {
  const { id } = useParams()
  const { notifier } = useToast()
  const { recharger } = useRegistre()
  const [detail, setDetail] = useState(null)
  const [chargement, setChargement] = useState(true)
  const [selectionId, setSelectionId] = useState(null)
  const [preuve, setPreuve] = useState(null)
  const [chargementPreuve, setChargementPreuve] = useState(false)
  const [verificationOuverte, setVerificationOuverte] = useState(false)

  const charger = useCallback(async () => {
    setChargement(true)
    try {
      const donnees = await get(`/lots/${id}`)
      setDetail(donnees)
      setSelectionId((courant) => {
        if (courant && donnees.fichiers.some((f) => f.id === courant)) return courant
        return donnees.fichiers[0]?.id ?? null
      })
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
      setDetail(null)
    } finally {
      setChargement(false)
    }
  }, [id, notifier])

  useEffect(() => {
    charger()
  }, [charger])

  useEffect(() => {
    if (!detail || !selectionId) {
      setPreuve(null)
      return
    }
    let actif = true
    setChargementPreuve(true)
    get(`/lots/${id}/fichiers/${selectionId}/preuve`)
      .then(async (donnees) => {
        let evaluation = null
        try {
          const { postJSON } = await import('../api.js')
          evaluation = await postJSON('/preuves/evaluer', {
            feuille: donnees.fichier.feuille,
            chemin: donnees.preuve,
            racineAttendue: donnees.racine,
          })
        } catch {
          evaluation = null
        }
        if (actif) setPreuve({ ...donnees, evaluation })
      })
      .catch((erreur) => {
        if (actif) {
          notifier(erreur.message, 'erreur')
          setPreuve(null)
        }
      })
      .finally(() => {
        if (actif) setChargementPreuve(false)
      })
    return () => {
      actif = false
    }
  }, [detail, id, selectionId, notifier])

  const fichierSelectionne = useMemo(
    () => detail?.fichiers.find((f) => f.id === selectionId) || null,
    [detail, selectionId],
  )

  if (chargement) return <Chargement texte="Chargement du lot…" />
  if (!detail) {
    return (
      <EtatVide
        icone={FileSearch}
        titre="Lot introuvable"
        texte="Ce lot n’existe pas ou n’est plus disponible."
        action={<Link className="btn btn--secondaire" to="/lots"><ArrowLeft size={16} /> Retour aux lots</Link>}
      />
    )
  }

  const { lot, fichiers, arbre, ancrage, doublons } = detail
  const ancre = lot.statut === 'ancre'

  return (
    <div>
      <PageHeader
        eyebrow={`Lot #${lot.id}`}
        titre={lot.nom}
        sousTitre={lot.description || 'Aucune description fournie pour ce lot.'}
        retour={
          <Link className="lien-retour" to="/lots">
            <ArrowLeft size={15} /> Tous les lots
          </Link>
        }
        actions={
          <Bouton icone={FileCheck2} onClick={() => setVerificationOuverte(true)} disabled={!fichierSelectionne}>
            Vérifier un fichier
          </Bouton>
        }
      />

      <div className="grille-detail">
        <Carte titre="Identité du lot" icone={BadgeCheck}>
          <div className="definition">
            <LigneDefinition libelle="Statut">
              <Badge variante={ancre ? 'vert' : 'ambre'}>{ancre ? 'Ancré' : 'En attente d’ancrage'}</Badge>
            </LigneDefinition>
            <LigneDefinition libelle="Créé le">{formatDateHeure(lot.creeLe)}</LigneDefinition>
            <LigneDefinition libelle="Fichiers">{pluriel(lot.nombreFichiers, 'fichier')}</LigneDefinition>
            <LigneDefinition libelle="Taille totale">{formatOctets(lot.tailleTotale)}</LigneDefinition>
            <LigneDefinition libelle="Profondeur de l’arbre">{arbre?.profondeur ?? 0} niveau(x)</LigneDefinition>
            <LigneDefinition libelle="Doublons">
              {doublons?.length > 0 ? (
                <span className="texte-ambre">{doublons.length} paire(s) détectée(s)</span>
              ) : (
                <span className="texte-vert">Aucun</span>
              )}
            </LigneDefinition>
          </div>
          <div className="bloc-racine">
            <span className="bloc-racine__libelle">Racine de Merkle du lot</span>
            <Hash valeur={lot.racine} complet />
          </div>
        </Carte>

        <Carte titre="Ancrage blockchain" icone={Blocks}>
          {ancrage ? (
            <div className="definition">
              <LigneDefinition libelle="Bloc">#{ancrage.blocIndex}</LigneDefinition>
              <LigneDefinition libelle="Horodatage">{formatDateHeure(ancrage.blocTimestamp)}</LigneDefinition>
              <LigneDefinition libelle="Hash du bloc">
                <Hash valeur={ancrage.blocHash} debut={12} fin={8} />
              </LigneDefinition>
              <LigneDefinition libelle="Transaction d’ancrage">
                <Hash valeur={ancrage.txHash} debut={12} fin={8} />
              </LigneDefinition>
              <LigneDefinition libelle="Ancrages dans le bloc">
                {ancrage.indexAncre + 1} / {ancrage.nombreAncres}
              </LigneDefinition>
              <LigneDefinition libelle="Nonce / difficulté">
                {formatNombre(ancrage.nonce)} / {ancrage.difficulte}
              </LigneDefinition>
            </div>
          ) : (
            <div className="ancrage-attente">
              <p>Ce lot est prêt, mais sa racine n’est pas encore inscrite dans la blockchain.</p>
              <p className="ancrage-attente__note">
                Il sera inclus dans le prochain bloc miné (ancrage groupé). Vous pouvez lancer le minage depuis le tableau de bord ou la page Blockchain.
              </p>
            </div>
          )}
        </Carte>
      </div>

      <Carte
        titre="Fichiers du lot"
        sousTitre="Sélectionnez un fichier pour afficher sa preuve de Merkle et le vérifier."
        icone={Files}
      >
        <div className="table-enveloppe">
          <table className="tableau">
            <thead>
              <tr>
                <th>Fichier</th>
                <th>Taille</th>
                <th>Empreinte SHA 256</th>
                <th>Feuille Merkle</th>
                <th>Statut</th>
              </tr>
            </thead>
            <tbody>
              {fichiers.map((fichier) => {
                const actif = fichier.id === selectionId
                return (
                  <tr
                    key={fichier.id}
                    className={actif ? 'tableau__ligne--active' : ''}
                    onClick={() => setSelectionId(fichier.id)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') setSelectionId(fichier.id)
                    }}
                    tabIndex={0}
                  >
                    <td>
                      <div className="tableau__fichier">
                        <span className="tableau__position">{fichier.position + 1}</span>
                        <span className="tableau__nom" title={fichier.nom}>{fichier.nom}</span>
                      </div>
                    </td>
                    <td>{formatOctets(fichier.taille)}</td>
                    <td><Hash valeur={fichier.empreinte} debut={10} fin={6} /></td>
                    <td><Hash valeur={fichier.feuille} debut={10} fin={6} /></td>
                    <td>
                      {fichier.doublon ? <Badge variante="ambre">Doublon</Badge> : <Badge variante="neutre">Unique</Badge>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        {doublons?.length > 0 ? (
          <div className="doublons">
            <strong>Doublons de contenu détectés</strong>
            <ul>
              {doublons.map((d) => (
                <li key={`${d.fichierId}-${d.autreFichierId}`}>
                  <span>{d.nom}</span>
                  <span className="doublons__fleche">↔</span>
                  <span>{d.autreNom}</span>
                  <span className="doublons__contexte">{d.memeLot ? 'dans le même lot' : `dans « ${d.autreLotNom} »`}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </Carte>

      <div className="grille-preuve">
        <Carte
          titre="Arbre de Merkle"
          sousTitre="Chaque feuille est le hash du fichier précédé de 0x00 ; chaque nœud combine ses deux enfants."
          icone={GitBranch}
        >
          <ArbreMerkle
            niveaux={arbre?.niveaux || []}
            feuilleActive={fichierSelectionne?.position ?? null}
          />
        </Carte>

        <Carte
          titre="Preuve d’inclusion"
          sousTitre={
            fichierSelectionne
              ? `Chemin de preuve pour « ${fichierSelectionne.nom} ».`
              : 'Sélectionnez un fichier pour voir sa preuve.'
          }
          icone={HashIcon}
          actions={
            fichierSelectionne && ancre ? (
              <a
                className="btn btn--secondaire btn--petit"
                href={urlPasseport(lot.id, fichierSelectionne.id)}
                download
              >
                <Download size={14} /> Passeport JSON
              </a>
            ) : null
          }
        >
          {!fichierSelectionne ? (
            <EtatVide icone={FileSearch} titre="Aucun fichier sélectionné" texte="Choisissez un fichier dans la table." />
          ) : chargementPreuve ? (
            <Chargement compact texte="Calcul de la preuve…" />
          ) : preuve ? (
            <>
              <div className="preuve-resume">
                <div className="preuve-resume__item">
                  <span>Fichier</span>
                  <strong>{preuve.fichier.nom}</strong>
                </div>
                <div className="preuve-resume__item">
                  <span>Profondeur</span>
                  <strong>{preuve.profondeur} étape(s)</strong>
                </div>
                <div className="preuve-resume__item">
                  <span>Racine du lot</span>
                  <Hash valeur={preuve.racine} debut={10} fin={8} />
                </div>
              </div>
              <EtapesPreuve
                etapes={preuve.evaluation?.etapes || []}
                racineAttendue={preuve.racine}
                racineCalculee={preuve.evaluation?.racineCalculee || preuve.racine}
                feuilleDepart={preuve.fichier.feuille}
              />
              {ancre ? (
                <p className="note-passeport">
                  <ShieldCheck size={15} />
                  Le passeport JSON contient cette preuve, la transaction d’ancrage, la preuve Merkle du bloc et la signature Ed25519. Il peut être vérifié hors ligne.
                </p>
              ) : (
                <p className="note-passeport note-passeport--attente">
                  Le passeport de preuve sera disponible après l’ancrage du lot dans la blockchain.
                </p>
              )}
            </>
          ) : (
            <EtatVide icone={FileSearch} titre="Preuve indisponible" texte="Impossible de charger la preuve pour ce fichier." />
          )}
        </Carte>
      </div>

      <ModaleVerification
        ouverte={verificationOuverte}
        surFermer={() => setVerificationOuverte(false)}
        lot={lot}
        fichier={fichierSelectionne}
        surVerifie={async () => {
          await recharger()
        }}
      />
    </div>
  )
}

function LigneDefinition({ libelle, children }) {
  return (
    <div className="definition__ligne">
      <span className="definition__libelle">{libelle}</span>
      <div className="definition__valeur">{children}</div>
    </div>
  )
}



function ModaleVerification({ ouverte, surFermer, lot, fichier, surVerifie }) {
  const { notifier } = useToast()
  const [fichierChoisi, setFichierChoisi] = useState([])
  const [chargement, setChargement] = useState(false)
  const [resultat, setResultat] = useState(null)

  useEffect(() => {
    if (ouverte) {
      setFichierChoisi([])
      setResultat(null)
    }
  }, [ouverte, fichier?.id])

  async function verifier() {
    if (!fichier || fichierChoisi.length === 0) {
      notifier('Sélectionnez le fichier à comparer.', 'erreur')
      return
    }
    setChargement(true)
    try {
      const form = new FormData()
      form.append('fichier', fichierChoisi[0])
      const reponse = await postForm(`/lots/${lot.id}/fichiers/${fichier.id}/verifier`, form)
      setResultat(reponse)
      notifier(reponse.valide ? 'Vérification réussie : fichier authentique.' : 'Vérification terminée : fichier rejeté.', reponse.valide ? 'succes' : 'erreur')
      await surVerifie?.()
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
    } finally {
      setChargement(false)
    }
  }

  return (
    <Modale
      ouverte={ouverte}
      surFermer={surFermer}
      titre="Vérifier un fichier"
      sousTitre={fichier ? `Comparaison avec « ${fichier.nom} » (lot #${lot.id})` : undefined}
      taille="large"
    >
      <div className="formulaire">
        <div className="note-contexte">
          <strong>Fichier de référence</strong>
          <span>{fichier?.nom}</span>
          <Hash valeur={fichier?.empreinte} debut={12} fin={10} />
        </div>
        <div className="champ">
          <span>Fichier à vérifier</span>
          <UploadZone
            fichiers={fichierChoisi}
            onAjouter={(nouveaux) => setFichierChoisi(nouveaux.slice(0, 1))}
            onRetirer={() => setFichierChoisi([])}
            libelle="Déposez le fichier à contrôler"
            sousLibelle="L’original sera accepté, une copie modifiée sera rejetée."
            compact
            desactive={chargement}
          />
        </div>
        <div className="formulaire__actions">
          <Bouton variante="secondaire" onClick={surFermer}>Fermer</Bouton>
          <Bouton icone={FileCheck2} onClick={verifier} chargement={chargement} disabled={fichierChoisi.length === 0}>
            Lancer la vérification
          </Bouton>
        </div>
        {resultat ? (
          <div className="resultat-verification">
            <ResultatVerification resultat={resultat} titre="Verdict de vérification" />
            {resultat.etapes ? (
              <Carte titre="Reconstruction de la preuve" icone={HashIcon} className="carte--interne">
                <EtapesPreuve
                  etapes={resultat.etapes}
                  racineAttendue={resultat.racineAttendue}
                  racineCalculee={resultat.racineCalculee}
                  feuilleDepart={resultat.feuilleCalculee}
                />
              </Carte>
            ) : null}
          </div>
        ) : null}
      </div>
    </Modale>
  )
}
