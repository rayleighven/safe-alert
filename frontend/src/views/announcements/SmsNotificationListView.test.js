import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import SmsNotificationListView from './SmsNotificationListView.vue'
import * as announcementsApi from '@/services/announcementsApi'
import * as householdsApi from '@/services/householdsApi'
import { confirmAction } from '@/services/confirm'
import { useAuthStore } from '@/stores/auth'

const mockReplace = vi.fn()

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    useRouter: () => ({ replace: mockReplace }),
    RouterLink: {
      props: ['to'],
      template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
    },
  }
})

vi.mock('@/services/announcementsApi', () => ({
  listSmsNotifications: vi.fn(),
  sendSmsNotification: vi.fn(),
  getSmsNotification: vi.fn(),
  retrySmsNotification: vi.fn(),
  reconcileSmsNotification: vi.fn(),
}))

vi.mock('@/services/householdsApi', () => ({
  listHouseholds: vi.fn(),
  listPuroks: vi.fn(),
}))

vi.mock('@/services/confirm', () => ({
  confirmAction: vi.fn(),
}))

const SAMPLE_HOUSEHOLDS = [
  {
    household_id: 'h1',
    household_number: 'FAKE-POB-00001',
    head_of_family: 'Pamela Campbell',
    purok: 'Purok 4',
    evacuation_priority: 'High',
  },
  {
    household_id: 'h2',
    household_number: 'FAKE-POB-00002',
    head_of_family: 'Ryan Collier',
    purok: 'Purok 1',
    evacuation_priority: 'Medium',
  },
]

describe('SmsNotificationListView', () => {
  let wrapper

  beforeEach(() => {
    vi.clearAllMocks()
    setActivePinia(createPinia())
    const authStore = useAuthStore()
    authStore.user = {
      user_id: 'u1',
      username: 'sec',
      role: 'Barangay Secretary',
      barangay_name: 'Poblacion',
    }
    announcementsApi.listSmsNotifications.mockResolvedValue({ data: { count: 0, results: [] } })
    householdsApi.listPuroks.mockResolvedValue({ data: ['Purok 1', 'Purok 4'] })
    householdsApi.listHouseholds.mockResolvedValue({ data: { count: 2, next: null, results: SAMPLE_HOUSEHOLDS } })
    confirmAction.mockResolvedValue(true)
    announcementsApi.sendSmsNotification.mockResolvedValue({
      data: {
        sms_id: 'sms-1',
        status: 'Simulated',
        sent_count: 2,
        failed_count: 0,
        total_recipients: 2,
      },
    })
  })

  afterEach(() => {
    wrapper?.unmount()
  })

  it('supports multiselecting households, shows inline validation when empty, and confirms chosen households before sending', async () => {
    wrapper = mount(SmsNotificationListView)
    await flushPromises()

    const newBroadcastBtn = wrapper.findAll('button').find((btn) => btn.text().includes('New Broadcast'))
    await newBroadcastBtn.trigger('click')

    await wrapper.get('#sms-subject').setValue('Flood Warning')
    await wrapper.get('#sms-body').setValue('Evacuate to Poblacion covered court now.')
    await wrapper.get('#sms-recipients').setValue('Custom')
    await flushPromises()

    expect(wrapper.find('select[multiple]').exists()).toBe(false)
    expect(wrapper.text()).toContain('Selected recipients (0)')

    await wrapper.get('form').trigger('submit')
    expect(wrapper.text()).toContain('Select at least one household before sending.')
    expect(confirmAction).not.toHaveBeenCalled()

    const checkboxes = wrapper.findAll('input[type="checkbox"]')
    await checkboxes[0].setValue(true)
    await checkboxes[1].setValue(true)

    expect(wrapper.text()).toContain('2 households selected')
    expect(wrapper.text()).toContain('Selected recipients (2)')
    expect(wrapper.text()).not.toContain('Select at least one household before sending.')

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(confirmAction).toHaveBeenCalledWith(expect.objectContaining({
      title: 'Send SMS to 2 selected households?',
      confirmLabel: 'Send to 2 households',
    }))
    expect(confirmAction.mock.calls[0][0].message).toContain('FAKE-POB-00001 (Pamela Campbell)')
    expect(confirmAction.mock.calls[0][0].message).toContain('FAKE-POB-00002 (Ryan Collier)')

    expect(announcementsApi.sendSmsNotification).toHaveBeenCalledWith(expect.objectContaining({
      subject: 'Flood Warning',
      message_body: 'Evacuate to Poblacion covered court now.',
      recipient_type: 'Custom',
      household_ids: ['h1', 'h2'],
    }))
  })
})
