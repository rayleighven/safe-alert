import { ref } from 'vue'
import { defineStore } from 'pinia'
import * as announcementsApi from '@/services/announcementsApi'

export const useAnnouncementsStore = defineStore('announcements', () => {
  const unreadCount = ref(0)

  function setUnreadCount(count) {
    const parsed = Number(count)
    unreadCount.value = Number.isFinite(parsed) && parsed > 0 ? parsed : 0
  }

  async function refreshUnreadCount() {
    try {
      const response = await announcementsApi.getUnreadAnnouncementCount()
      setUnreadCount(response?.data?.unread_count)
    } catch {
      // Keep the last known unread count if the request fails.
    }
    return unreadCount.value
  }

  async function markRead(announcementId) {
    const response = await announcementsApi.markAnnouncementRead(announcementId)
    setUnreadCount(response?.data?.unread_count)
    return response?.data
  }

  async function markAllRead() {
    const response = await announcementsApi.markAllAnnouncementsRead()
    setUnreadCount(response?.data?.unread_count ?? 0)
    return response?.data
  }

  function reset() {
    unreadCount.value = 0
  }

  return {
    unreadCount,
    setUnreadCount,
    refreshUnreadCount,
    markRead,
    markAllRead,
    reset,
  }
})
