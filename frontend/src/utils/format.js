const formateurDate = new Intl.DateTimeFormat('fr-FR', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
})

const formateurDateHeure = new Intl.DateTimeFormat('fr-FR', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

const formateurHeure = new Intl.DateTimeFormat('fr-FR', {
  hour: '2-digit',
  minute: '2-digit',
})

const rtf = new Intl.RelativeTimeFormat('fr', { numeric: 'auto' })

export function court(valeur, debut = 8, fin = 6) {
  if (!valeur) return '—'
  if (valeur.length <= debut + fin + 1) return valeur
  return `${valeur.slice(0, debut)}…${valeur.slice(-fin)}`
}

export function formatOctets(nombre) {
  if (nombre === null || nombre === undefined) return '—'
  if (nombre < 1024) return `${nombre} o`
  if (nombre < 1024 * 1024) return `${(nombre / 1024).toFixed(1).replace('.', ',')} Ko`
  return `${(nombre / (1024 * 1024)).toFixed(1).replace('.', ',')} Mo`
}

export function formatNombre(nombre) {
  if (nombre === null || nombre === undefined) return '—'
  return new Intl.NumberFormat('fr-FR').format(nombre)
}

export function formatDate(iso) {
  if (!iso) return '—'
  return formateurDate.format(new Date(iso))
}

export function formatDateHeure(iso) {
  if (!iso) return '—'
  return formateurDateHeure.format(new Date(iso))
}

export function formatHeure(iso) {
  if (!iso) return '—'
  return formateurHeure.format(new Date(iso))
}

export function tempsRelatif(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  const diffSecondes = Math.round((date.getTime() - Date.now()) / 1000)
  const abs = Math.abs(diffSecondes)
  if (abs < 45) return 'à l’instant'
  if (abs < 3600) return rtf.format(Math.round(diffSecondes / 60), 'minute')
  if (abs < 86400) return rtf.format(Math.round(diffSecondes / 3600), 'heure')
  if (abs < 86400 * 30) return rtf.format(Math.round(diffSecondes / 86400), 'day')
  return formatDate(iso)
}

export function pourcentage(valeur, decimales = 0) {
  if (valeur === null || valeur === undefined) return '—'
  return `${Number(valeur).toFixed(decimales).replace('.', ',')} %`
}

export function pluriel(nombre, singulier, plurielForme) {
  return `${nombre} ${nombre > 1 ? plurielForme || `${singulier}s` : singulier}`
}

export function basculerDernierCaractere(hex) {
  if (typeof hex !== 'string' || hex.length === 0) return hex
  const dernier = hex[hex.length - 1].toLowerCase()
  const remplacement = dernier === '0' ? '1' : '0'
  return hex.slice(0, -1) + remplacement
}

export function distanceHex(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') return 0
  const longueur = Math.max(a.length, b.length)
  let differences = 0
  for (let i = 0; i < longueur; i += 1) {
    if ((a[i] || '') !== (b[i] || '')) differences += 1
  }
  return differences
}
