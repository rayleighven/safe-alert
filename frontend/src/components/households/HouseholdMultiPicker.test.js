import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import HouseholdMultiPicker from './HouseholdMultiPicker.vue'
import * as householdsApi from '@/services/householdsApi'

vi.mock('@/services/householdsApi', () => ({
  listHouseholds: vi.fn(),
  listPuroks: vi.fn(),
}))

const HOUSEHOLDS = [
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
  {
    household_id: 'h3',
    household_number: 'FAKE-POB-00003',
    head_of_family: 'Elizabeth Nguyen',
    purok: 'Purok 2',
    evacuation_priority: 'Low',
  },
]

describe('HouseholdMultiPicker', () => {
  let wrapper

  beforeEach(() => {
    vi.clearAllMocks()
    householdsApi.listPuroks.mockResolvedValue({ data: ['Purok 1', 'Purok 2', 'Purok 4'] })
    householdsApi.listHouseholds.mockResolvedValue({ data: { count: 3, next: null, results: HOUSEHOLDS } })
  })

  afterEach(() => {
    wrapper?.unmount()
    vi.useRealTimers()
  })

  it('allows single-click multiselect without deselecting previous choices', async () => {
    wrapper = mount(HouseholdMultiPicker, {
      props: {
        households: HOUSEHOLDS,
        modelValue: [],
        'onUpdate:modelValue': (next) => wrapper.setProps({ modelValue: next }),
      },
    })

    const checkboxes = wrapper.findAll('input[type="checkbox"]')
    expect(checkboxes).toHaveLength(3)

    await checkboxes[0].setValue(true)
    expect(wrapper.props('modelValue')).toEqual(['h1'])

    await checkboxes[1].setValue(true)
    expect(wrapper.props('modelValue')).toEqual(['h1', 'h2'])
    expect(wrapper.text()).toContain('2 households selected')
    expect(wrapper.text()).toContain('Selected recipients (2)')
  })

  it('keeps confirmed selected chips visible when filtering and supports chip removal', async () => {
    wrapper = mount(HouseholdMultiPicker, {
      props: {
        households: HOUSEHOLDS,
        modelValue: ['h1', 'h2'],
        'onUpdate:modelValue': (next) => wrapper.setProps({ modelValue: next }),
      },
    })

    await wrapper.get('input[type="search"]').setValue('Elizabeth')

    const visibleOptions = wrapper.findAll('ul[role="listbox"] li')
    expect(visibleOptions).toHaveLength(1)
    expect(visibleOptions[0].text()).toContain('Elizabeth Nguyen')

    const selectedTray = wrapper.get('ul[aria-label="Selected households"]')
    expect(selectedTray.text()).toContain('FAKE-POB-00001')
    expect(selectedTray.text()).toContain('FAKE-POB-00002')

    await wrapper.get('button[aria-label="Remove FAKE-POB-00001 Pamela Campbell"]').trigger('click')
    expect(wrapper.props('modelValue')).toEqual(['h2'])
  })

  it('supports purok filtering, select shown, deselect shown, and clear all', async () => {
    wrapper = mount(HouseholdMultiPicker, {
      props: {
        households: HOUSEHOLDS,
        modelValue: [],
        'onUpdate:modelValue': (next) => wrapper.setProps({ modelValue: next }),
      },
    })

    await wrapper.get('select[aria-label="Filter households by purok"]').setValue('Purok 4')
    expect(wrapper.findAll('ul[role="listbox"] li')).toHaveLength(1)

    const selectShownBtn = wrapper.findAll('button').find((btn) => btn.text().includes('Select shown'))
    await selectShownBtn.trigger('click')
    expect(wrapper.props('modelValue')).toEqual(['h1'])

    await wrapper.get('select[aria-label="Filter households by purok"]').setValue('')
    const selectAllShownBtn = wrapper.findAll('button').find((btn) => btn.text().includes('Select shown'))
    await selectAllShownBtn.trigger('click')
    expect(wrapper.props('modelValue')).toEqual(['h1', 'h2', 'h3'])

    const clearAllBtn = wrapper.findAll('button').find((btn) => btn.text() === 'Clear all')
    await clearAllBtn.trigger('click')
    expect(wrapper.props('modelValue')).toEqual([])
  })

  it('searches server-side beyond initial page and keeps selected household details across searches', async () => {
    const niloRow = {
      household_id: 'h-nilo',
      household_number: 'HH-POB-00001',
      head_of_family: 'Nilo Butay',
      purok: 'Purok 1',
    }
    householdsApi.listHouseholds
      .mockResolvedValueOnce({
        data: { count: 2001, next: 'http://test/api/households/?page=2', results: HOUSEHOLDS },
      })
      .mockResolvedValueOnce({
        data: { count: 1, next: null, results: [niloRow] },
      })

    wrapper = mount(HouseholdMultiPicker, {
      props: {
        modelValue: [],
        'onUpdate:modelValue': (next) => wrapper.setProps({ modelValue: next }),
      },
    })
    await flushPromises()

    expect(householdsApi.listPuroks).toHaveBeenCalledOnce()
    expect(householdsApi.listHouseholds).toHaveBeenCalledWith({ page: 1, page_size: 100 })
    expect(wrapper.text()).toContain('Showing 3 of 2001')

    await wrapper.find('input[type="checkbox"]').setValue(true)

    vi.useFakeTimers()
    await wrapper.get('input[type="search"]').setValue('nilo')
    await vi.advanceTimersByTimeAsync(300)
    await flushPromises()

    expect(householdsApi.listHouseholds).toHaveBeenLastCalledWith({
      page: 1,
      page_size: 100,
      search: 'nilo',
    })
    expect(wrapper.text()).toContain('HH-POB-00001 — Nilo Butay')

    const checkboxes = wrapper.findAll('input[type="checkbox"]')
    await checkboxes[0].setValue(true)

    const selectedTray = wrapper.get('ul[aria-label="Selected households"]')
    expect(selectedTray.text()).toContain('FAKE-POB-00001')
    expect(selectedTray.text()).toContain('HH-POB-00001')
    expect(selectedTray.text()).toContain('Nilo Butay')
  })
})
