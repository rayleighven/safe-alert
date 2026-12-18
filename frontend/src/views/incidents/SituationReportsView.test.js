import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import SituationReportsView from './SituationReportsView.vue'
import * as evacuationCentersApi from '@/services/evacuationCentersApi'
import * as situationReportsApi from '@/services/situationReportsApi'
import { listBarangays } from '@/services/coreApi'
import { useAuthStore } from '@/stores/auth'

vi.mock('vue-router', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    RouterLink: {
      props: ['to'],
      template: '<a href="#"><slot /></a>',
    },
  }
})

vi.mock('@/services/evacuationCentersApi', () => ({
  listDisasters: vi.fn(),
}))

vi.mock('@/services/situationReportsApi', () => ({
  getSituationReportOverview: vi.fn(),
  listSituationReports: vi.fn(),
  submitSituationReport: vi.fn(),
}))

vi.mock('@/services/coreApi', () => ({
  listBarangays: vi.fn(),
}))

const DISASTER = {
  disaster_id: 'd1',
  name: 'Typhoon Alpha',
  type: 'Flood',
  status: 'Ongoing',
  barangay: null,
  declared_at: '2026-12-18T01:00:00Z',
  report_interval_minutes: 45,
}

const OVERVIEW = {
  disaster: {
    ...DISASTER,
    barangay_id: null,
    barangay_name: null,
  },
  freshness_limit_minutes: 45,
  totals: {
    affected_households: 10,
    people_affected: 40,
    people_evacuated: 15,
    injured: null,
    missing: null,
    deceased: 2,
  },
  barangays: [
    {
      barangay_id: 'b1',
      barangay_name: 'Cambanac',
      freshness: 'Current',
      age_minutes: 12,
      flags: ['URGENT_NEEDS', 'EVACUATION_MISMATCH'],
      evacuation_comparison: { reported_evacuated: 15, active_checked_in: 8 },
      latest_report: {
        report_id: 'r1',
        disaster: 'd1',
        barangay: 'b1',
        barangay_name: 'Cambanac',
        submitted_by_name: 'Ana Santos',
        as_of: '2026-12-18T03:00:00Z',
        submitted_at: '2026-12-18T03:15:00Z',
        freshness: 'Current',
        age_minutes: 12,
        affected_households: 10,
        people_affected: null,
        people_evacuated: 15,
        injured: null,
        missing: null,
        deceased: 2,
        road_access: 'Passable',
        water_status: 'Available',
        power_status: 'Disrupted',
        communications_status: 'Available',
        urgent_needs: 'Drinking water',
        situation_summary: 'Water receding slowly.',
        correction_reason: 'Duplicate hospital entry removed.',
      },
      confirmed_counts: {
        affected_households: { value: 10, age_minutes: 12, is_carried_forward: false },
        people_affected: { value: 40, age_minutes: 45, is_carried_forward: true },
        people_evacuated: { value: 15, age_minutes: 12, is_carried_forward: false },
        injured: { value: null, age_minutes: null, is_carried_forward: false },
        missing: { value: null, age_minutes: null, is_carried_forward: false },
        deceased: { value: 2, age_minutes: 12, is_carried_forward: false },
      },
    },
  ],
}

describe('SituationReportsView', () => {
  let wrapper
  let pinia

  beforeEach(() => {
    vi.clearAllMocks()
    pinia = createPinia()
    setActivePinia(pinia)
    evacuationCentersApi.listDisasters.mockResolvedValue({ data: [DISASTER] })
    listBarangays.mockResolvedValue({ data: [{ barangay_id: 'b1', name: 'Cambanac' }] })
    situationReportsApi.getSituationReportOverview.mockResolvedValue({ data: OVERVIEW })
    situationReportsApi.listSituationReports.mockResolvedValue({
      data: [
        {
          report_id: 'r1',
          disaster: 'd1',
          barangay: 'b1',
          barangay_name: 'Cambanac',
          submitted_by_name: 'Ana Santos',
          as_of: '2026-12-18T03:00:00Z',
          submitted_at: '2026-12-18T03:15:00Z',
          affected_households: 10,
          people_affected: null,
          people_evacuated: 15,
          injured: null,
          missing: null,
          deceased: 0,
          road_access: 'Passable',
          water_status: 'Available',
          power_status: 'Disrupted',
          communications_status: 'Available',
          urgent_needs: 'Drinking water',
          situation_summary: 'Water receding slowly.',
          correction_reason: 'Duplicate hospital entry removed.',
        },
      ],
    })
    situationReportsApi.submitSituationReport.mockResolvedValue({ data: { report_id: 'r2' } })
  })

  afterEach(() => {
    wrapper?.unmount()
  })

  async function mountView(role = 'Barangay Secretary') {
    useAuthStore().user = { user_id: 'u1', username: 'sec', role, barangay: 'b1' }
    wrapper = mount(SituationReportsView, {
      global: { plugins: [pinia] },
    })
    await flushPromises()
    return wrapper
  }

  it('shows carried-forward values with age, flags, evacuation comparison, and Not confirmed for null', async () => {
    await mountView('MDRRMO Officer')
    const text = wrapper.text()

    expect(text).toContain('45 minutes')
    expect(text).toContain('As of 12 minutes ago')
    expect(text).toContain('Carried forward · As of 45m ago')
    expect(text).toContain('Not confirmed')
    expect(text).toContain('Urgent needs')
    expect(text).toContain('Evacuation mismatch')
    expect(text).toContain('Confirmed evacuated 15 vs 8 actively checked in.')
    expect(text).toContain('Recorded')
    expect(text).toContain('Correction reason: Duplicate hospital entry removed.')
  })

  it('defaults count fields to Not confirmed (null) and allows 0 when toggled off', async () => {
    await mountView('Barangay Secretary')

    const evacuatedToggle = wrapper.find('#not-confirmed-people_evacuated')
    const evacuatedInput = wrapper.find('#count-people_evacuated')
    expect(evacuatedToggle.element.checked).toBe(true)
    expect(evacuatedInput.element.disabled).toBe(true)

    await evacuatedToggle.setValue(false)
    expect(evacuatedInput.element.disabled).toBe(false)
    await evacuatedInput.setValue('0')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(situationReportsApi.submitSituationReport).toHaveBeenCalledWith(
      expect.objectContaining({
        disaster: 'd1',
        affected_households: null,
        people_affected: null,
        people_evacuated: 0,
        injured: null,
        missing: null,
        deceased: null,
      }),
    )
  })

  it('shows correction_reason only when deceased or missing decreases below last confirmed', async () => {
    await mountView('Barangay Secretary')

    expect(wrapper.find('form').text()).not.toContain('Correction reason')

    await wrapper.find('#not-confirmed-deceased').setValue(false)
    await wrapper.find('#count-deceased').setValue('1')
    expect(wrapper.find('form').text()).toContain('Correction reason')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(situationReportsApi.submitSituationReport).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('correction reason')

    const correctionTextarea = wrapper.findAll('textarea').at(0)
    await correctionTextarea.setValue('Misreported earlier.')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(situationReportsApi.submitSituationReport).toHaveBeenCalledWith(
      expect.objectContaining({
        disaster: 'd1',
        deceased: 1,
        correction_reason: 'Misreported earlier.',
      }),
    )
  })

  it('sorts barangays by flagged, overdue, current, then awaiting first report only for MDRRMO', async () => {
    situationReportsApi.getSituationReportOverview.mockResolvedValue({
      data: {
        ...OVERVIEW,
        barangays: [
          {
            barangay_id: 'b_wait',
            barangay_name: 'Awaiting Brgy',
            freshness: 'No report',
            age_minutes: 10,
            flags: [],
            evacuation_comparison: { reported_evacuated: null, active_checked_in: 0 },
            latest_report: null,
            confirmed_counts: OVERVIEW.barangays[0].confirmed_counts,
          },
          {
            barangay_id: 'b_curr',
            barangay_name: 'Current Brgy',
            freshness: 'Current',
            age_minutes: 10,
            flags: [],
            evacuation_comparison: { reported_evacuated: null, active_checked_in: 0 },
            latest_report: null,
            confirmed_counts: OVERVIEW.barangays[0].confirmed_counts,
          },
          {
            barangay_id: 'b_over',
            barangay_name: 'Overdue Brgy',
            freshness: 'Overdue',
            age_minutes: 90,
            flags: [],
            evacuation_comparison: { reported_evacuated: null, active_checked_in: 0 },
            latest_report: null,
            confirmed_counts: OVERVIEW.barangays[0].confirmed_counts,
          },
          {
            barangay_id: 'b_flag',
            barangay_name: 'Flagged Brgy',
            freshness: 'Current',
            age_minutes: 5,
            flags: ['ROAD_BLOCKED'],
            evacuation_comparison: { reported_evacuated: null, active_checked_in: 0 },
            latest_report: null,
            confirmed_counts: OVERVIEW.barangays[0].confirmed_counts,
          },
        ],
      },
    })

    await mountView('MDRRMO Officer')
    const mdrrmoHeadings = wrapper.findAll('h3').map((el) => el.text())
    expect(mdrrmoHeadings).toEqual(['Flagged Brgy', 'Overdue Brgy', 'Current Brgy', 'Awaiting Brgy'])

    wrapper.unmount()
    await mountView('Barangay Secretary')
    const secHeadings = wrapper.findAll('h3').map((el) => el.text())
    expect(secHeadings).toEqual(['Awaiting Brgy', 'Current Brgy', 'Overdue Brgy', 'Flagged Brgy'])
  })

  it('loads per-barangay report history newest first', async () => {
    await mountView('MDRRMO Officer')

    const historyButton = wrapper.findAll('button').find((btn) => btn.text().includes('View history'))
    await historyButton.trigger('click')
    await flushPromises()

    expect(situationReportsApi.listSituationReports).toHaveBeenCalledWith({
      disaster: 'd1',
      barangay: 'b1',
      page_size: 200,
    })
    const text = wrapper.text()
    expect(text).toContain('Report history · Cambanac')
    expect(text).toContain('Submitted by Ana Santos')
    expect(text).toContain('Duplicate hospital entry removed.')
  })
})
