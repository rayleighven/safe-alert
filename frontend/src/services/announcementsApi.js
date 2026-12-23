import api from './api'

export function listAnnouncements(params) {
  return params ? api.get('/announcements/', { params }) : api.get('/announcements/')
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

export function getUnreadAnnouncementCount() {
  return api.get('/announcements/unread-count/')
}

export function markAnnouncementRead(announcementId) {
  return api.post(`/announcements/${announcementId}/mark-read/`)
}

export function markAllAnnouncementsRead() {
  return api.post('/announcements/mark-all-read/')
}

export function listSmsNotifications(params) {
  return params ? api.get('/sms-notifications/', { params }) : api.get('/sms-notifications/')
}

// Detail includes the per-recipient delivery logs; the list omits them.
export function getSmsNotification(smsId) {
  return api.get(`/sms-notifications/${smsId}/`)
}

// Creates the broadcast and sends it in the same request — every barangay
// official account may send; there is no separate authorization step.
export function sendSmsNotification(data) {
  return api.post('/sms-notifications/', data)
}

export function retrySmsNotification(smsId) {
  return api.post(`/sms-notifications/${smsId}/retry/`)
}

export function reconcileSmsNotification(smsId) {
  return api.post(`/sms-notifications/${smsId}/reconcile/`)
}
