import api from '@/services/api'

export function downloadReportBlob(blob, filename) {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.setAttribute('download', filename)
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => window.URL.revokeObjectURL(url), 1000)
}

export async function getHouseholdReport({ priority = null, layout = 'full', barangay = null } = {}) {
  const params = {}
  if (priority) params.priority = priority
  if (layout && layout !== 'full') params.layout = layout
  if (barangay) params.barangay = barangay
  const response = await api.get('/reports/households/', {
    params,
    responseType: 'blob',
  })
  return response.data
}

export async function getEvacuationCenterReport({ barangay = null } = {}) {
  const params = {}
  if (barangay) params.barangay = barangay
  const response = await api.get('/reports/evacuation-centers/', {
    params,
    responseType: 'blob',
  })
  return response.data
}

export async function getMyHouseholdReport() {
  const response = await api.get('/reports/my-household/', {
    responseType: 'blob',
  })
  return response.data
}
