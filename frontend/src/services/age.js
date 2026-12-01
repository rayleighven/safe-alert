export function calculateAge(birthDateString, today = new Date()) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(birthDateString || '')) return null
  const [year, month, day] = birthDateString.split('-').map(Number)
  const birthDate = new Date(year, month - 1, day)
  if (birthDate.getFullYear() !== year || birthDate.getMonth() !== month - 1 || birthDate.getDate() !== day) return null
  const age = today.getFullYear() - year - ((today.getMonth() + 1 < month || (today.getMonth() + 1 === month && today.getDate() < day)) ? 1 : 0)
  return age >= 0 ? age : null
}
