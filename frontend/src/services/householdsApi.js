import api from './api'

// Pass `params` to request a page (e.g. { page: 1, page_size: 50, search, priority })
// and receive { count, next, previous, results }; callers that pass nothing keep
// receiving the plain list exactly as before.
export function listHouseholds(params) {
  return params ? api.get('/households/', { params }) : api.get('/households/')
}

// Puroks already in use in the signed-in user's barangay, for the dropdown.
// `params` ({ barangay }) is only meaningful for the MDRRMO Officer; other
// callers pass nothing and keep the previous behaviour.
export function listPuroks(params) {
  return params ? api.get('/households/puroks/', { params }) : api.get('/households/puroks/')
}

// The household number the next registration would receive (shown in the form).
export function nextHouseholdNumber() {
  return api.get('/households/next-number/')
}

// Households that still need a Resident account, with the head's email.
export function listResidentCandidates() {
  return api.get('/households/resident-candidates/')
}

export function listArchivedHouseholds() {
  return api.get('/households/archived/')
}

export function restoreHousehold(householdId) {
  return api.post(`/households/${householdId}/restore/`)
}

export function getHousehold(householdId) {
  return api.get(`/households/${householdId}/`)
}

export function createHousehold(data) {
  return api.post('/households/', data)
}

export function updateHousehold(householdId, data) {
  return api.patch(`/households/${householdId}/`, data)
}

export function archiveHousehold(householdId) {
  return api.delete(`/households/${householdId}/`)
}

export function createMember(householdId, data) {
  return api.post(`/households/${householdId}/members/`, data)
}

export function updateMember(householdId, memberId, data) {
  return api.patch(`/households/${householdId}/members/${memberId}/`, data)
}

export function archiveMember(householdId, memberId) {
  return api.delete(`/households/${householdId}/members/${memberId}/`)
}

export function createVulnerabilityIndicator(householdId, data) {
  return api.post(`/households/${householdId}/vulnerability/`, data)
}

export function updateVulnerabilityIndicator(householdId, indicatorId, data) {
  return api.patch(`/households/${householdId}/vulnerability/${indicatorId}/`, data)
}

function rbiPayload(file, commit) {
  const payload = new FormData()
  payload.append('file', file)
  payload.append('commit', commit ? 'true' : 'false')
  return payload
}

// Dry run: parses the workbook and reports what would be created.
export function analyzeRbiImport(file) {
  return api.post('/households/import-rbi/', rbiPayload(file, false))
}

// Commit: creates the parsed households for the signed-in barangay.
export function commitRbiImport(file) {
  return api.post('/households/import-rbi/', rbiPayload(file, true))
}
