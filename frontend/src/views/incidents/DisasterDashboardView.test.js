import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import DisasterDashboardView from './DisasterDashboardView.vue'
import * as evacuationCentersApi from '@/services/evacuationCentersApi'
import { listBarangays } from '@/services/coreApi'
import { useAuthStore } from '@/stores/auth'

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    useRoute: () => ({ query: {} }),
    useRouter: () => ({ replace: vi.fn() }),
    RouterLink: {
      props: ['to'],
      template: '<a href="#"><slot /></a>',
    },
  }
})

vi.mock('@/services/evacuationCentersApi', () => ({
  listDisasters: vi.fn(),
  getDisasterImpact: vi.fn(),
  getDisasterImpactPrefill: vi.fn(),
  saveDisasterImpact: vi.fn(),
  updateDisaster: vi.fn(),
  createDisaster: vi.fn(),
  declareDisaster: vi.fn(),
  resolveDisaster: vi.fn(),
  reopenDisaster: vi.fn(),
}))

vi.mock('@/services/coreApi', () => ({
  listBarangays: vi.fn(),
}))

const BARANGAYS = [{ barangay_id: 'b1', name: 'Poblacion' }]

const DISASTERS = [
  {
    disaster_id: 'd-ongoing',
    barangay: 'b1',
    type: 'Flood',
    name: 'River Swell',
    status: 'Ongoing',
    declared_at: '2026-12-18T01:00:00Z',
    resolved_at: null,
    has_impact_log: false,
    impact_finalized_by_name: null,
    impact_finalized_at: null,
  },
  {
    disaster_id: 'd-municipal',
    barangay: null,
    type: 'Flood',
    name: 'Typhoon Global',
    status: 'Resolved',
    declared_at: '2026-11-01T08:00:00Z',
    resolved_at: '2026-11-03T08:00:00Z',
    has_impact_log: true,
    impact_finalized_by_name: 'Maria Reyes',
    impact_finalized_at: '2026-11-04T09:00:00Z',
  },
  {
    disaster_id: 'd-barangay',
    barangay: 'b1',
    type: 'Fire',
    name: 'Market fire',
    status: 'Resolved',
    declared_at: '2026-10-01T08:00:00Z',
    resolved_at: '2026-10-02T08:00:00Z',
    has_impact_log: false,
    impact_finalized_by_name: null,
    impact_finalized_at: null,
  },
]

const IMPACT = {
  impact_id: 'i1',
  disaster: 'd-municipal',
  logged_by_name: 'Maria Reyes',
  logged_at: '2026-11-04T09:00:00Z',
  finalized_by_name: 'Maria Reyes',
  finalized_at: '2026-11-04T09:00:00Z',
  affected_households: 12,
  people_affected: 45,
  people_evacuated: 30,
  injured: 2,
  missing: 0,
  deceased: 1,
  houses_damaged: 5,
  houses_destroyed: 2,
  estimated_damage_cost: 150000,
  infrastructure_damage: 'Bridge washed out',
  agriculture_damage: '',
  other_damage: '',
}

function findButton(text) {
  return [...document.querySelectorAll('button')]
    .find((element) => element.textContent.trim() === text)
}

function clickButton(text) {
  const button = findButton(text)
  expect(button, `expected a "${text}" button`).toBeTruthy()
  button.click()
}

function bodyText() {
  return document.body.textContent || ''
}

describe('DisasterDashboardView', () => {
  let wrapper
  let pinia

  beforeEach(() => {
    vi.clearAllMocks()
    document.body.innerHTML = ''
    pinia = createPinia()
    setActivePinia(pinia)

    evacuationCentersApi.listDisasters.mockResolvedValue({ data: DISASTERS })
    evacuationCentersApi.getDisasterImpact.mockResolvedValue({ data: IMPACT })
    evacuationCentersApi.getDisasterImpactPrefill.mockResolvedValue({
      data: {
        affected_households: 8,
        people_affected: 32,
        people_evacuated: 10,
        injured: 0,
        missing: null,
        deceased: null,
        finalized_by: null,
        finalized_at: null,
      },
    })
    evacuationCentersApi.saveDisasterImpact.mockResolvedValue({
      data: {
        ...IMPACT,
        disaster: 'd-barangay',
        finalized_by_name: 'Ana Santos',
        finalized_at: '2026-10-03T10:00:00Z',
      },
    })
    listBarangays.mockResolvedValue({ data: BARANGAYS })
  })

  afterEach(() => {
    wrapper?.unmount()
    document.body.innerHTML = ''
  })

  async function mountView(role, { tab = 'Resolved history' } = {}) {
    useAuthStore().user = { user_id: 'u1', username: 'staff', role }

    wrapper = mount(DisasterDashboardView, {
      global: {
        plugins: [pinia],
        stubs: {
          RouterLink: { props: ['to'], template: '<a href="#"><slot /></a>' },
        },
      },
      attachTo: document.body,
    })
    await flushPromises()
    if (tab && tab !== 'Ongoing') {
      clickButton(tab)
      await flushPromises()
    }
    return wrapper
  }

  it('shows a healthworker the full damage log of a municipality-wide disaster, read-only', async () => {
    await mountView('Barangay Healthworker')

    expect(findButton('Declare disaster')).toBeUndefined()
    expect(findButton('Reopen')).toBeUndefined()
    expect(bodyText()).toContain('Impact pending')
    expect(bodyText()).toContain('Finalized by Maria Reyes on')

    clickButton('View damage log')
    await flushPromises()

    const text = bodyText()
    expect(text).toContain('Typhoon Global')
    expect(text).toContain('Municipality-wide')
    expect(text).toContain('Bridge washed out')
    expect(text).toContain('Maria Reyes')
    expect(text).toContain('Estimated damage cost (PHP)')
    expect(findButton('Save damage log')).toBeUndefined()
    expect(findButton('Close')).toBeTruthy()
  })

  it('lets a secretary read a municipality-wide log without a save action', async () => {
    await mountView('Barangay Secretary')

    clickButton('View damage log')
    await flushPromises()

    expect(evacuationCentersApi.getDisasterImpact).toHaveBeenCalledWith('d-municipal')
    expect(bodyText()).not.toContain('No damage log has been recorded')
    expect(findButton('Save damage log')).toBeUndefined()
  })

  it('prefills an unlogged resolved disaster without zeroing nulls and finalizes only on save', async () => {
    evacuationCentersApi.getDisasterImpact.mockRejectedValueOnce({ response: { status: 404 } })
    await mountView('Barangay Secretary')

    clickButton('Log disaster damage')
    await flushPromises()

    expect(evacuationCentersApi.getDisasterImpactPrefill).toHaveBeenCalledWith('d-barangay')
    expect(bodyText()).toContain('Prefilled from the latest confirmed barangay situation reports')

    const numberInputs = [...document.querySelectorAll('form input[type="number"]')]
    expect(numberInputs[0].value).toBe('8')   // affected_households
    expect(numberInputs[3].value).toBe('0')   // injured = 0 preserved
    expect(numberInputs[4].value).toBe('')    // missing = null stays blank

    clickButton('Save damage log')
    await flushPromises()

    expect(evacuationCentersApi.saveDisasterImpact).toHaveBeenCalledWith(
      'd-barangay',
      expect.objectContaining({
        affected_households: 8,
        injured: 0,
        missing: null,
      }),
    )
    expect(bodyText()).toContain('Finalized by Ana Santos on')
  })

  it('shows open check-in and urgent-needs warnings on resolve and requires note + confirmation', async () => {
    evacuationCentersApi.resolveDisaster
      .mockRejectedValueOnce({
        response: {
          status: 400,
          data: {
            requires_confirmation: true,
            open_checkins_count: 2,
            barangays_with_urgent_needs: ['Poblacion'],
            detail: '2 household(s) are still checked in.',
          },
        },
      })
      .mockResolvedValueOnce({
        data: { ...DISASTERS[0], status: 'Resolved', resolved_at: '2026-12-18T05:00:00Z' },
      })

    await mountView('Barangay Secretary', { tab: 'Ongoing' })

    clickButton('Resolve')
    await flushPromises()
    clickButton('Confirm resolve')
    await flushPromises()

    expect(bodyText()).toContain('2 household(s) are still checked in')
    expect(bodyText()).toContain('Barangays with urgent needs: Poblacion')

    const checkboxes = [...document.querySelectorAll('form input[type="checkbox"]')]
    expect(checkboxes).toHaveLength(2)
    checkboxes[0].click()
    checkboxes[1].click()
    const noteArea = document.querySelector('form textarea')
    noteArea.value = 'Evacuees moved to municipal shelter.'
    noteArea.dispatchEvent(new Event('input'))
    await flushPromises()

    clickButton('Confirm resolve')
    await flushPromises()

    expect(evacuationCentersApi.resolveDisaster).toHaveBeenLastCalledWith('d-ongoing', {
      resolution_note: 'Evacuees moved to municipal shelter.',
      confirm_open_checkins: true,
      confirm_urgent_needs: true,
    })
  })

  it('allows MDRRMO only to reopen a resolved disaster with a reason', async () => {
    evacuationCentersApi.reopenDisaster.mockResolvedValue({
      data: { ...DISASTERS[1], status: 'Ongoing', resolved_at: null },
    })

    await mountView('Barangay Secretary')
    expect(findButton('Reopen')).toBeUndefined()
    wrapper.unmount()

    await mountView('MDRRMO Officer')
    clickButton('Reopen')
    await flushPromises()

    const reasonInput = document.querySelector('form textarea')
    reasonInput.value = 'Secondary landslide detected.'
    reasonInput.dispatchEvent(new Event('input'))
    await flushPromises()

    clickButton('Confirm reopen')
    await flushPromises()

    expect(evacuationCentersApi.reopenDisaster).toHaveBeenCalledWith('d-municipal', {
      reason: 'Secondary landslide detected.',
    })
  })
})
