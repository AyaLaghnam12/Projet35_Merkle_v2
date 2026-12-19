import { useCallback, useEffect, useState } from 'react'
import {
  ArrowDown,
  BadgeCheck,
  Blocks,
  CheckCircle2,
  Clock3,
  Hammer,
  Link2,
  ShieldCheck,
  ShieldX,
  XCircle,
} from 'lucide-react'
import { get } from '../api.js'
import { useToast } from '../contexte/Toast.jsx'
import { useRegistre } from '../contexte/Registre.jsx'
import {
  Badge,
  Bouton,
  Carte,
  Chargement,
  EtatVide,
  Hash,
  PageHeader,
} from '../composants/ui.jsx'
import { formatDateHeure, formatNombre } from '../utils/format.js'

function pluraliserMot(nombre, singulier, pluriel) {
  return `${nombre} ${nombre > 1 ? pluriel : singulier}`
}

export default function Blockchain() {
  const { notifier } = useToast()
  const { miner, minage, analytique } = useRegistre()
  const [donnees, setDonnees] = useState(null)
  const [chargement, setChargement] = useState(true)

  const charger = useCallback(async () => {
    setChargement(true)
    try {
      setDonnees(await get('/blockchain'))
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
    } finally {
      setChargement(false)
    }
  }, [notifier])

  useEffect(() => {
    charger()
  }, [charger])

  async function lancerMinage() {
    const resultat = await miner()
    if (resultat) await charger()
  }

  if (chargement && !donnees) return <Chargement texte="Chargement de la blockchain…" />
  if (!donnees) return <EtatVide icone={Blocks} titre="Blockchain indisponible" texte="Impossible de charger la chaîne." />

  const { blocs, mempool, audit, autorite } = donnees
  const blocsDesc = [...blocs].reverse()

  return (
    <div>
      <PageHeader
        eyebrow="Registre scellé"
        titre="Blockchain locale"
        sousTitre="Chaque bloc regroupe les ancrages en attente, calcule une racine Merkle des transactions, puis est miné et signé."
        actions={
          <Bouton icone={Hammer} onClick={lancerMinage} chargement={minage} disabled={(mempool || []).length === 0}>
            {(mempool || []).length > 0 ? `Miner ${mempool.length} lot(s)` : 'Aucun lot en attente'}
          </Bouton>
        }
      />

      <div className="grille-blockchain">
        <Carte
          titre="Audit d’intégrité"
          sousTitre="Chaque bloc est contrôlé sur 7 critères : index, chaînage, transactions, racine des ancrages, hash, preuve de travail et signature."
          icone={ShieldCheck}
        >
          <div className={`audit-banniere ${audit.valide ? 'audit-banniere--ok' : 'audit-banniere--ko'}`}>
            <span className="audit-banniere__icone">
              {audit.valide ? <CheckCircle2 size={24} /> : <ShieldX size={24} />}
            </span>
            <div>
              <strong>{audit.valide ? 'Chaîne valide' : 'Chaîne invalide'}</strong>
              <p>
                {audit.nombreBlocs} bloc(s) · {audit.blocs.reduce((s, b) => s + b.controles.filter((c) => c.statut === 'ok').length, 0)} contrôle(s) réussis
              </p>
            </div>
          </div>
          {audit.erreurs?.length > 0 ? (
            <ul className="audit-erreurs">
              {audit.erreurs.map((erreur, index) => (
                <li key={index}><XCircle size={14} /> {erreur}</li>
              ))}
            </ul>
          ) : (
            <p className="audit-note">Aucune anomalie détectée. Les hash, liens, preuves de travail, arbres d’ancrage et signatures Ed25519 sont cohérents.</p>
          )}

          <div className="audit-meta">
            <div className="audit-meta__item">
              <span>Autorité</span>
              <strong>Ed25519</strong>
            </div>
            <div className="audit-meta__item">
              <span>Clé publique</span>
              <Hash valeur={autorite?.clePublique} debut={12} fin={8} />
            </div>
            <div className="audit-meta__item">
              <span>Difficulté</span>
              <strong>{donnees.difficulte} zéro(s)</strong>
            </div>
            <div className="audit-meta__item">
              <span>Hauteur</span>
              <strong>{analytique?.chaine?.hauteur ?? Math.max(0, blocs.length - 1)}</strong>
            </div>
          </div>
        </Carte>

        <Carte titre="File d’attente d’ancrage" sousTitre="Lots prêts à être inscrits dans le prochain bloc." icone={Clock3}>
          {mempool.length === 0 ? (
            <EtatVide icone={BadgeCheck} titre="File vide" texte="Tous les lots connus sont déjà ancrés." />
          ) : (
            <ul className="mempool">
              {mempool.map((lot) => (
                <li key={lot.id} className="mempool__item">
                  <div>
                    <strong>{lot.nom}</strong>
                    <span>Lot #{lot.id} · {formatNombre(lot.nombreFichiers)} fichier(s)</span>
                  </div>
                  <Hash valeur={lot.racine} debut={8} fin={6} />
                </li>
              ))}
            </ul>
          )}
        </Carte>
      </div>

      <Carte
        titre="Blocs"
        sousTitre="Du plus récent au plus ancien. Chaque carte détaille l’en-tête, les ancrages et les contrôles d’audit."
        icone={Link2}
      >
        <div className="chaine">
          {blocsDesc.map((bloc, index) => {
            const auditBloc = audit.blocs.find((b) => b.index === bloc.index)
            const valide = auditBloc ? auditBloc.valide : true
            return (
              <div key={bloc.hash || bloc.index} className="chaine__element">
                <article className={`bloc ${valide ? '' : 'bloc--invalide'}`}>
                  <div className="bloc__entete">
                    <div className="bloc__titre">
                      <span className="bloc__index">Bloc #{bloc.index}</span>
                      <Badge variante={bloc.index === 0 ? 'neutre' : 'bleu'}>
                        {bloc.index === 0 ? 'Génésis' : pluraliserMot(bloc.ancres.length, 'ancrage', 'ancrages')}
                      </Badge>
                      <Badge variante={valide ? 'vert' : 'rouge'}>{valide ? 'Valide' : 'Invalide'}</Badge>
                    </div>
                    <span className="bloc__date" title={formatDateHeure(bloc.timestamp)}>
                      {formatDateHeure(bloc.timestamp)}
                    </span>
                  </div>

                  <div className="bloc__grille">
                    <ChampBloc libelle="Hash du bloc" valeur={<Hash valeur={bloc.hash} complet />} large />
                    <ChampBloc libelle="Hash précédent" valeur={<Hash valeur={bloc.previousHash} complet />} large />
                    <ChampBloc libelle="Racine Merkle des ancrages" valeur={<Hash valeur={bloc.merkleRootAncres} complet />} large />
                    <ChampBloc libelle="Nonce" valeur={formatNombre(bloc.nonce)} />
                    <ChampBloc libelle="Difficulté" valeur={`${bloc.difficulte} zéro(s)`} />
                    <ChampBloc libelle="Minage" valeur={bloc.tempsMinageMs ? `${bloc.tempsMinageMs} ms` : '—'} />
                    <ChampBloc libelle="Signature Ed25519" valeur={<Hash valeur={bloc.signature} debut={16} fin={10} />} large />
                  </div>

                  {bloc.ancres.length > 0 ? (
                    <div className="bloc__ancres">
                      <p className="bloc__section-titre">Ancrages inclus</p>
                      <div className="ancres">
                        {bloc.ancres.map((ancre, idx) => (
                          <div key={`${bloc.index}-${ancre.txHash}-${idx}`} className="ancre">
                            <div className="ancre__haut">
                              <strong>{ancre.nomLot}</strong>
                              <span>Lot #{ancre.lotId}</span>
                            </div>
                            <div className="ancre__ligne">
                              <span>Racine du lot</span>
                              <Hash valeur={ancre.racineLot} debut={10} fin={8} />
                            </div>
                            <div className="ancre__ligne">
                              <span>Transaction</span>
                              <Hash valeur={ancre.txHash} debut={10} fin={8} />
                            </div>
                            <div className="ancre__ligne">
                              <span>Fichiers</span>
                              <span>{formatNombre(ancre.nombreFichiers)}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <p className="bloc__genese">Bloc génésis : aucun ancrage, point de départ de la chaîne.</p>
                  )}

                  {auditBloc ? (
                    <details className="bloc__audit">
                      <summary>Contrôles d’audit ({auditBloc.controles.filter((c) => c.statut === 'ok').length}/{auditBloc.controles.length})</summary>
                      <ul className="bloc__controles">
                        {auditBloc.controles.map((controle) => (
                          <li key={controle.cle} className={controle.statut === 'ok' ? 'ok' : 'ko'}>
                            {controle.statut === 'ok' ? <CheckCircle2 size={14} /> : <XCircle size={14} />}
                            <span><strong>{controle.libelle}.</strong> {controle.detail}</span>
                          </li>
                        ))}
                      </ul>
                    </details>
                  ) : null}
                </article>
                {index < blocsDesc.length - 1 ? (
                  <div className="chaine__lien" aria-hidden="true">
                    <ArrowDown size={18} />
                    <span>chaîné par previousHash</span>
                  </div>
                ) : null}
              </div>
            )
          })}
        </div>
      </Carte>
    </div>
  )
}

function ChampBloc({ libelle, valeur, large = false }) {
  return (
    <div className={`champ-bloc ${large ? 'champ-bloc--large' : ''}`}>
      <span className="champ-bloc__libelle">{libelle}</span>
      <div className="champ-bloc__valeur">{valeur}</div>
    </div>
  )
}
