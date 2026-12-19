import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react'

const ToastContexte = createContext(null)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const compteur = useRef(0)

  const retirer = useCallback((id) => {
    setToasts((liste) => liste.filter((t) => t.id !== id))
  }, [])

  const notifier = useCallback(
    (message, type = 'info') => {
      compteur.current += 1
      const id = `${Date.now()}-${compteur.current}`
      setToasts((liste) => [...liste.slice(-3), { id, message, type }])
      window.setTimeout(() => retirer(id), type === 'erreur' ? 6500 : 4500)
    },
    [retirer],
  )

  const valeur = useMemo(() => ({ notifier }), [notifier])

  return (
    <ToastContexte.Provider value={valeur}>
      {children}
      <div className="toasts" aria-live="polite" aria-atomic="false">
        {toasts.map((toast) => {
          const Icone =
            toast.type === 'succes'
              ? CheckCircle2
              : toast.type === 'erreur'
                ? AlertTriangle
                : Info
          return (
            <div key={toast.id} className={`toast toast--${toast.type}`} role="status">
              <span className="toast__icone">
                <Icone size={18} />
              </span>
              <p>{toast.message}</p>
              <button
                type="button"
                className="toast__fermer"
                onClick={() => retirer(toast.id)}
                aria-label="Fermer la notification"
              >
                <X size={15} />
              </button>
            </div>
          )
        })}
      </div>
    </ToastContexte.Provider>
  )
}

export function useToast() {
  const contexte = useContext(ToastContexte)
  if (!contexte) throw new Error('useToast doit être utilisé dans ToastProvider')
  return contexte
}
