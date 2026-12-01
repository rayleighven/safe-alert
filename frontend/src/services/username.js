// Mirrors backend/accounts/usernames.py so the preview shown before saving
// matches the username the server will actually create.

export function residentUsernamePreview(householdNumber) {
  const base = String(householdNumber || '')
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
  return base || 'resident'
}

export function suggestStaffUsername(firstName, lastName) {
  const normalize = (value) => String(value || '')
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[^a-z0-9]+/g, '')
  const first = normalize(firstName)
  const last = normalize(lastName)
  if (first && last) return `${first[0]}${last}`
  return last || first || 'user'
}
