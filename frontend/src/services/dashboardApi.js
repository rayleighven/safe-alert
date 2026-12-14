import api from './api'

// Server-computed dashboard aggregates; avoids downloading full tables.
export function getDashboardSummary(params) {
  return params ? api.get('/dashboard/summary/', { params }) : api.get('/dashboard/summary/')
}
