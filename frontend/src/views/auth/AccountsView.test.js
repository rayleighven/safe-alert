import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import AccountsView from './AccountsView.vue'
import * as authApi from '@/services/authApi'
import * as householdsApi from '@/services/householdsApi'
import { useAuthStore } from '@/stores/auth'

const mockReplace = vi.fn()

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    useRoute: () => ({ query: {} }),
    useRouter: () => ({ replace: mockReplace }),
    RouterLink: {
      props: ['to'],
      template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
    },
  }
})

vi.mock('@/services/authApi', () => ({
  listBarangayAccounts: vi.fn(),
  listAccountRoleCounts: vi.fn(),
  createBarangayAccount: vi.fn(),
  createResidentAccount: vi.fn(),
  updateBarangayAccount: vi.fn(),
}))

vi.mock('@/services/householdsApi', () => ({
  listPuroks: vi.fn(),
  listResidentCandidates: vi.fn(),
  getHousehold: vi.fn(),
}))

const SAMPLE_ACCOUNTS = [
  {
    user_id: 'u1',
    username: 'jsec',
    first_name: 'Jonathan',
    last_name: 'Ocampo',
    email: 'jonathan@cambanac.gov.ph',
    role: 'Barangay Secretary',
    assigned_purok: 'Purok 1',
    status: 'Active',
  },
  {
    user_id: 'u2',
    username: 'mhealth',
    first_name: 'Maria',
    last_name: 'Santos',
    email: 'maria@cambanac.gov.ph',
    role: 'Barangay Healthworker',
    assigned_purok: 'Purok 2',
    status: 'Active',
  },
]

describe('AccountsView', () => {
  let wrapper
  let pinia

  beforeEach(() => {
    vi.clearAllMocks()
    document.body.innerHTML = ''
    pinia = createPinia()
    setActivePinia(pinia)

    const authStore = useAuthStore()
    authStore.user = {
      user_id: 'u1',
      username: 'jsec',
      role: 'Barangay Secretary',
      barangay_name: 'Cambanac',
    }

    householdsApi.listPuroks.mockResolvedValue({ data: ['Purok 1', 'Purok 2'] })
    householdsApi.listResidentCandidates.mockResolvedValue({
      data: [
        {
          household_id: 'h1',
          household_number: 'HH-001',
          head_of_family: 'Pedro Reyes',
          purok: 'Purok 1',
          head_email: 'pedro@example.com',
        },
      ],
    })
    authApi.listBarangayAccounts.mockResolvedValue({
      data: { count: SAMPLE_ACCOUNTS.length, results: SAMPLE_ACCOUNTS },
    })
    authApi.listAccountRoleCounts.mockResolvedValue({
      data: { total: 5, staff: 2, residents: 3 },
    })
  })

  afterEach(() => {
    wrapper?.unmount()
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('renders real filter select controls, clean header actions, and formatted account rows', async () => {
    wrapper = mount(AccountsView, {
  global: {
        plugins: [pinia],
        stubs: {
          RouterLink: {
            props: ['to'],
            template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
          },
        },
      },
      attachTo: document.body,
    })
    await flushPromises()

    // Unregistered <appselect> or <appcard> tags must never appear.
    expect(wrapper.find('appselect').exists()).toBe(false)
    expect(wrapper.find('appcard').exists()).toBe(false)

    // Both filter dropdowns render as real <select> elements with their options.
    const purokSelect = wrapper.get('#accounts-purok-filter')
    const statusSelect = wrapper.get('#accounts-status-filter')
    expect(purokSelect.element.tagName).toBe('SELECT')
    expect(statusSelect.element.tagName).toBe('SELECT')
    expect(purokSelect.findAll('option').map((o) => o.text())).toEqual(['All puroks', 'Purok 1', 'Purok 2'])
    expect(statusSelect.findAll('option').map((o) => o.text())).toEqual(['All statuses', 'Active', 'Inactive', 'Archived'])

    // Username and email are separated cleanly rather than concatenated.
    expect(wrapper.text()).toContain('@jsec')
    expect(wrapper.text()).not.toContain('@jsecjonathan@cambanac.gov.ph')

    // Filtering updates API calls and shows Reset button.
    vi.useFakeTimers()
    await purokSelect.setValue('Purok 1')
    await vi.advanceTimersByTimeAsync(300)
    await flushPromises()
    expect(authApi.listBarangayAccounts).toHaveBeenLastCalledWith({
      page: 1,
      page_size: 50,
      purok: 'Purok 1',
      role_group: 'staff',
    })

    const resetButton = wrapper.findAll('button').find((b) => b.text().trim() === 'Reset')
    expect(resetButton).toBeTruthy()
    await resetButton.trigger('click')
    await vi.advanceTimersByTimeAsync(300)
    await flushPromises()
    expect(purokSelect.element.value).toBe('')
  })

  it('opens staff and resident account creation inside modals instead of inline forms', async () => {
    wrapper = mount(AccountsView, {
  global: {
        plugins: [pinia],
        stubs: {
          RouterLink: {
            props: ['to'],
            template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
          },
        },
      },
      attachTo: document.body,
    })
    await flushPromises()

    expect(document.body.querySelector('[role="dialog"]')).toBeNull()

    const addAccountBtn = wrapper.findAll('button').find((b) => b.text().includes('Add account'))
    await addAccountBtn.trigger('click')
    await flushPromises()

    const staffDialog = document.body.querySelector('[role="dialog"]')
    expect(staffDialog).not.toBeNull()
    expect(staffDialog.textContent).toContain('Add barangay account')

    // Switching to resident account creation closes the staff modal and opens the resident modal.
    const closeBtn = staffDialog.querySelector('button[aria-label="Close dialog"]')
    closeBtn.click()
    await flushPromises()
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()

    const addResidentBtn = wrapper.findAll('button').find((b) => b.text().includes('Add resident account'))
    await addResidentBtn.trigger('click')
    await flushPromises()

    const residentDialog = document.body.querySelector('[role="dialog"]')
    expect(residentDialog).not.toBeNull()
    expect(residentDialog.textContent).toContain('Create resident account')
    expect(residentDialog.textContent).toContain('HH-001 — Pedro Reyes (Purok 1)')
  })
})
