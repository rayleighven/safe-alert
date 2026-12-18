<template>
  <div class="report-page space-y-6 pb-6">
    <AppPageHeader
      title="Situation reports"
      description="Track the latest barangay conditions during an active disaster."
      :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Situation reports' }]"
    >
      <template #actions>
        <AppButton v-if="overview" variant="secondary" class="print-hide" @click="printSummary">
          Print summary
        </AppButton>
      </template>
    </AppPageHeader>

    <AppAlert v-if="loadError" tone="danger" role="alert">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>{{ loadError }}</span>
        <AppButton variant="secondary" size="sm" class="print-hide" @click="loadPage">Try again</AppButton>
      </div>
    </AppAlert>

    <AppCard v-if="isLoading && !disasters.length" role="status" aria-label="Loading situation reports">
      <AppSkeleton height="2rem" width="55%" />
      <AppSkeleton class="mt-5" height="8rem" />
    </AppCard>

    <AppEmptyState
      v-else-if="!isLoading && disasters.length === 0"
      title="No active disasters"
      description="Situation reports can be submitted after an ongoing disaster has been declared."
    />

    <template v-else-if="overview">
      <AppCard class="print-hide">
        <div class="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
          <AppSelect :model-value="selectedDisasterId" label="Active disaster" @update:model-value="changeDisaster">
            <option v-for="disaster in disasters" :key="disaster.disaster_id" :value="disaster.disaster_id">
              {{ disasterLabel(disaster) }}
            </option>
          </AppSelect>
          <p class="text-sm text-ink-muted">Reports become overdue after {{ overview.freshness_limit_minutes }} minutes.</p>
        </div>
      </AppCard>

      <AppAlert v-if="successMessage" tone="ok" role="status">{{ successMessage }}</AppAlert>
      <AppAlert v-if="formError" tone="danger" role="alert">{{ formError }}</AppAlert>

      <AppCard v-if="canSubmit" class="print-hide">
        <div class="mb-5 border-b border-line pb-4">
          <h2 class="text-lg font-semibold tracking-tight text-ink">Submit barangay update</h2>
          <p class="mt-1 text-sm leading-relaxed text-ink-muted">
            Keep "Not confirmed" enabled for unknown counts; uncheck it and enter 0 when none are confirmed. Use aggregate details only; do not include names or personal identifiers.
          </p>
        </div>

        <form class="space-y-5" @submit.prevent="submitReport">
          <div class="grid gap-4 sm:grid-cols-2">
            <AppInput
              v-model="form.as_of"
              label="Condition as of"
              type="datetime-local"
              hint="Optional. Leave blank to use the current time. Cannot be in the future."
            />
            <AppTextarea
              v-if="needsCorrectionReason"
              v-model="form.correction_reason"
              label="Correction reason"
              :rows="2"
              required
              :hint="correctionHint"
              placeholder="Explain why confirmed deaths or missing decreased from your barangay's previous confirmed total."
            />
          </div>

          <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <div v-for="field in countFieldDefs" :key="field.key" class="space-y-1.5">
              <div class="flex items-center justify-between gap-2">
                <label :for="`count-${field.key}`" class="text-sm font-medium text-ink">{{ field.label }}</label>
                <label class="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-ink-muted">
                  <input
                    :id="`not-confirmed-${field.key}`"
                    :checked="unconfirmed[field.key]"
                    type="checkbox"
                    class="h-4 w-4 rounded border-line text-navy focus:ring-navy"
                    @change="toggleUnconfirmed(field.key, $event.target.checked)"
                  />
                  <span>Not confirmed</span>
                </label>
              </div>
              <AppInput
                :field-id="`count-${field.key}`"
                :model-value="unconfirmed[field.key] ? '' : form[field.key]"
                type="number"
                cast="number"
                min="0"
                step="1"
                :disabled="unconfirmed[field.key]"
                :placeholder="unconfirmed[field.key] ? 'Not confirmed' : '0 if confirmed none'"
                @update:model-value="(val) => { form[field.key] = val }"
              />
            </div>
          </div>

          <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <AppSelect v-model="form.road_access" label="Road access">
              <option v-for="item in roadOptions" :key="item" :value="item">{{ item }}</option>
            </AppSelect>
            <AppSelect v-model="form.water_status" label="Water supply">
              <option v-for="item in utilityOptions" :key="item" :value="item">{{ item }}</option>
            </AppSelect>
            <AppSelect v-model="form.power_status" label="Power">
              <option v-for="item in utilityOptions" :key="item" :value="item">{{ item }}</option>
            </AppSelect>
            <AppSelect v-model="form.communications_status" label="Communications">
              <option v-for="item in utilityOptions" :key="item" :value="item">{{ item }}</option>
            </AppSelect>
          </div>

          <AppTextarea v-model="form.urgent_needs" label="Urgent assistance needed" :rows="3" placeholder="List supplies, support, or response needed." />
          <AppTextarea v-model="form.situation_summary" label="Situation summary" :rows="4" placeholder="Share a concise update for the municipal response team." />

          <div class="flex flex-wrap items-center justify-end gap-3">
            <AppButton type="button" variant="secondary" :disabled="isSubmitting" @click="resetForm">Clear</AppButton>
            <AppButton type="submit" :loading="isSubmitting">Submit update</AppButton>
          </div>
        </form>
      </AppCard>

      <section aria-labelledby="report-overview-title">
        <div class="mb-4 flex flex-wrap items-start justify-between gap-3 rounded-lg border border-navy-line bg-navy-soft px-4 py-4">
          <div>
            <h2 class="text-lg font-semibold tracking-tight text-ink">{{ overview.disaster.name }}</h2>
            <p class="mt-1 text-sm text-ink-muted">
              {{ overview.disaster.type }} · {{ overview.disaster.barangay_name || 'Municipality-wide' }} · Declared {{ formatDateTime(overview.disaster.declared_at) }}
            </p>
          </div>
          <AppBadge tone="danger" dot>{{ overview.disaster.status }}</AppBadge>
        </div>

        <div class="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="report-overview-title" class="text-lg font-semibold tracking-tight text-ink">Barangay status</h2>
            <p class="mt-1 text-sm text-ink-muted">Refreshed {{ formattedAsOf }}</p>
          </div>
          <AppButton variant="secondary" size="sm" class="print-hide" :loading="isRefreshing" @click="loadOverview">Refresh</AppButton>
        </div>

        <div v-if="overview.totals" class="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
          <article v-for="item in totalCards" :key="item.key" class="rounded-lg border border-line bg-surface p-4">
            <p class="text-xs font-semibold uppercase tracking-wide text-ink-faint">{{ item.label }}</p>
            <p class="mt-2 text-2xl font-bold tabular-nums text-ink">{{ formatCount(overview.totals[item.key]) }}</p>
          </article>
        </div>

        <div v-if="displayedBarangays.length" class="space-y-3">
          <AppCard v-for="row in displayedBarangays" :key="row.barangay_id" padding="md">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 class="text-base font-semibold text-ink">{{ row.barangay_name }}</h3>
                <p class="mt-1 text-sm text-ink-muted">{{ freshnessLabel(row) }}</p>
              </div>
              <div class="flex flex-wrap items-center justify-end gap-2">
                <AppBadge
                  v-for="flag in (row.flags || [])"
                  :key="flag"
                  :tone="flagTone(flag)"
                >
                  {{ flagLabel(flag) }}
                </AppBadge>
                <AppBadge :tone="freshnessTone(row.freshness)" dot>{{ row.freshness }}</AppBadge>
                <AppButton
                  variant="secondary"
                  size="sm"
                  class="print-hide"
                  @click="toggleHistory(row.barangay_id)"
                >
                  {{ openHistoryBarangayId === row.barangay_id ? 'Hide history' : 'View history' }}
                </AppButton>
              </div>
            </div>

            <div
              v-if="row.evacuation_comparison && row.flags?.includes('EVACUATION_MISMATCH')"
              class="mt-3 rounded-md border border-info-line bg-info-soft px-3.5 py-2.5 text-sm text-ink"
              role="status"
            >
              <strong class="font-semibold">Evacuation mismatch:</strong>
              Confirmed evacuated {{ formatCount(row.evacuation_comparison.reported_evacuated) }}
              vs {{ formatCount(row.evacuation_comparison.active_checked_in) }} actively checked in.
            </div>
            <p
              v-else-if="row.evacuation_comparison && (row.evacuation_comparison.reported_evacuated !== null || row.evacuation_comparison.active_checked_in > 0)"
              class="mt-2 text-xs text-ink-muted"
            >
              Active shelter check-ins: {{ formatCount(row.evacuation_comparison.active_checked_in) }} · Reported evacuated: {{ formatCount(row.evacuation_comparison.reported_evacuated) }}
            </p>

            <div v-if="row.confirmed_counts" class="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
              <div v-for="item in totalCards" :key="item.key" class="rounded-md bg-sunken px-3 py-2">
                <p class="text-xs font-medium text-ink-muted">{{ item.label }}</p>
                <p class="mt-0.5 font-semibold tabular-nums text-ink">{{ formatCount(row.confirmed_counts[item.key]?.value) }}</p>
                <p class="mt-0.5 text-[11px] text-ink-faint">{{ formatCountAge(row.confirmed_counts[item.key]) }}</p>
              </div>
            </div>

            <div v-if="row.latest_report" class="mt-4 border-t border-line pt-4">
              <p v-if="row.latest_report.situation_summary" class="whitespace-pre-line text-sm leading-relaxed text-ink-secondary">
                {{ row.latest_report.situation_summary }}
              </p>
              <div class="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 xl:grid-cols-4">
                <p><span class="text-ink-muted">Roads:</span> <strong class="font-semibold text-ink">{{ row.latest_report.road_access }}</strong></p>
                <p><span class="text-ink-muted">Water:</span> <strong class="font-semibold text-ink">{{ row.latest_report.water_status }}</strong></p>
                <p><span class="text-ink-muted">Power:</span> <strong class="font-semibold text-ink">{{ row.latest_report.power_status }}</strong></p>
                <p><span class="text-ink-muted">Communications:</span> <strong class="font-semibold text-ink">{{ row.latest_report.communications_status }}</strong></p>
              </div>
              <p v-if="row.latest_report.urgent_needs" class="mt-3 rounded-md border border-ochre-line bg-ochre-soft px-3.5 py-3 text-sm leading-relaxed text-ink">
                <strong class="font-semibold">Urgent needs:</strong> {{ row.latest_report.urgent_needs }}
              </p>
              <p v-if="row.latest_report.correction_reason" class="mt-2 rounded-md border border-line bg-sunken px-3 py-2 text-xs text-ink-secondary">
                <strong class="font-semibold text-ink">Correction reason:</strong> {{ row.latest_report.correction_reason }}
              </p>
              <p class="mt-3 text-xs text-ink-faint">
                Submitted by {{ row.latest_report.submitted_by_name }} · As of {{ formatDateTime(row.latest_report.as_of) }} · Recorded {{ formatDateTime(row.latest_report.submitted_at) }}
              </p>
            </div>

            <div
              v-if="openHistoryBarangayId === row.barangay_id"
              class="print-hide mt-4 border-t border-line pt-4"
            >
              <h4 class="text-sm font-semibold text-ink">Report history · {{ row.barangay_name }}</h4>
              <p v-if="historyLoading[row.barangay_id]" class="mt-2 text-sm text-ink-muted">Loading report history...</p>
              <AppAlert v-else-if="historyError[row.barangay_id]" tone="danger" class="mt-2">
                {{ historyError[row.barangay_id] }}
              </AppAlert>
              <p v-else-if="!(historyByBarangay[row.barangay_id]?.length)" class="mt-2 text-sm text-ink-muted">
                No submitted reports for this barangay yet.
              </p>
              <ul v-else class="mt-3 space-y-2">
                <li
                  v-for="entry in historyByBarangay[row.barangay_id]"
                  :key="entry.report_id"
                  class="rounded-md border border-line bg-sunken p-3 text-xs"
                >
                  <div class="flex flex-wrap items-center justify-between gap-2 text-ink-muted">
                    <span>
                      <strong class="text-ink">As of {{ formatDateTime(entry.as_of) }}</strong>
                      · Recorded {{ formatDateTime(entry.submitted_at) }}
                    </span>
                    <span>Submitted by {{ entry.submitted_by_name }}</span>
                  </div>
                  <div class="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
                    <div v-for="item in totalCards" :key="item.key">
                      <span class="text-ink-muted">{{ item.label }}:</span>
                      <strong class="ml-1 tabular-nums text-ink">{{ formatCount(entry[item.key]) }}</strong>
                    </div>
                  </div>
                  <p class="mt-2 text-ink-muted">
                    Roads {{ entry.road_access }} · Water {{ entry.water_status }} · Power {{ entry.power_status }} · Comms {{ entry.communications_status }}
                  </p>
                  <p v-if="entry.urgent_needs" class="mt-1 text-ink">
                    <strong>Urgent needs:</strong> {{ entry.urgent_needs }}
                  </p>
                  <p v-if="entry.situation_summary" class="mt-1 text-ink-secondary">
                    {{ entry.situation_summary }}
                  </p>
                  <p v-if="entry.correction_reason" class="mt-1 text-ink">
                    <strong>Correction reason:</strong> {{ entry.correction_reason }}
                  </p>
                </li>
              </ul>
            </div>
          </AppCard>
        </div>
        <AppEmptyState v-else title="No barangays to report" description="No barangay records are available for this disaster." />
      </section>

      <p class="print-only mt-6 text-xs text-ink-muted">Generated {{ formattedAsOf }} · SAFE-ALERT</p>
    </template>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import * as evacuationCentersApi from '@/services/evacuationCentersApi'
import * as situationReportsApi from '@/services/situationReportsApi'
import { listResults } from '@/services/api'
import { listBarangays } from '@/services/coreApi'
import { useAuthStore } from '@/stores/auth'
import { getPermissions } from '@/services/permissions'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppTextarea from '@/components/ui/AppTextarea.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'

const authStore = useAuthStore()
const permissions = computed(() => getPermissions(authStore.user))
const canSubmit = computed(() => permissions.value.canSubmitSituationReports)
const isMdrrmo = computed(() => authStore.user?.role === 'MDRRMO Officer')

const disasters = ref([])
const barangays = ref([])
const selectedDisasterId = ref('')
const overview = ref(null)
const isLoading = ref(true)
const isRefreshing = ref(false)
const isSubmitting = ref(false)
const loadError = ref('')
const formError = ref('')
const successMessage = ref('')
const updatedAt = ref(null)
const openHistoryBarangayId = ref('')
const historyByBarangay = reactive({})
const historyLoading = reactive({})
const historyError = reactive({})
let refreshTimer

const roadOptions = ['Unknown', 'Passable', 'Restricted', 'Blocked']
const utilityOptions = ['Unknown', 'Available', 'Disrupted']
const countFieldDefs = [
  { key: 'affected_households', label: 'Affected households' },
  { key: 'people_affected', label: 'People affected' },
  { key: 'people_evacuated', label: 'People evacuated' },
  { key: 'injured', label: 'People injured' },
  { key: 'missing', label: 'People missing' },
  { key: 'deceased', label: 'Deaths confirmed' },
]
const countFields = countFieldDefs.map((field) => field.key)
const totalCards = [
  { key: 'affected_households', label: 'Affected households' },
  { key: 'people_affected', label: 'People affected' },
  { key: 'people_evacuated', label: 'Evacuated' },
  { key: 'injured', label: 'Injured' },
  { key: 'missing', label: 'Missing' },
  { key: 'deceased', label: 'Deaths' },
]

const flagMeta = {
  ROAD_BLOCKED: { label: 'Road blocked', tone: 'danger' },
  URGENT_NEEDS: { label: 'Urgent needs', tone: 'ochre' },
  CASUALTIES: { label: 'Casualties', tone: 'danger' },
  EVACUATION_MISMATCH: { label: 'Evacuation mismatch', tone: 'info' },
}

const form = reactive({
  as_of: '',
  correction_reason: '',
  affected_households: '',
  people_affected: '',
  people_evacuated: '',
  injured: '',
  missing: '',
  deceased: '',
  road_access: 'Unknown',
  water_status: 'Unknown',
  power_status: 'Unknown',
  communications_status: 'Unknown',
  urgent_needs: '',
  situation_summary: '',
})

const unconfirmed = reactive({
  affected_households: true,
  people_affected: true,
  people_evacuated: true,
  injured: true,
  missing: true,
  deceased: true,
})

function toggleUnconfirmed(field, isUnconfirmed) {
  unconfirmed[field] = isUnconfirmed
  if (isUnconfirmed) {
    form[field] = ''
  }
}

const currentBarangayConfirmed = computed(() => {
  const barangayId = authStore.user?.barangay
  const row = overview.value?.barangays?.find((item) => item.barangay_id === barangayId) || overview.value?.barangays?.[0]
  return row?.confirmed_counts || null
})

function barangayPriorityRank(row) {
  if ((row.flags?.length || 0) > 0) return 0
  if (row.freshness === 'Overdue') return 1
  if (row.freshness === 'Current') return 2
  return 3
}

const displayedBarangays = computed(() => {
  const rows = overview.value?.barangays || []
  if (!isMdrrmo.value) return rows
  const freshnessOrder = { Overdue: 0, Current: 1, 'No report': 2 }
  return [...rows].sort((a, b) => {
    const rankDiff = barangayPriorityRank(a) - barangayPriorityRank(b)
    if (rankDiff !== 0) return rankDiff
    const freshnessDiff = (freshnessOrder[a.freshness] ?? 3) - (freshnessOrder[b.freshness] ?? 3)
    if (freshnessDiff !== 0) return freshnessDiff
    return a.barangay_name.localeCompare(b.barangay_name)
  })
})

const needsCorrectionReason = computed(() => {
  const confirmed = currentBarangayConfirmed.value
  if (!confirmed) return false
  const prevDeceased = confirmed.deceased?.value
  const prevMissing = confirmed.missing?.value
  const deceasedDecreased = (
    !unconfirmed.deceased
    && form.deceased !== ''
    && Number.isInteger(Number(form.deceased))
    && prevDeceased !== null
    && prevDeceased !== undefined
    && Number(form.deceased) < prevDeceased
  )
  const missingDecreased = (
    !unconfirmed.missing
    && form.missing !== ''
    && Number.isInteger(Number(form.missing))
    && prevMissing !== null
    && prevMissing !== undefined
    && Number(form.missing) < prevMissing
  )
  return deceasedDecreased || missingDecreased
})

const correctionHint = computed(() => {
  if (!needsCorrectionReason.value) {
    return 'Only required when decreasing a previously confirmed deceased or missing count.'
  }
  const confirmed = currentBarangayConfirmed.value
  return `Required: previous confirmed counts are Missing ${confirmed?.missing?.value ?? 'Not confirmed'}, Deaths ${confirmed?.deceased?.value ?? 'Not confirmed'}.`
})

const formattedAsOf = computed(() => updatedAt.value
  ? new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short' }).format(updatedAt.value)
  : 'not yet refreshed')

function formatCount(value) {
  return value === null || value === undefined ? 'Not confirmed' : new Intl.NumberFormat('en-PH').format(value)
}

function formatCountAge(entry) {
  if (!entry || entry.value === null || entry.value === undefined) return 'Not confirmed'
  const ageText = entry.age_minutes < 1 ? 'As of just now' : `As of ${entry.age_minutes}m ago`
  return entry.is_carried_forward ? `Carried forward · ${ageText}` : ageText
}

function flagLabel(flag) {
  return flagMeta[flag]?.label || flag
}

function flagTone(flag) {
  return flagMeta[flag]?.tone || 'neutral'
}

function freshnessLabel(row) {
  if (!row.latest_report) {
    if (row.freshness === 'Overdue') return `No report submitted · incident active for ${row.age_minutes} minutes`
    return `Waiting for first report · incident active for ${row.age_minutes} minutes`
  }
  const asOfFormatted = formatDateTime(row.latest_report.as_of)
  if (row.age_minutes < 1) return `As of just now · ${asOfFormatted}`
  return `As of ${row.age_minutes} minutes ago · ${asOfFormatted}`
}

function freshnessTone(freshness) {
  if (freshness === 'Current') return 'ok'
  if (freshness === 'Overdue') return 'danger'
  return 'neutral'
}

function formatDateTime(value) {
  return new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

function disasterLabel(disaster) {
  const barangay = barangays.value.find((item) => item.barangay_id === disaster.barangay)
  return `${disaster.name}${barangay ? ` · ${barangay.name}` : ' · Municipality-wide'}`
}

async function loadPage() {
  isLoading.value = true
  loadError.value = ''
  try {
    const [response, barangayResponse] = await Promise.all([
      evacuationCentersApi.listDisasters({ page_size: 200 }),
      listBarangays(),
    ])
    disasters.value = listResults(response).filter((item) => item.status === 'Ongoing')
    barangays.value = listResults(barangayResponse)
    if (!selectedDisasterId.value || !disasters.value.some((item) => item.disaster_id === selectedDisasterId.value)) {
      selectedDisasterId.value = disasters.value[0]?.disaster_id || ''
    }
    if (selectedDisasterId.value) await loadOverview()
    else overview.value = null
  } catch (error) {
    loadError.value = error?.response?.data?.detail || 'Situation reports could not be loaded. Try again.'
  } finally {
    isLoading.value = false
  }
}

async function loadOverview() {
  if (!selectedDisasterId.value) return
  isRefreshing.value = true
  loadError.value = ''
  try {
    const response = await situationReportsApi.getSituationReportOverview(selectedDisasterId.value)
    overview.value = response.data
    updatedAt.value = new Date()
  } catch (error) {
    loadError.value = error?.response?.data?.detail || 'The situation report overview could not be refreshed.'
  } finally {
    isRefreshing.value = false
  }
}

function clearHistoryCache() {
  openHistoryBarangayId.value = ''
  for (const key of Object.keys(historyByBarangay)) delete historyByBarangay[key]
  for (const key of Object.keys(historyLoading)) delete historyLoading[key]
  for (const key of Object.keys(historyError)) delete historyError[key]
}

async function loadHistory(barangayId) {
  if (!selectedDisasterId.value || !barangayId) return
  historyLoading[barangayId] = true
  historyError[barangayId] = ''
  try {
    const response = await situationReportsApi.listSituationReports({
      disaster: selectedDisasterId.value,
      barangay: barangayId,
      page_size: 200,
    })
    const entries = [...listResults(response)].sort((a, b) => {
      const asOfDiff = new Date(b.as_of).getTime() - new Date(a.as_of).getTime()
      if (asOfDiff !== 0) return asOfDiff
      return new Date(b.submitted_at).getTime() - new Date(a.submitted_at).getTime()
    })
    historyByBarangay[barangayId] = entries
  } catch (error) {
    historyError[barangayId] = extractApiError(error, 'Report history could not be loaded.')
  } finally {
    historyLoading[barangayId] = false
  }
}

async function toggleHistory(barangayId) {
  if (openHistoryBarangayId.value === barangayId) {
    openHistoryBarangayId.value = ''
    return
  }
  openHistoryBarangayId.value = barangayId
  await loadHistory(barangayId)
}

function changeDisaster(disasterId) {
  selectedDisasterId.value = disasterId
  overview.value = null
  clearHistoryCache()
  return loadOverview()
}

function resetForm() {
  form.as_of = ''
  form.correction_reason = ''
  for (const field of countFields) {
    form[field] = ''
    unconfirmed[field] = true
  }
  form.road_access = 'Unknown'
  form.water_status = 'Unknown'
  form.power_status = 'Unknown'
  form.communications_status = 'Unknown'
  form.urgent_needs = ''
  form.situation_summary = ''
}

function extractApiError(error, fallback) {
  const detail = error?.response?.data
  if (typeof detail === 'string') return detail
  if (detail?.detail) return detail.detail
  if (detail && typeof detail === 'object') {
    const messages = Object.values(detail).flat().filter(Boolean)
    if (messages.length) return messages.join(' ')
  }
  return fallback
}

async function submitReport() {
  for (const field of countFields) {
    if (unconfirmed[field]) continue
    if (form[field] === '' || form[field] === null || form[field] === undefined) {
      formError.value = 'Enter a whole number (0 or higher) for each confirmed count, or mark it as Not confirmed.'
      return
    }
    const numeric = Number(form[field])
    if (!Number.isInteger(numeric) || numeric < 0) {
      formError.value = 'All count fields must be non-negative whole numbers.'
      return
    }
  }

  const hasCount = countFields.some((field) => !unconfirmed[field])
  const hasCondition = [form.road_access, form.water_status, form.power_status, form.communications_status]
    .some((value) => value !== 'Unknown')
  const hasUpdateText = form.urgent_needs.trim() || form.situation_summary.trim()
  if (!hasCount && !hasCondition && !hasUpdateText) {
    formError.value = 'Add at least one confirmed count, condition, urgent need, or situation summary.'
    return
  }

  if (form.as_of) {
    const chosen = new Date(form.as_of)
    if (Number.isNaN(chosen.getTime())) {
      formError.value = 'Enter a valid report timestamp.'
      return
    }
    if (chosen.getTime() > Date.now()) {
      formError.value = 'Report time (as of) cannot be in the future.'
      return
    }
  }

  if (needsCorrectionReason.value && !form.correction_reason.trim()) {
    formError.value = 'Provide a correction reason when decreasing a previously confirmed deceased or missing count.'
    return
  }

  isSubmitting.value = true
  formError.value = ''
  successMessage.value = ''
  try {
    const payload = { disaster: selectedDisasterId.value }
    if (form.as_of) {
      payload.as_of = new Date(form.as_of).toISOString()
    }
    if (needsCorrectionReason.value && form.correction_reason.trim()) {
      payload.correction_reason = form.correction_reason.trim()
    }
    for (const field of countFields) {
      payload[field] = unconfirmed[field] ? null : Number(form[field])
    }
    payload.road_access = form.road_access
    payload.water_status = form.water_status
    payload.power_status = form.power_status
    payload.communications_status = form.communications_status
    payload.urgent_needs = form.urgent_needs.trim()
    payload.situation_summary = form.situation_summary.trim()

    await situationReportsApi.submitSituationReport(payload)
    resetForm()
    successMessage.value = 'Situation report submitted.'
    const openBarangay = openHistoryBarangayId.value
    await loadOverview()
    if (openBarangay) {
      await loadHistory(openBarangay)
    }
  } catch (error) {
    formError.value = extractApiError(error, 'The report could not be submitted. Check the information and try again.')
  } finally {
    isSubmitting.value = false
  }
}

function printSummary() {
  window.print()
}

onMounted(() => {
  loadPage()
  refreshTimer = window.setInterval(loadOverview, 60_000)
})

onBeforeUnmount(() => window.clearInterval(refreshTimer))
</script>

<style>
.print-only { display: none; }

@media print {
  @page { margin: 14mm; }
  html, body, #app { min-height: 0 !important; height: auto !important; overflow: visible !important; background: #fff !important; }
  .sa-app-shell { position: static !important; display: block !important; height: auto !important; overflow: visible !important; background: #fff !important; }
  .sa-app-shell > aside, .sa-app-shell > div > header { display: none !important; }
  .sa-app-shell > div, #staff-main { display: block !important; min-height: 0 !important; height: auto !important; overflow: visible !important; padding: 0 !important; }
  .print-hide { display: none !important; }
  .print-only { display: block !important; }
  .report-page { padding: 0 !important; }
  .report-page article, .report-page section { break-inside: avoid; box-shadow: none !important; }
  .report-page * { print-color-adjust: exact; -webkit-print-color-adjust: exact; }
}
</style>


