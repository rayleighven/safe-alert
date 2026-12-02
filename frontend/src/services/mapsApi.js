import api from './api'

// `params` ({ barangay }) is only meaningful for the MDRRMO Officer; other
// callers pass nothing and keep the previous behaviour.
export function listHazardMaps(params) {
  return params ? api.get('/hazard-maps/', { params }) : api.get('/hazard-maps/')
}

export function listArchivedHazardMaps() {
  return api.get('/hazard-maps/archived/')
}

export function restoreHazardMap(mapId) {
  return api.post(`/hazard-maps/${mapId}/restore/`)
}

export function getHazardMap(mapId) {
  return api.get(`/hazard-maps/${mapId}/`)
}

export function createHazardMap(data) {
  return api.post('/hazard-maps/', data)
}

export function updateHazardMap(mapId, data) {
  return api.patch(`/hazard-maps/${mapId}/`, data)
}

export function archiveHazardMap(mapId) {
  return api.delete(`/hazard-maps/${mapId}/`)
}
