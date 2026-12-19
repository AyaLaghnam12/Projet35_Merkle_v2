import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ArrowRightLeft,
  Beaker,
  FileCheck2,
  FlaskConical,
  History,
  ShieldCheck,
  ShieldQuestion,
  Wand2,
} from 'lucide-react'
import { get, postForm, postJSON } from '../api.js'
import { useToast } from '../contexte/Toast.jsx'
import { useRegistre } from '../contexte/Registre.jsx'
import {
  Badge,
  Bouton,
  Carte,
  Chargement,
  EtatVide,
  Hash,
  Onglets,
  PageHeader,
  PastilleSource,
} from '../composants/ui.jsx'
import { UploadZone } from '../composants/UploadZone.jsx'
import EtapesPreuve from '../composants/EtapesPreuve.jsx'
import ResultatVerification from '../composants/ResultatVerification.jsx'
import { basculerDernierCaractere, formatDateHeure, formatNombre, tempsRelatif } from '../utils/format.js'

const ONGLET = [
  { id: 'passeport', libelle: 'Passeport autonome', icone: ShieldCheck },
  { id: 'labo', libelle: 'Labo d’altération', icone: FlaskConical },
  { id: 'historique', libelle: 'Historique', icone: History },
]

export default function Verification() {
  const [actif, setActif] = useState('passeport')
  return (
    <div>
      <PageHeader
        eyebrow="Confiance sans divulgation"
        titre="Vérification et laboratoire"
        sousTitre="Vérifiez un passeport hors ligne, testez une altération de preuve ou consultez l’historique des contrôles."
      />
      <Onglets onglets={ONGLET} actif={actif} onChange={setActif} />
      <div className="onglet-contenu">
        {actif === 'passeport' ? <VerifierPasseport /> : null}
        {actif === 'labo' ? <LaboAlteration /> : null}
        {actif === 'historique' ? <Historique /> : null}
      </div>
    </div>
  )
}

function VerifierPasseport() {
  const { notifier } = useToast()
  const { recharger } = useRegistre()
  const [passeportFichier, setPasseportFichier] = useState([])
  const [fichier, setFichier] = useState([])
  const [resultat, setResultat] = useState(null)
  const [chargement, setChargement] = useState(false)

  async function verifier() {
    if (passeportFichier.length === 0 || fichier.length === 0) {
      notifier('Ajoutez le passeport JSON et le fichier à contrôler.', 'erreur')
      return
    }
    setChargement(true)
    try {
      const form = new FormData()
      form.append('passeport', passeportFichier[0])
      form.append('fichier', fichier[0])
      const reponse = await postForm('/passeports/verifier', form)
      setResultat(reponse)
      notifier(reponse.valide ? 'Passeport valide : le fichier est authentique.' : 'Passeport rejeté : un contrôle a échoué.', reponse.valide ? 'succes' : 'erreur')
      await recharger()
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
    } finally {
      setChargement(false)
    }
  }

  return (
    <div className="grille-verification">
      <Carte
        titre="Vérifier un passeport de preuve"
        sousTitre="Le passeport contient la preuve Merkle, l’ancrage blockchain et le sceau Ed25519. La vérification recalcule tout."
        icone={ShieldQuestion}
      >
        <div className="formulaire">
          <div className="champ">
            <span>Passeport JSON</span>
            <UploadZone
              fichiers={passeportFichier}
              accept=".json,application/json"
              onAjouter={(f) => setPasseportFichier(f.slice(0, 1))}
              onRetirer={() => setPasseportFichier([])}
              libelle="Déposez le passeport de preuve"
              sousLibelle="Fichier JSON exporté depuis un lot ancré"
              compact
            />
          </div>
          <div className="champ">
            <span>Fichier à contrôler</span>
            <UploadZone
              fichiers={fichier}
              onAjouter={(f) => setFichier(f.slice(0, 1))}
              onRetirer={() => setFichier([])}
              libelle="Déposez le fichier à vérifier"
              sousLibelle="Le fichier original valide, une copie modifiée échoue"
              compact
            />
          </div>
          <div className="formulaire__actions">
            <Bouton
              variante="secondaire"
              onClick={() => {
                setPasseportFichier([])
                setFichier([])
                setResultat(null)
              }}
            >
              Réinitialiser
            </Bouton>
            <Bouton icone={FileCheck2} onClick={verifier} chargement={chargement} disabled={passeportFichier.length === 0 || fichier.length === 0}>
              Vérifier le passeport
            </Bouton>
          </div>
        </div>
      </Carte>

      <div className="pile-resultats">
        {resultat ? (
          <>
            <ResultatVerification resultat={resultat} titre="Résultat du passeport" />
            {resultat.etapesPreuve?.length > 0 ? (
              <Carte titre="Preuve du fichier dans le lot" icone={Beaker} className="carte--interne">
                <EtapesPreuve
                  etapes={resultat.etapesPreuve}
                  racineAttendue={resultat.racineAttendue}
                  racineCalculee={resultat.racineCalculee}
                  feuilleDepart={resultat.feuilleCalculee}
                />
              </Carte>
            ) : null}
          </>
        ) : (
          <Carte titre="Comment lire un passeport" icone={ShieldCheck}>
            <ol className="guide">
              <li><strong>Empreinte.</strong> On recalcule le SHA 256 du fichier fourni.</li>
              <li><strong>Feuille Merkle.</strong> On recalcule SHA256(0x00 || fichier).</li>
              <li><strong>Preuve du lot.</strong> Les frères du chemin reconstruisent la racine du lot.</li>
              <li><strong>Transaction.</strong> La racine du lot est liée à une transaction d’ancrage.</li>
              <li><strong>Preuve du bloc.</strong> La transaction rejoint la racine Merkle des ancrages du bloc.</li>
              <li><strong>Consensus.</strong> Le hash du bloc et la preuve de travail sont recalculés.</li>
              <li><strong>Sceau.</strong> La signature Ed25519 est vérifiée avec la clé d’autorité.</li>
            </ol>
            <p className="guide__note">La clé d’autorité est épinglée côté serveur VeriLot. En mode hors ligne (CLI), vous pouvez aussi fournir la clé publique attendue.</p>
          </Carte>
        )}
      </div>
    </div>
  )
}

function LaboAlteration() {
  const { notifier } = useToast()
  const [lots, setLots] = useState([])
  const [lotId, setLotId] = useState('')
  const [detail, setDetail] = useState(null)
  const [fichierId, setFichierId] = useState('')
  const [feuille, setFeuille] = useState('')
  const [racine, setRacine] = useState('')
  const [cheminTexte, setCheminTexte] = useState('[]')
  const [resultat, setResultat] = useState(null)
  const [chargement, setChargement] = useState(false)

  const chargerLots = useCallback(async () => {
    try {
      setLots(await get('/lots'))
    } catch {
      setLots([])
    }
  }, [])

  useEffect(() => {
    chargerLots()
  }, [chargerLots])

  useEffect(() => {
    if (!lotId) {
      setDetail(null)
      setFichierId('')
      return
    }
    let actif = true
    get(`/lots/${lotId}`)
      .then((d) => {
        if (!actif) return
        setDetail(d)
        const premier = d.fichiers[0]
        if (premier) setFichierId(String(premier.id))
      })
      .catch((e) => notifier(e.message, 'erreur'))
    return () => {
      actif = false
    }
  }, [lotId, notifier])

  useEffect(() => {
    if (!detail || !fichierId) return
    let actif = true
    get(`/lots/${detail.lot.id}/fichiers/${fichierId}/preuve`)
      .then((preuve) => {
        if (!actif) return
        setFeuille(preuve.fichier.feuille)
        setRacine(preuve.racine)
        setCheminTexte(JSON.stringify(preuve.preuve, null, 2))
        setResultat(null)
      })
      .catch((e) => notifier(e.message, 'erreur'))
    return () => {
      actif = false
    }
  }, [detail, fichierId, notifier])

  const fichiers = detail?.fichiers || []

  async function evaluer() {
    let chemin
    try {
      chemin = JSON.parse(cheminTexte)
    } catch {
      notifier('Le chemin JSON est invalide.', 'erreur')
      return
    }
    setChargement(true)
    try {
      const reponse = await postJSON('/preuves/evaluer', {
        feuille: feuille.trim(),
        chemin,
        racineAttendue: racine.trim() || null,
      })
      setResultat(reponse)
      notifier(reponse.valide ? 'La preuve est valide.' : 'La preuve est invalide.', reponse.valide ? 'succes' : 'erreur')
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
    } finally {
      setChargement(false)
    }
  }

  function altererFeuille() {
    setFeuille((v) => basculerDernierCaractere(v.trim()))
    setResultat(null)
  }
  function altererRacine() {
    setRacine((v) => basculerDernierCaractere(v.trim()))
    setResultat(null)
  }

  return (
    <div className="grille-verification">
      <Carte
        titre="Labo d’altération de preuve"
        sousTitre="Chargez une vraie preuve, modifiez un élément, puis observez la reconstruction de la racine."
        icone={FlaskConical}
      >
        <div className="formulaire">
          <div className="grille-champs">
            <label className="champ">
              <span>Lot</span>
              <select value={lotId} onChange={(e) => setLotId(e.target.value)}>
                <option value="">Choisir un lot…</option>
                {lots.map((lot) => (
                  <option key={lot.id} value={lot.id}>
                    #{lot.id} — {lot.nom}
                  </option>
                ))}
              </select>
            </label>
            <label className="champ">
              <span>Fichier</span>
              <select value={fichierId} onChange={(e) => setFichierId(e.target.value)} disabled={!detail}>
                <option value="">Choisir un fichier…</option>
                {fichiers.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.position + 1}. {f.nom}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label className="champ">
            <span>Feuille Merkle (hexadécimal)</span>
            <div className="champ-avec-action">
              <input value={feuille} onChange={(e) => setFeuille(e.target.value)} placeholder="64 caractères hexadécimaux" spellCheck={false} />
              <Bouton variante="ghost" taille="petit" icone={Wand2} onClick={altererFeuille} disabled={!feuille}>
                Altérer
              </Bouton>
            </div>
          </label>

          <label className="champ">
            <span>Racine attendue</span>
            <div className="champ-avec-action">
              <input value={racine} onChange={(e) => setRacine(e.target.value)} placeholder="64 caractères hexadécimaux" spellCheck={false} />
              <Bouton variante="ghost" taille="petit" icone={Wand2} onClick={altererRacine} disabled={!racine}>
                Altérer
              </Bouton>
            </div>
          </label>

          <label className="champ">
            <span>Chemin de preuve (JSON)</span>
            <textarea value={cheminTexte} onChange={(e) => setCheminTexte(e.target.value)} rows={8} spellCheck={false} className="champ__mono" />
          </label>

          <div className="formulaire__actions">
            <Bouton
              variante="secondaire"
              onClick={() => {
                setFeuille('')
                setRacine('')
                setCheminTexte('[]')
                setResultat(null)
                setLotId('')
                setDetail(null)
              }}
            >
              Vider
            </Bouton>
            <Bouton icone={ArrowRightLeft} onClick={evaluer} chargement={chargement} disabled={!feuille.trim()}>
              Évaluer la preuve
            </Bouton>
          </div>
        </div>
      </Carte>

      <div className="pile-resultats">
        {resultat ? (
          <>
            <ResultatVerification
              resultat={{
                ...resultat,
                resume: resultat.valide
                  ? 'La racine reconstruite correspond à la racine attendue : la preuve est cohérente.'
                  : 'La racine reconstruite ne correspond pas à la racine attendue : la preuve est invalide.',
                verdict: resultat.valide ? 'Preuve valide' : 'Preuve invalide',
                empreinteCalculee: '',
                empreinteAttendue: '',
                controles: [
                  {
                    cle: 'preuve',
                    libelle: 'Reconstruction de la racine',
                    statut: resultat.valide ? 'ok' : 'echec',
                    detail: resultat.valide
                      ? 'La feuille et le chemin fournis reconstruisent bien la racine attendue.'
                      : 'La racine reconstruite diffère : la feuille, le chemin ou la racine a été altéré.',
                    valeurs: { profondeur: resultat.profondeur },
                  },
                ],
              }}
              titre="Résultat du labo"
            />
            <Carte titre="Étapes de reconstruction" icone={Beaker} className="carte--interne">
              <EtapesPreuve
                etapes={resultat.etapes || []}
                racineAttendue={resultat.racineAttendue}
                racineCalculee={resultat.racineCalculee}
                feuilleDepart={resultat.feuilleDepart}
              />
            </Carte>
          </>
        ) : (
          <Carte titre="Pourquoi ce labo est utile" icone={Beaker}>
            <div className="guide">
              <p>Ce laboratoire montre le principe de la preuve de Merkle sans exposer les autres fichiers :</p>
              <ul>
                <li>chargez une preuve réelle depuis un lot ;</li>
                <li>modifiez un seul caractère de la feuille ou de la racine ;</li>
                <li>évaluez : la racine reconstruite ne correspond plus.</li>
              </ul>
              <p className="guide__note">C’est la démonstration la plus parlante : une altération minime change complètement l’empreinte finale.</p>
            </div>
          </Carte>
        )}
      </div>
    </div>
  )
}

function Historique() {
  const [verifications, setVerifications] = useState([])
  const [chargement, setChargement] = useState(true)

  useEffect(() => {
    let actif = true
    get('/verifications?limite=60')
      .then((donnees) => {
        if (actif) setVerifications(donnees)
      })
      .catch(() => {})
      .finally(() => {
        if (actif) setChargement(false)
      })
    return () => {
      actif = false
    }
  }, [])

  return (
    <Carte titre="Historique des vérifications" sousTitre="Toutes les vérifications enregistrées, avec leur source et leur verdict." icone={History}>
      {chargement ? (
        <Chargement texte="Chargement de l’historique…" />
      ) : verifications.length === 0 ? (
        <EtatVide icone={History} titre="Aucune vérification" texte="Les contrôles réalisés apparaîtront ici." />
      ) : (
        <div className="table-enveloppe">
          <table className="tableau">
            <thead>
              <tr>
                <th>Moment</th>
                <th>Fichier</th>
                <th>Lot</th>
                <th>Source</th>
                <th>Verdict</th>
                <th>Empreinte calculée</th>
              </tr>
            </thead>
            <tbody>
              {verifications.map((v) => (
                <tr key={v.id}>
                  <td>
                    <div className="tableau__date">
                      <strong>{formatDateHeure(v.creeLe)}</strong>
                      <span>{tempsRelatif(v.creeLe)}</span>
                    </div>
                  </td>
                  <td>{v.nomFichier || '—'}</td>
                  <td>{v.lotNom ? `#${v.lotId} — ${v.lotNom}` : '—'}</td>
                  <td><PastilleSource source={v.source} /></td>
                  <td>
                    <Badge variante={v.resultat === 'valide' ? 'vert' : 'rouge'}>
                      {v.resultat === 'valide' ? 'Valide' : 'Rejeté'}
                    </Badge>
                  </td>
                  <td><Hash valeur={v.empreinteCalculee} debut={10} fin={6} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Carte>
  )
}
