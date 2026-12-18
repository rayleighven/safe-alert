export const REMEMBERED_SIGN_IN_KEY = 'safe_alert_remembered'

export const SIGN_IN_AREAS = Object.freeze([
  { value: 'Cambanac', slug: 'cambanac', label: 'Barangay Cambanac', description: 'Registered residents and barangay staff.' },
  { value: 'Poblacion', slug: 'poblacion', label: 'Barangay Poblacion', description: 'Registered residents and barangay staff.' },
  { value: 'MDRRMO', slug: 'mdrrmo', label: 'MDRRMO Baclayon', description: 'Municipal disaster risk reduction and management officers.' },
])

export function resolveSignInArea(area) {
  if (typeof area !== 'string') {
    return null
  }
  const normalized = area.trim().toLowerCase()
  if (!normalized) {
    return null
  }
  return SIGN_IN_AREAS.find(
    (entry) => entry.slug === normalized || entry.value.toLowerCase() === normalized,
  ) || null
}

export function clearRememberedSignIn() {
  try {
    localStorage.removeItem(REMEMBERED_SIGN_IN_KEY)
  } catch {
    // Ignore storage access failures.
  }
}

export function readRememberedSignIn() {
  let raw = null
  try {
    raw = localStorage.getItem(REMEMBERED_SIGN_IN_KEY)
  } catch {
    return null
  }
  if (!raw) {
    return null
  }
  try {
    const parsed = JSON.parse(raw)
    const username = typeof parsed?.username === 'string' ? parsed.username.trim() : ''
    const resolvedArea = resolveSignInArea(parsed?.area)
    if (!username || !resolvedArea) {
      clearRememberedSignIn()
      return null
    }
    return { username, area: resolvedArea.slug }
  } catch {
    clearRememberedSignIn()
    return null
  }
}

export function saveRememberedSignIn(username, area) {
  const cleanUsername = typeof username === 'string' ? username.trim() : ''
  const resolvedArea = resolveSignInArea(area)
  if (!cleanUsername || !resolvedArea) {
    clearRememberedSignIn()
    return null
  }
  const payload = { username: cleanUsername, area: resolvedArea.slug }
  try {
    localStorage.setItem(REMEMBERED_SIGN_IN_KEY, JSON.stringify(payload))
  } catch {
    // Ignore storage write failures.
  }
  return payload
}

export function isRememberedAreaMatch(remembered, currentArea) {
  const resolvedRemembered = resolveSignInArea(remembered?.area)
  const resolvedCurrent = resolveSignInArea(currentArea)
  return Boolean(resolvedRemembered && resolvedCurrent && resolvedRemembered.slug === resolvedCurrent.slug)
}

export function getPostSignOutRoute() {
  const remembered = readRememberedSignIn()
  const resolvedArea = resolveSignInArea(remembered?.area)
  if (resolvedArea) {
    return { name: 'login', query: { access: resolvedArea.value } }
  }
  return { name: 'access-select' }
}
