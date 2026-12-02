import api from './api'

export function listAnnouncements() {
  return api.get('/announcements/')
}

export function listArchivedAnnouncements() {
  return api.get('/announcements/archived/')
}

export function restoreAnnouncement(announcementId) {
  return api.post(`/announcements/${announcementId}/restore/`)
}

export function getAnnouncement(announcementId) {
  return api.get(`/announcements/${announcementId}/`)
}

export function createAnnouncement(data) {
  return api.post('/announcements/', data)
}

export function updateAnnouncement(announcementId, data) {
  return api.patch(`/announcements/${announcementId}/`, data)
}

export function archiveAnnouncement(announcementId) {
  return api.delete(`/announcements/${announcementId}/`)
}

export function listSmsNotifications() {
  return api.get('/sms-notifications/')
}

// Creates the broadcast and sends it in the same request — every barangay
// official account may send; there is no separate authorization step.
export function sendSmsNotification(data) {
  return api.post('/sms-notifications/', data)
}
