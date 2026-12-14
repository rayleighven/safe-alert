import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import HouseholdPicker from './HouseholdPicker.vue'
import * as householdsApi from '@/services/householdsApi'

vi.mock('@/services/householdsApi', () => ({
  listHouseholds: vi.fn(),
  listPuroks: vi.fn(),
}))

const ROWS = [
  {
    household_id: 'h1', household_number: 'HH-001', head_of_family: 'Juan Dela Cruz',
    purok: 'Purok 1', evacuation_priority: 'High',
  },
  {
    household_id: 'h2', household_number: 'HH-002', head_of_family: 'Maria Santos',
    purok: 'Purok 2', evacuation_priority: 'Low',
  },
]

describe('HouseholdPicker', () => {
  let wrapper

  beforeEach(() => {
    vi.clearAllMocks()
    householdsApi.listPuroks.mockResolvedValue({ data: ['Purok 1', 'Purok 2'] })
    householdsApi.listHouseholds.mockResolvedValue({ data: { count: 2, results: ROWS } })
  })

  afterEach(() => {
    wrapper?.unmount()
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('opens with lazy loading, filters server-side, and emits the selection', async () => {
    wrapper = mount(HouseholdPicker, { attachTo: document.body })
    expect(householdsApi.listHouseholds).not.toHaveBeenCalled()

    await wrapper.get('button').trigger('click')
    await flushPromises()

    expect(householdsApi.listPuroks).toHaveBeenCalledOnce()
    expect(householdsApi.listHouseholds).toHaveBeenCalledWith({ page_size: 50 })
    expect(wrapper.text()).toContain('HH-001')
    expect(wrapper.text()).toContain('Juan Dela Cruz')

    vi.useFakeTimers()
    await wrapper.get('input[type="search"]').setValue('Juan')
    await vi.advanceTimersByTimeAsync(300)
    await flushPromises()
    expect(householdsApi.listHouseholds).toHaveBeenLastCalledWith({
      page_size: 50, search: 'Juan',
    })

    const selects = wrapper.findAll('select')
    await selects[0].setValue('Purok 1')
    await vi.advanceTimersByTimeAsync(300)
    await flushPromises()
    expect(householdsApi.listHouseholds).toHaveBeenLastCalledWith({
      page_size: 50, search: 'Juan', purok: 'Purok 1',
    })

    await selects[1].setValue('High')
    await vi.advanceTimersByTimeAsync(300)
    await flushPromises()
    expect(householdsApi.listHouseholds).toHaveBeenLastCalledWith({
      page_size: 50, search: 'Juan', purok: 'Purok 1', priority: 'High',
    })

    await wrapper.findAll('[role="option"]')[0].trigger('click')

    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual(['h1'])
    expect(wrapper.emitted('select')?.[0]?.[0]?.household_id).toBe('h1')
    expect(wrapper.find('[role="listbox"]').exists()).toBe(false)
  })
})
