const BASE = '/api'

export async function apiFetch(chemin, options = {}) {
  let reponse
  try {
    reponse = await fetch(`${BASE}${chemin}`, options)
  } catch {
    const erreur = new Error('Impossible de joindre le serveur VeriLot. Vérifiez que l’API est démarrée.')
    erreur.status = 0
    throw erreur
  }
  let donnees = null
  const type = reponse.headers.get('content-type') || ''
  if (type.includes('application/json')) {
    try {
      donnees = await reponse.json()
    } catch {
      donnees = null
    }
  } else {
    const texte = await reponse.text()
    donnees = texte ? { detail: texte } : null
  }
  if (!reponse.ok) {
    let message = 'Une erreur est survenue.'
    const detail = donnees?.detail
    if (typeof detail === 'string') {
      message = detail
    } else if (Array.isArray(detail) && detail.length > 0) {
      message = detail.map((d) => d.msg || 'Champ invalide').join(' · ')
    } else if (donnees?.message) {
      message = donnees.message
    }
    const erreur = new Error(message)
    erreur.status = reponse.status
    throw erreur
  }
  return donnees
}

export function get(chemin) {
  return apiFetch(chemin)
}

export function postJSON(chemin, corps) {
  return apiFetch(chemin, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(corps),
  })
}

export function postForm(chemin, formData) {
  return apiFetch(chemin, { method: 'POST', body: formData })
}

export function urlPasseport(lotId, fichierId) {
  return `${BASE}/lots/${lotId}/fichiers/${fichierId}/passeport`
}
