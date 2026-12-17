import api from './api'

export function listSituationReports(params) {
  return params ? api.get('/situation-reports/', { params }) : api.get('/situation-reports/')
}

export function getSituationReportOverview(disasterId) {
  return api.get('/situation-reports/overview/', { params: { disaster: disasterId } })
}

export function submitSituationReport(data) {
  return api.post('/situation-reports/', data)
}

\n