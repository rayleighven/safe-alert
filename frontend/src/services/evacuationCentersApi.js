import api from './api'

// `params` ({ barangay }) is only meaningful for the MDRRMO Officer; other
// callers pass nothing and keep the previous behaviour.
export function listCenters(params) {
  return params ? api.get('/evacuation-centers/', { params }) : api.get('/evacuation-centers/')
}

// Barangay staff accounts, for the center form's contact-person dropdown.
export function listContactCandidates(params) {
  return params
    ? api.get('/evacuation-centers/contact-candidates/', { params })
    : api.get('/evacuation-centers/contact-candidates/')
}

export function listArchivedCenters() {
  return api.get('/evacuation-centers/archived/')
}

export function restoreCenter(centerId) {
  return api.post(`/evacuation-centers/${centerId}/restore/`)
}

export function getCenter(centerId) {
  return api.get(`/evacuation-centers/${centerId}/`)
}

export function createCenter(data) {
  return api.post('/evacuation-centers/', data)
}

export function updateCenter(centerId, data) {
  return api.patch(`/evacuation-centers/${centerId}/`, data)
}

export function archiveCenter(centerId) {
  return api.delete(`/evacuation-centers/${centerId}/`)
}

export function listDisasters(params) {
  return params ? api.get('/disasters/', { params }) : api.get('/disasters/')
}

export function createDisaster(data) {
  return api.post('/disasters/declare/', data)
}

export function declareDisaster(data) {
  return api.post('/disasters/declare/', data)
}

export function updateDisaster(disasterId, data) {
  return api.patch(`/disasters/${disasterId}/`, data)
}

export function resolveDisaster(disasterId, data = {}) {
  return api.post(`/disasters/${disasterId}/resolve/`, data)
}

export function reopenDisaster(disasterId, data = {}) {
  return api.post(`/disasters/${disasterId}/reopen/`, data)
}

export function getDisasterImpact(disasterId) {
  return api.get(`/disasters/${disasterId}/impact/`)
}

export function getDisasterImpactPrefill(disasterId) {
  return api.get(`/disasters/${disasterId}/impact-prefill/`)
}

export function saveDisasterImpact(disasterId, data) {
  return api.put(`/disasters/${disasterId}/impact/`, data)
}

export function listEvacuationRecords(params) {
  return params ? api.get('/evacuation-records/', { params }) : api.get('/evacuation-records/')
}

export function createEvacuationRecord(data) {
  return api.post('/evacuation-records/', data)
}

export function updateEvacuationRecord(recordId, data) {
  return api.patch(`/evacuation-records/${recordId}/`, data)
}
