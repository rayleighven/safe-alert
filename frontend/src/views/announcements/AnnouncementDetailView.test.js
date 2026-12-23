import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AnnouncementDetailView from './AnnouncementDetailView.vue'
import { useAuthStore } from '@/stores/auth'
import { useAnnouncementsStore } from '@/stores/announcements'
import * as announcementsApi from '@/services/announcementsApi'

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { id: 'ann-1' } }),
  useRouter: () => ({ push: vi.fn() }),
}))

vi.mock('@/services/announcementsApi', () => ({
  getAnnouncement: vi.fn(),
  getUnreadAnnouncementCount: vi.fn(),
  markAnnouncementRead: vi.fn(),
  archiveAnnouncement: vi.fn(),
}))

function mountDetail(role = 'Resident') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const authStore = useAuthStore()
  authStore.user = { user_id: 'u-1', role, barangay: 'brgy-1' }

  return mount(AnnouncementDetailView, {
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

describe('AnnouncementDetailView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('marks an unread announcement as read when opened and updates the badge store', async () => {
    announcementsApi.getAnnouncement.mockResolvedValue({
      data: {
        announcement_id: 'ann-1',
        barangay: 'brgy-1',
        title: 'Evacuation advisory',
        body: 'Proceed to the covered court.',
        is_public: true,
        is_read: false,
        created_at: '2026-12-23T00:00:00Z',
        categories: [{ announcement_category_id: 'cat-1', category: 'Emergency' }],
      },
    })
    announcementsApi.markAnnouncementRead.mockResolvedValue({
      data: { announcement_id: 'ann-1', is_read: true, unread_count: 2 },
    })

    const wrapper = mountDetail('MDRRMO Officer')
    await flushPromises()

    const announcementsStore = useAnnouncementsStore()
    expect(announcementsApi.getAnnouncement).toHaveBeenCalledWith('ann-1')
    expect(announcementsApi.markAnnouncementRead).toHaveBeenCalledWith('ann-1')
    expect(announcementsStore.unreadCount).toBe(2)
    expect(wrapper.text()).toContain('Evacuation advisory')
    expect(wrapper.text()).toContain('Read')
  })

  it('shows an error alert if marking read fails and keeps status unread', async () => {
    announcementsApi.getAnnouncement.mockResolvedValue({
      data: {
        announcement_id: 'ann-1',
        barangay: 'brgy-1',
        title: 'Evacuation advisory',
        body: 'Proceed to the covered court.',
        is_public: true,
        is_read: false,
        created_at: '2026-12-23T00:00:00Z',
        categories: [{ announcement_category_id: 'cat-1', category: 'Emergency' }],
      },
    })
    announcementsApi.markAnnouncementRead.mockRejectedValue(new Error('Network error'))

    const wrapper = mountDetail('Resident')
    await flushPromises()

    expect(wrapper.text()).toContain('Could not update the read status')
    expect(wrapper.text()).toContain('Unread')
  })
})
