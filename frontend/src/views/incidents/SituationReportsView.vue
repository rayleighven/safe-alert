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
            Enter confirmed totals. Leave a count blank if it is unknown; enter 0 when none are confirmed. Use aggregate details only; do not include names or personal identifiers.
          </p>
        </div>

        <form class="space-y-5" @submit.prevent="submitReport">
          <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <AppInput v-model="form.affected_households" label="Affected households" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="form.people_affected" label="People affected" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="form.people_evacuated" label="People evacuated" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="form.injured" label="People injured" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="form.missing" label="People missing" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="form.deceased" label="Deaths confirmed" type="number" cast="number" min="0" step="1" />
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

        <div v-if="overview.barangays.length" class="space-y-3">
          <AppCard v-for="row in overview.barangays" :key="row.barangay_id" padding="md">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 class="text-base font-semibold text-ink">{{ row.barangay_name }}</h3>
                <p class="mt-1 text-sm text-ink-muted">{{ freshnessLabel(row) }}</p>
              </div>
              <AppBadge :tone="freshnessTone(row.freshness)" dot>{{ row.freshness }}</AppBadge>
            </div>

            <div v-if="row.latest_report" class="mt-4 border-t border-line pt-4">
              <p v-if="row.latest_report.situation_summary" class="whitespace-pre-line text-sm leading-relaxed text-ink-secondary">
                {{ row.latest_report.situation_summary }}
              </p>
              <div class="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
                <div v-for="item in totalCards" :key="item.key" class="rounded-md bg-sunken px-3 py-2">
                  <p class="text-xs font-medium text-ink-muted">{{ item.label }}</p>
                  <p class="mt-0.5 font-semibold tabular-nums text-ink">{{ formatCount(row.latest_report[item.key]) }}</p>
                </div>
              </div>
              <div class="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 xl:grid-cols-4">
                <p><span class="text-ink-muted">Roads:</span> <strong class="font-semibold text-ink">{{ row.latest_report.road_access }}</strong></p>
                <p><span class="text-ink-muted">Water:</span> <strong class="font-semibold text-ink">{{ row.latest_report.water_status }}</strong></p>
                <p><span class="text-ink-muted">Power:</span> <strong class="font-semibold text-ink">{{ row.latest_report.power_status }}</strong></p>
                <p><span class="text-ink-muted">Communications:</span> <strong class="font-semibold text-ink">{{ row.latest_report.communications_status }}</strong></p>
              </div>
              <p v-if="row.latest_report.urgent_needs" class="mt-3 rounded-md border border-ochre-line bg-ochre-soft px-3.5 py-3 text-sm leading-relaxed text-ink">
                <strong class="font-semibold">Urgent needs:</strong> {{ row.latest_report.urgent_needs }}
              </p>
              <p class="mt-3 text-xs text-ink-faint">Submitted by {{ row.latest_report.submitted_by_name }}</p>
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
let refreshTimer

const roadOptions = ['Unknown', 'Passable', 'Restricted', 'Blocked']
const utilityOptions = ['Unknown', 'Available', 'Disrupted']
const countFields = ['affected_households', 'people_affected', 'people_evacuated', 'injured', 'missing', 'deceased']
const totalCards = [
  { key: 'affected_households', label: 'Affected households' },
  { key: 'people_affected', label: 'People affected' },
  { key: 'people_evacuated', label: 'Evacuated' },
  { key: 'injured', label: 'Injured' },
  { key: 'missing', label: 'Missing' },
  { key: 'deceased', label: 'Deaths' },
]

const form = reactive({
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

const formattedAsOf = computed(() => updatedAt.value
  ? new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short' }).format(updatedAt.value)
  : 'not yet refreshed')

function formatCount(value) {
  return value === null || value === undefined ? '—' : new Intl.NumberFormat('en-PH').format(value)
}

function freshnessLabel(row) {
  if (!row.latest_report) {
    if (row.freshness === 'Overdue') return `No report submitted · incident active for ${row.age_minutes} minutes`
    return `Waiting for first report · incident active for ${row.age_minutes} minutes`
  }
  if (row.age_minutes < 1) return 'Updated just now'
  return `Updated ${row.age_minutes} minutes ago · ${formatDateTime(row.latest_report.submitted_at)}`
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

function changeDisaster(disasterId) {
  selectedDisasterId.value = disasterId
  overview.value = null
  return loadOverview()
}

function resetForm() {
  for (const field of countFields) form[field] = ''
  form.road_access = 'Unknown'
  form.water_status = 'Unknown'
  form.power_status = 'Unknown'
  form.communications_status = 'Unknown'
  form.urgent_needs = ''
  form.situation_summary = ''
}

async function submitReport() {
  const hasCount = countFields.some((field) => form[field] !== '')
  const hasCondition = [form.road_access, form.water_status, form.power_status, form.communications_status]
    .some((value) => value !== 'Unknown')
  const hasUpdateText = form.urgent_needs.trim() || form.situation_summary.trim()
  if (!hasCount && !hasCondition && !hasUpdateText) {
    formError.value = 'Add at least one confirmed count, condition, urgent need, or situation summary.'
    return
  }

  isSubmitting.value = true
  formError.value = ''
  successMessage.value = ''
  try {
    const payload = { disaster: selectedDisasterId.value }
    for (const field of countFields) {
      payload[field] = form[field] === '' ? null : form[field]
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
    await loadOverview()
  } catch (error) {
    const detail = error?.response?.data
    formError.value = typeof detail === 'string'
      ? detail
      : detail?.detail || 'The report could not be submitted. Check the information and try again.'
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

\n