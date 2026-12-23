import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AnnouncementListView from './AnnouncementListView.vue'
import { useAuthStore } from '@/stores/auth'
import { useAnnouncementsStore } from '@/stores/announcements'
import * as announcementsApi from '@/services/announcementsApi'

vi.mock('@/services/announcementsApi', () => ({
  listAnnouncements: vi.fn(),
  getUnreadAnnouncementCount: vi.fn(),
  markAnnouncementRead: vi.fn(),
  markAllAnnouncementsRead: vi.fn(),
  archiveAnnouncement: vi.fn(),
}))

const sampleAnnouncements = [
  {
    announcement_id: 'ann-1',
    barangay: 'brgy-1',
    title: 'Flood warning',
    body: 'Move to higher ground.',
    is_public: true,
    is_read: false,
    created_at: '2026-12-23T00:00:00Z',
    categories: [{ announcement_category_id: 'cat-1', category: 'Emergency' }],
  },
  {
    announcement_id: 'ann-2',
    barangay: 'brgy-1',
    title: 'Relief schedule',
    body: 'Distribution at 2 PM.',
    is_public: true,
    is_read: false,
    created_at: '2026-12-22T00:00:00Z',
    categories: [{ announcement_category_id: 'cat-2', category: 'Advisory' }],
  },
]

function mountView(role) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const authStore = useAuthStore()
  authStore.user = { user_id: 'u-1', role, barangay: 'brgy-1', barangay_name: 'Cambanac' }

  announcementsApi.listAnnouncements.mockResolvedValue({
    data: { results: sampleAnnouncements.map((item) => ({ ...item })) },
  })
  announcementsApi.getUnreadAnnouncementCount.mockResolvedValue({ data: { unread_count: 2 } })
  announcementsApi.markAnnouncementRead.mockResolvedValue({ data: { announcement_id: 'ann-1', is_read: true, unread_count: 1 } })
  announcementsApi.markAllAnnouncementsRead.mockResolvedValue({ data: { marked_count: 2, unread_count: 0 } })

  return mount(AnnouncementListView, {
    global: {
      plugins: [pinia],
      stubs: {
        RouterLink: {
          props: ['to'],
          template: '<a><slot /></a>',
        },
        ImageWithFallback: true,
      },
    },
  })
}

describe('AnnouncementListView read tracking', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('allows residents to mark one and all announcements as read', async () => {
    const wrapper = mountView('Resident')
    await flushPromises()

    const announcementsStore = useAnnouncementsStore()
    expect(announcementsStore.unreadCount).toBe(2)
    expect(announcementsApi.markAnnouncementRead).not.toHaveBeenCalled()
    expect(announcementsApi.markAllAnnouncementsRead).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Mark all as read (2)')
    expect(wrapper.text()).toContain('Unread')

    // Mark single card as read
    const singleButton = wrapper.findAll('button').find((btn) => btn.text().includes('Mark as read') && !btn.text().includes('all'))
    await singleButton.trigger('click')
    await flushPromises()

    expect(announcementsApi.markAnnouncementRead).toHaveBeenCalledWith('ann-1')
    expect(announcementsStore.unreadCount).toBe(1)
    expect(wrapper.text()).toContain('Mark all as read (1)')

    // Mark all as read
    const markAllButton = wrapper.findAll('button').find((btn) => btn.text().includes('Mark all as read'))
    await markAllButton.trigger('click')
    await flushPromises()

    expect(announcementsApi.markAllAnnouncementsRead).toHaveBeenCalledTimes(1)
    expect(announcementsStore.unreadCount).toBe(0)
    expect(wrapper.text()).toContain('All caught up')
  })

  it('allows barangay staff to mark all announcements as read', async () => {
    const wrapper = mountView('Barangay Secretary')
    await flushPromises()

    const announcementsStore = useAnnouncementsStore()
    expect(announcementsStore.unreadCount).toBe(2)
    expect(announcementsApi.markAnnouncementRead).not.toHaveBeenCalled()
    expect(announcementsApi.markAllAnnouncementsRead).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Mark all as read (2)')
    expect(wrapper.text()).toContain('New Announcement')

    const markAllButton = wrapper.findAll('button').find((btn) => btn.text().includes('Mark all as read'))
    await markAllButton.trigger('click')
    await flushPromises()

    expect(announcementsApi.markAllAnnouncementsRead).toHaveBeenCalledTimes(1)
    expect(announcementsStore.unreadCount).toBe(0)
    expect(wrapper.text()).toContain('All caught up')
  })
})
