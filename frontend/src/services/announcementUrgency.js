/**
 * Urgency classification for resident announcements.
 *
 * The rule is deliberately narrow and matches the dashboard's existing logic:
 * an announcement is an emergency only when it carries the Emergency or Alert
 * category and has not expired. No keyword guessing.
 */

export const URGENT_CATEGORIES = ['Emergency', 'Alert']
export const ADVISORY_CATEGORIES = ['Advisory', 'Warning', 'Preparedness']

export function announcementCategories(announcement) {
  return (announcement?.categories || [])
    .map((category) => category?.category)
    .filter(Boolean)
}

export function isExpired(announcement, now = new Date()) {
  if (!announcement?.expires_at) return false
  const expiry = new Date(announcement.expires_at)
  return Number.isFinite(expiry.getTime()) ? expiry <= now : false
}

export function isUrgentAnnouncement(announcement, now = new Date()) {
  if (!announcement || isExpired(announcement, now)) return false
  return announcementCategories(announcement).some((category) => URGENT_CATEGORIES.includes(category))
}

/** 'emergency' | 'advisory' | 'info' — drives the resident urgency chip. */
export function urgencyOf(announcement) {
  if (isUrgentAnnouncement(announcement)) return 'emergency'
  const categories = announcementCategories(announcement)
  if (categories.some((category) => ADVISORY_CATEGORIES.includes(category))) return 'advisory'
  return 'info'
}

/** Most recent non-expired urgent announcement, or null. */
export function findUrgentAnnouncement(announcements, now = new Date(), { unreadOnly = false } = {}) {
  if (!Array.isArray(announcements)) return null
  return announcements
    .filter((announcement) => isUrgentAnnouncement(announcement, now) && (!unreadOnly || !announcement.is_read))
    .sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0))[0] || null
}
