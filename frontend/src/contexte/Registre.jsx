import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { get, postJSON } from '../api.js'
import { useToast } from './Toast.jsx'

const RegistreContexte = createContext(null)

export function RegistreProvider({ children }) {
  const { notifier } = useToast()
  const [analytique, setAnalytique] = useState(null)
  const [sante, setSante] = useState(null)
  const [chargementInitial, setChargementInitial] = useState(true)
  const [minage, setMinage] = useState(false)
  const minageEnCours = useRef(false)

  const recharger = useCallback(async () => {
    try {
      const [analytiqueDonnees, santeDonnees] = await Promise.all([
        get('/analytique'),
        get('/sante'),
      ])
      setAnalytique(analytiqueDonnees)
      setSante(santeDonnees)
      return analytiqueDonnees
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
      return null
    } finally {
      setChargementInitial(false)
    }
  }, [notifier])

  useEffect(() => {
    recharger()
  }, [recharger])

  const miner = useCallback(async () => {
    if (minageEnCours.current) return null
    minageEnCours.current = true
    setMinage(true)
    try {
      const resultat = await postJSON('/blockchain/miner')
      notifier(resultat.message, 'succes')
      await recharger()
      return resultat
    } catch (erreur) {
      notifier(erreur.message, 'erreur')
      return null
    } finally {
      minageEnCours.current = false
      setMinage(false)
    }
  }, [notifier, recharger])

  const valeur = useMemo(
    () => ({
      analytique,
      sante,
      chargementInitial,
      minage,
      recharger,
      miner,
    }),
    [analytique, sante, chargementInitial, minage, recharger, miner],
  )

  return <RegistreContexte.Provider value={valeur}>{children}</RegistreContexte.Provider>
}

export function useRegistre() {
  const contexte = useContext(RegistreContexte)
  if (!contexte) throw new Error('useRegistre doit être utilisé dans RegistreProvider')
  return contexte
}
