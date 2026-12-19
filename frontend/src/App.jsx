import { NavLink, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import {
  Activity,
  Boxes,
  FileCheck2,
  LayoutDashboard,
  Link2,
  Menu,
  Pickaxe,
  Plus,
  ShieldCheck,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { useRegistre } from './contexte/Registre.jsx'
import { Bouton } from './composants/ui.jsx'
import TableauDeBord from './pages/TableauDeBord.jsx'
import Lots from './pages/Lots.jsx'
import DetailLot from './pages/DetailLot.jsx'
import Verification from './pages/Verification.jsx'
import Blockchain from './pages/Blockchain.jsx'
import { formatNombre } from './utils/format.js'

const NAV = [
  { to: '/', libelle: 'Tableau de bord', Icone: LayoutDashboard, fin: true },
  { to: '/lots', libelle: 'Lots de données', Icone: Boxes },
  { to: '/verifier', libelle: 'Vérification', Icone: FileCheck2 },
  { to: '/blockchain', libelle: 'Blockchain', Icone: Link2 },
]

function Marque() {
  return (
    <div className="marque">
      <div className="marque__sceau" aria-hidden="true">
        <ShieldCheck size={22} />
      </div>
      <div className="marque__texte">
        <span className="marque__nom">VeriLot</span>
        <span className="marque__version">2.0 · preuves scellées</span>
      </div>
    </div>
  )
}

function BarreLaterale({ ouverte, surFermer }) {
  const { analytique, miner, minage } = useRegistre()
  const enAttente = analytique?.lots?.enAttente || 0
  const valide = analytique?.chaine?.valide

  return (
    <aside className={`barre-laterale ${ouverte ? 'barre-laterale--ouverte' : ''}`}>
      <div className="barre-laterale__haut">
        <Marque />
        <button type="button" className="bouton-icone barre-laterale__fermer" onClick={surFermer} aria-label="Fermer le menu">
          <X size={18} />
        </button>
      </div>

      <p className="barre-laterale__etiquette">Navigation</p>
      <nav className="navigation" aria-label="Navigation principale">
        {NAV.map(({ to, libelle, Icone, fin }) => (
          <NavLink
            key={to}
            to={to}
            end={fin}
            className={({ isActive }) => `navigation__lien ${isActive ? 'navigation__lien--actif' : ''}`}
            onClick={surFermer}
          >
            <Icone size={18} />
            <span>{libelle}</span>
            {to === '/lots' && enAttente > 0 ? <span className="navigation__compteur">{enAttente}</span> : null}
          </NavLink>
        ))}
      </nav>

      <div className="barre-laterale__pied">
        <div className={`etat-chaine ${valide === false ? 'etat-chaine--alerte' : ''}`}>
          <span className="etat-chaine__point" aria-hidden="true" />
          <div>
            <strong>{valide === false ? 'Chaîne à vérifier' : 'Chaîne intègre'}</strong>
            <span>
              {analytique
                ? `${formatNombre(analytique.chaine?.nombreBlocs || 0)} blocs · ${formatNombre(analytique.lots?.total || 0)} lots`
                : 'Synchronisation…'}
            </span>
          </div>
        </div>

        <Bouton
          variante="primaire"
          icone={enAttente > 0 ? Pickaxe : Plus}
          className="btn--bloc"
          onClick={() => {
            if (enAttente > 0) miner()
          }}
          chargement={minage}
          disabled={enAttente === 0}
          title={enAttente === 0 ? 'Aucun lot en attente d’ancrage' : `Miner ${enAttente} lot(s) en attente`}
        >
          {enAttente > 0 ? `Miner ${enAttente} lot(s)` : 'Aucun lot en attente'}
        </Bouton>

        <p className="barre-laterale__mention">
          <Activity size={13} />
          <span>SHA 256 · Merkle · Ed25519</span>
        </p>
      </div>
    </aside>
  )
}

function Disposition() {
  const [menuOuvert, setMenuOuvert] = useState(false)
  const lieu = useLocation()
  useEffect(() => {
    setMenuOuvert(false)
  }, [lieu.pathname])

  return (
    <div className="application">
      <div className={`voile ${menuOuvert ? 'voile--visible' : ''}`} onClick={() => setMenuOuvert(false)} aria-hidden="true" />
      <BarreLaterale ouverte={menuOuvert} surFermer={() => setMenuOuvert(false)} />
      <div className="application__contenu">
        <header className="barre-mobile">
          <button type="button" className="bouton-icone" onClick={() => setMenuOuvert(true)} aria-label="Ouvrir le menu">
            <Menu size={20} />
          </button>
          <Marque />
          <div className="barre-mobile__espace" aria-hidden="true" />
        </header>
        <main className="page">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route element={<Disposition />}>
        <Route path="/" element={<TableauDeBord />} />
        <Route path="/lots" element={<Lots />} />
        <Route path="/lots/:id" element={<DetailLot />} />
        <Route path="/verifier" element={<Verification />} />
        <Route path="/blockchain" element={<Blockchain />} />
        <Route path="*" element={<TableauDeBord />} />
      </Route>
    </Routes>
  )
}
