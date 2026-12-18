<template>
  <div class="space-y-6 pb-6">
    <AppPageHeader
      title="Disaster management"
      description="Declare incidents and keep a permanent history of their impacts."
      :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Disaster management' }]"
    >
      <template #actions>
        <AppButton v-if="permissions.canDeclareDisasters" @click="openCreate">Declare disaster</AppButton>
      </template>
    </AppPageHeader>

    <AppAlert v-if="errorMessage" tone="danger" role="alert">{{ errorMessage }}</AppAlert>
    <AppAlert v-if="successMessage" tone="ok" role="status">{{ successMessage }}</AppAlert>

    <div class="grid gap-3 sm:grid-cols-3">
      <AppCard padding="sm"><p class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Ongoing</p><p class="mt-2 text-2xl font-bold tabular-nums text-ink">{{ ongoingDisasters.length }}</p></AppCard>
      <AppCard padding="sm"><p class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Resolved</p><p class="mt-2 text-2xl font-bold tabular-nums text-ink">{{ resolvedDisasters.length }}</p></AppCard>
      <AppCard padding="sm"><p class="text-xs font-semibold uppercase tracking-wide text-ink-muted">Impact logs</p><p class="mt-2 text-2xl font-bold tabular-nums text-ink">{{ impactLogCount }}</p></AppCard>
    </div>

    <div class="flex flex-wrap gap-2" role="tablist" aria-label="Disaster records">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        role="tab"
        :aria-selected="activeTab === tab.key"
        :class="activeTab === tab.key ? 'border-navy bg-navy text-white' : 'border-line-strong text-ink-secondary hover:bg-sunken'"
        class="min-h-tap rounded-md border px-4 py-2 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
        @click="activeTab = tab.key"
      >{{ tab.label }}</button>
    </div>

    <div v-if="isLoading" class="space-y-3" role="status" aria-label="Loading disasters">
      <AppSkeleton v-for="index in 3" :key="index" height="6rem" />
    </div>

    <AppEmptyState
      v-else-if="displayedDisasters.length === 0"
      :title="activeTab === 'ongoing' ? 'No ongoing disasters' : 'No resolved disasters yet'"
      :description="activeTab === 'ongoing'
        ? 'Ongoing incidents are listed here and become available for evacuation check-ins and situation reports.'
        : 'Resolved disaster records and their damage logs will be kept here for future reference.'"
    />

    <div v-else class="space-y-3">
      <AppCard v-for="disaster in displayedDisasters" :key="disaster.disaster_id" padding="md">
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="text-base font-semibold text-ink">{{ disaster.name }}</h2>
              <AppBadge :tone="disaster.status === 'Ongoing' ? 'danger' : 'neutral'" dot>{{ disaster.status }}</AppBadge>
              <AppBadge v-if="disaster.impact_finalized_at || disaster.has_impact_log" tone="ok">Impact logged</AppBadge>
              <AppBadge v-else-if="disaster.status === 'Resolved'" tone="ochre">Impact pending</AppBadge>
            </div>
            <p class="mt-1 text-sm text-ink-muted">
              {{ disaster.type }} · {{ barangayName(disaster.barangay) }} · Declared {{ formatDate(disaster.declared_at) }}
            </p>
            <p v-if="disaster.resolved_at" class="mt-1 text-xs text-ink-faint">Resolved {{ formatDate(disaster.resolved_at) }}</p>
            <p v-if="disaster.status === 'Resolved' && disaster.impact_finalized_at" class="mt-1 text-xs text-ink-muted">
              Finalized by {{ disaster.impact_finalized_by_name }} on {{ formatDate(disaster.impact_finalized_at) }}
            </p>
            <p v-if="!canManageDisasterRecord(disaster)" class="mt-2 text-xs font-medium text-ink-muted">
              Municipality-wide incidents are managed by the MDRRMO Officer.
            </p>
          </div>

          <div class="flex shrink-0 flex-wrap gap-2">
            <AppButton
              v-if="disaster.status === 'Ongoing' && canResolveDisaster(disaster)"
              size="sm"
              variant="secondary"
              :loading="busyId === disaster.disaster_id"
              :disabled="busyId !== null"
              @click="openResolve(disaster)"
            >Resolve</AppButton>
            <AppButton
              v-if="disaster.status === 'Resolved' && permissions.canReopenDisasters"
              size="sm"
              variant="secondary"
              :loading="busyId === disaster.disaster_id"
              :disabled="busyId !== null"
              @click="openReopen(disaster)"
            >Reopen</AppButton>
            <AppButton
              v-if="disaster.status === 'Resolved'"
              size="sm"
              variant="secondary"
              :disabled="isImpactLoading"
              @click="openImpact(disaster)"
            >{{ impactButtonLabel(disaster) }}</AppButton>
          </div>
        </div>
      </AppCard>
    </div>

    <AppModal
      v-if="isCreateOpen"
      title="Declare a disaster"
      :description="permissions.isMDRRMO ? 'The new record will be municipality-wide and marked as ongoing.' : 'The new record will be assigned to your barangay and marked as ongoing.'"
      size="md"
      @close="closeCreate"
    >
      <form class="space-y-4" @submit.prevent="createDisaster">
        <AppInput v-model="createForm.name" label="Disaster name" required maxlength="255" placeholder="For example, Tropical Storm…" />
        <AppSelect v-model="createForm.type" label="Disaster type" required>
          <option v-for="type in disasterTypes" :key="type" :value="type">{{ type }}</option>
        </AppSelect>
        <AppInput
          v-model="createForm.report_interval_minutes"
          label="Situation report interval (minutes)"
          type="number"
          cast="number"
          min="1"
          step="1"
          hint="Barangay situation reports are marked overdue after this interval (default 60 minutes)."
        />
        <AppAlert v-if="createError" tone="danger" role="alert">{{ createError }}</AppAlert>
        <div class="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
          <AppButton type="button" variant="secondary" :disabled="isSaving" @click="closeCreate">Cancel</AppButton>
          <AppButton type="submit" :loading="isSaving">Declare disaster</AppButton>
        </div>
      </form>
    </AppModal>

    <AppModal
      v-if="impactModalOpen"
      :title="`Damage log · ${selectedDisaster?.name || 'Disaster'}`"
      :description="isImpactEditable
        ? 'Record confirmed final impacts for future planning and reference. Leave unknown counts blank; use 0 when none are confirmed. Do not enter names or personal identifiers.'
        : 'Full details of this resolved disaster record and the damage log submitted for it.'"
      size="lg"
      @close="closeImpact"
    >
      <div v-if="isImpactLoading" class="space-y-3" role="status" aria-label="Loading damage log">
        <AppSkeleton height="3rem" />
        <AppSkeleton height="8rem" />
      </div>

      <div v-else class="space-y-5">
        <AppAlert v-if="impactError" tone="danger" role="alert">{{ impactError }}</AppAlert>

        <template v-else>
          <dl class="grid gap-x-6 gap-y-4 rounded-md border border-line bg-sunken p-4 sm:grid-cols-2 xl:grid-cols-3">
            <div v-for="detail in disasterDetails" :key="detail.label">
              <dt class="text-xs font-semibold uppercase tracking-wide text-ink-muted">{{ detail.label }}</dt>
              <dd class="mt-1 text-sm font-medium text-ink">{{ detail.value }}</dd>
            </div>
          </dl>

          <AppAlert v-if="impactMissing && !isImpactEditable" tone="neutral" role="status">
            No damage log has been recorded for this disaster yet. The MDRRMO Officer or this barangay's
            Secretary/Chairperson can record one.
          </AppAlert>

          <template v-else>
            <AppAlert v-if="impactPrefilled && !impactRecord" tone="info" role="status">
              Prefilled from the latest confirmed barangay situation reports. Unconfirmed counts remain blank. Review and save to finalize.
            </AppAlert>
            <p v-if="impactRecord" class="text-xs text-ink-faint">
              <template v-if="impactRecord.finalized_at">
                Finalized by {{ impactRecord.finalized_by_name }} on {{ formatDate(impactRecord.finalized_at) }} ·
              </template>
              Last logged {{ formatDate(impactRecord.logged_at) }} by {{ impactRecord.logged_by_name }}.
            </p>

            <!-- Read-only: barangay staff accounts see every logged figure
                 without being able to change a log they cannot write. -->
            <div v-if="!isImpactEditable" class="space-y-5">
              <section aria-labelledby="people-impact-readonly-heading">
                <h3 id="people-impact-readonly-heading" class="mb-3 text-sm font-semibold text-ink">People and households</h3>
                <dl class="grid gap-x-4 gap-y-3 sm:grid-cols-2 xl:grid-cols-3">
                  <div v-for="field in peopleImpactFields" :key="field.key">
                    <dt class="text-xs font-semibold uppercase tracking-wide text-ink-muted">{{ field.label }}</dt>
                    <dd class="mt-1 text-sm font-medium tabular-nums text-ink">{{ displayCount(impactRecord?.[field.key]) }}</dd>
                  </div>
                </dl>
              </section>

              <section aria-labelledby="property-impact-readonly-heading">
                <h3 id="property-impact-readonly-heading" class="mb-3 text-sm font-semibold text-ink">Property and economic impact</h3>
                <dl class="grid gap-x-4 gap-y-3 sm:grid-cols-2">
                  <div v-for="field in propertyImpactFields" :key="field.key">
                    <dt class="text-xs font-semibold uppercase tracking-wide text-ink-muted">{{ field.label }}</dt>
                    <dd class="mt-1 text-sm font-medium tabular-nums text-ink">{{ displayCount(impactRecord?.[field.key]) }}</dd>
                  </div>
                </dl>
                <div class="mt-4 space-y-4">
                  <div v-for="field in damageNoteFields" :key="field.key">
                    <p class="text-xs font-semibold uppercase tracking-wide text-ink-muted">{{ field.label }}</p>
                    <p class="mt-1 whitespace-pre-line text-sm leading-relaxed text-ink">{{ displayText(impactRecord?.[field.key]) }}</p>
                  </div>
                </div>
              </section>
            </div>

            <form v-else class="space-y-5" @submit.prevent="saveImpact">
              <section aria-labelledby="people-impact-heading">
                <h3 id="people-impact-heading" class="mb-3 text-sm font-semibold text-ink">People and households</h3>
                <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                  <AppInput
                    v-for="field in peopleImpactFields"
                    :key="field.key"
                    v-model="impactForm[field.key]"
                    :label="field.label"
                    type="number"
                    cast="number"
                    min="0"
                    :step="field.step"
                  />
                </div>
              </section>

              <section aria-labelledby="property-impact-heading">
                <h3 id="property-impact-heading" class="mb-3 text-sm font-semibold text-ink">Property and economic impact</h3>
                <div class="grid gap-4 sm:grid-cols-2">
                  <AppInput
                    v-for="field in propertyImpactFields"
                    :key="field.key"
                    v-model="impactForm[field.key]"
                    :label="field.label"
                    type="number"
                    cast="number"
                    min="0"
                    :step="field.step"
                  />
                </div>
                <div class="mt-4 space-y-4">
                  <AppTextarea
                    v-for="field in damageNoteFields"
                    :key="field.key"
                    v-model="impactForm[field.key]"
                    :label="field.label"
                    :rows="3"
                    :placeholder="field.placeholder"
                  />
                </div>
              </section>

              <div class="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
                <AppButton type="button" variant="secondary" :disabled="isImpactSaving" @click="closeImpact">Close</AppButton>
                <AppButton type="submit" :loading="isImpactSaving">Save damage log</AppButton>
              </div>
            </form>
          </template>
        </template>

        <div v-if="!isImpactEditable || impactError" class="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
          <AppButton type="button" variant="secondary" @click="closeImpact">Close</AppButton>
        </div>
      </div>
    </AppModal>
    <AppModal
      v-if="resolveModalOpen"
      :title="`Resolve disaster · ${resolveTarget?.name || 'Disaster'}`"
      description="Once resolved, this incident will no longer accept new evacuation check-ins or situation reports."
      size="md"
      @close="closeResolve"
    >
      <form class="space-y-4" @submit.prevent="submitResolve">
        <AppAlert v-if="resolveWarnings.open_checkins_count > 0 || resolveWarnings.barangays_with_urgent_needs.length" tone="ochre" role="alert">
          <div class="space-y-2 text-sm">
            <p class="font-semibold">Confirmation required before resolving:</p>
            <ul class="list-disc space-y-1 pl-5">
              <li v-if="resolveWarnings.open_checkins_count > 0">
                <strong>Open check-ins:</strong> {{ resolveWarnings.open_checkins_count }} household(s) are still checked in for this disaster (requires confirmation and a resolution note).
              </li>
              <li v-if="resolveWarnings.barangays_with_urgent_needs.length">
                <strong>Barangays with urgent needs:</strong> {{ resolveWarnings.barangays_with_urgent_needs.join(', ') }}
              </li>
            </ul>
          </div>
        </AppAlert>

        <label v-if="resolveWarnings.open_checkins_count > 0" class="flex items-start gap-2.5 text-sm text-ink cursor-pointer">
          <input
            v-model="resolveForm.confirm_open_checkins"
            type="checkbox"
            class="mt-1 h-4 w-4 rounded border-line text-navy focus:ring-navy"
          />
          <span>I confirm resolving this disaster despite {{ resolveWarnings.open_checkins_count }} open household check-in(s).</span>
        </label>

        <label v-if="resolveWarnings.barangays_with_urgent_needs.length" class="flex items-start gap-2.5 text-sm text-ink cursor-pointer">
          <input
            v-model="resolveForm.confirm_urgent_needs"
            type="checkbox"
            class="mt-1 h-4 w-4 rounded border-line text-navy focus:ring-navy"
          />
          <span>I confirm resolving this disaster even though urgent needs remain listed ({{ resolveWarnings.barangays_with_urgent_needs.join(', ') }}).</span>
        </label>

        <AppTextarea
          v-model="resolveForm.resolution_note"
          label="Resolution note"
          :rows="3"
          :required="resolveWarnings.open_checkins_count > 0"
          :placeholder="resolveWarnings.open_checkins_count > 0
            ? 'Required when open check-ins exist: explain why the disaster is being closed.'
            : 'Optional summary or closing remarks.'"
        />

        <AppAlert v-if="resolveError" tone="danger" role="alert">{{ resolveError }}</AppAlert>

        <div class="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
          <AppButton type="button" variant="secondary" :disabled="busyId !== null" @click="closeResolve">Cancel</AppButton>
          <AppButton type="submit" :loading="busyId !== null">Confirm resolve</AppButton>
        </div>
      </form>
    </AppModal>

    <AppModal
      v-if="reopenModalOpen"
      :title="`Reopen disaster · ${reopenTarget?.name || 'Disaster'}`"
      description="Reopening returns this disaster to Ongoing status so reporting and check-ins can resume."
      size="md"
      @close="closeReopen"
    >
      <form class="space-y-4" @submit.prevent="submitReopen">
        <AppTextarea
          v-model="reopenReason"
          label="Reason for reopening"
          :rows="3"
          required
          placeholder="Explain why this resolved disaster needs to be reopened."
        />
        <AppAlert v-if="reopenError" tone="danger" role="alert">{{ reopenError }}</AppAlert>
        <div class="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
          <AppButton type="button" variant="secondary" :disabled="busyId !== null" @click="closeReopen">Cancel</AppButton>
          <AppButton type="submit" :loading="busyId !== null">Confirm reopen</AppButton>
        </div>
      </form>
    </AppModal>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import * as evacuationCentersApi from '@/services/evacuationCentersApi'
import { listResults } from '@/services/api'
import { listBarangays } from '@/services/coreApi'
import { getPermissions } from '@/services/permissions'
import { useAuthStore } from '@/stores/auth'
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
import AppModal from '@/components/ui/AppModal.vue'

const tabs = [
  { key: 'ongoing', label: 'Ongoing' },
  { key: 'history', label: 'Resolved history' },
]
const authStore = useAuthStore()
const permissions = computed(() => getPermissions(authStore.user))
const disasterTypes = ['Flood', 'Storm Surge', 'Landslide', 'Earthquake', 'Fire', 'Other']
// Field definitions drive both the editable form and the read-only detail view,
// so a barangay staff account reading a log always sees the same labels.
const peopleImpactFields = [
  { key: 'affected_households', label: 'Affected households', step: '1' },
  { key: 'people_affected', label: 'People affected', step: '1' },
  { key: 'people_evacuated', label: 'People evacuated', step: '1' },
  { key: 'injured', label: 'People injured', step: '1' },
  { key: 'missing', label: 'People missing', step: '1' },
  { key: 'deceased', label: 'Deaths confirmed', step: '1' },
]
const propertyImpactFields = [
  { key: 'houses_damaged', label: 'Houses damaged', step: '1' },
  { key: 'houses_destroyed', label: 'Houses destroyed', step: '1' },
  { key: 'estimated_damage_cost', label: 'Estimated damage cost (PHP)', step: '0.01' },
]
const damageNoteFields = [
  {
    key: 'infrastructure_damage',
    label: 'Infrastructure damage',
    placeholder: 'Roads, bridges, public buildings, utilities, and other infrastructure.',
  },
  {
    key: 'agriculture_damage',
    label: 'Agriculture and livelihood damage',
    placeholder: 'Crops, livestock, fisheries, and livelihood impacts.',
  },
  {
    key: 'other_damage',
    label: 'Other damage and notes',
    placeholder: 'Additional confirmed impacts or context for future reference.',
  },
]
const countFieldKeys = [
  ...peopleImpactFields.map((field) => field.key),
  ...propertyImpactFields.map((field) => field.key),
].filter((key) => key !== 'estimated_damage_cost')
const blankImpact = () => ({
  affected_households: '', people_affected: '', people_evacuated: '',
  injured: '', missing: '', deceased: '', houses_damaged: '',
  houses_destroyed: '', estimated_damage_cost: '', infrastructure_damage: '',
  agriculture_damage: '', other_damage: '',
})

const activeTab = ref('ongoing')
const disasters = ref([])
const barangays = ref([])
const isLoading = ref(true)
const isSaving = ref(false)
const busyId = ref(null)
const isImpactLoading = ref(false)
const isImpactSaving = ref(false)
const isCreateOpen = ref(false)
const impactModalOpen = ref(false)
const impactPrefilled = ref(false)
const resolveModalOpen = ref(false)
const resolveTarget = ref(null)
const resolveError = ref('')
const resolveForm = reactive({
  resolution_note: '',
  confirm_open_checkins: false,
  confirm_urgent_needs: false,
})
const resolveWarnings = reactive({
  open_checkins_count: 0,
  barangays_with_urgent_needs: [],
})
const reopenModalOpen = ref(false)
const reopenTarget = ref(null)
const reopenReason = ref('')
const reopenError = ref('')
const errorMessage = ref('')
const successMessage = ref('')
const createError = ref('')
const impactError = ref('')
const impactMissing = ref(false)
const createForm = reactive({ name: '', type: 'Flood', report_interval_minutes: 60 })
const impactForm = reactive(blankImpact())
const selectedDisaster = ref(null)
const impactRecord = ref(null)
const ongoingDisasters = computed(() => disasters.value.filter((item) => item.status === 'Ongoing'))
const resolvedDisasters = computed(() => disasters.value.filter((item) => item.status === 'Resolved'))
const impactLogCount = computed(() => resolvedDisasters.value.filter((item) => item.has_impact_log).length)
const displayedDisasters = computed(() => activeTab.value === 'ongoing' ? ongoingDisasters.value : resolvedDisasters.value)

/**
 * Only the MDRRMO Officer and the barangay Secretary/Chairperson may write a
 * damage log, and only inside their own scope — every other barangay staff
 * account reads the same record without the save action.
 */
function canEditImpactLog(disaster) {
  if (!disaster) return false
  if (permissions.value.isMDRRMO) return true
  return permissions.value.canLogDisasterImpact && Boolean(disaster.barangay)
}

const isImpactEditable = computed(() => canEditImpactLog(selectedDisaster.value))

const disasterDetails = computed(() => {
  const disaster = selectedDisaster.value
  if (!disaster) return []
  return [
    { label: 'Status', value: disaster.status || '—' },
    { label: 'Disaster type', value: disaster.type || '—' },
    { label: 'Area', value: barangayName(disaster.barangay) },
    { label: 'Declared', value: formatDate(disaster.declared_at) },
    { label: 'Resolved', value: formatDate(disaster.resolved_at) },
    { label: 'Damage log', value: impactRecord.value ? 'Logged' : 'Not logged yet' },
  ]
})

function impactButtonLabel(disaster) {
  if (canEditImpactLog(disaster)) {
    return disaster.has_impact_log ? 'View / edit damage log' : 'Log disaster damage'
  }
  return 'View damage log'
}

function displayCount(value) {
  if (value === null || value === undefined || value === '') return '—'
  return Number(value).toLocaleString('en-PH')
}

function displayText(value) {
  const text = (value || '').trim()
  return text || '—'
}

function barangayName(barangayId) {
  return barangays.value.find((item) => item.barangay_id === barangayId)?.name || 'Municipality-wide'
}

function canManageDisasterRecord(disaster) {
  return permissions.value.isMDRRMO || Boolean(disaster.barangay)
}

/** Resolving mirrors the API: MDRRMO, Secretary and Chairperson only. */
function canResolveDisaster(disaster) {
  if (permissions.value.isMDRRMO) return true
  return permissions.value.canResolveDisasters && Boolean(disaster.barangay)
}

function formatDate(value) {
  return value ? new Intl.DateTimeFormat('en-PH', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : '—'
}

async function loadDisasters() {
  isLoading.value = true
  errorMessage.value = ''
  try {
    const [disasterResponse, barangayResponse] = await Promise.all([
      evacuationCentersApi.listDisasters({ page_size: 200 }),
      listBarangays(),
    ])
    disasters.value = listResults(disasterResponse)
    barangays.value = listResults(barangayResponse)
  } catch {
    errorMessage.value = 'Unable to load disaster records. Please try again.'
  } finally {
    isLoading.value = false
  }
}

function openCreate() {
  createError.value = ''
  isCreateOpen.value = true
}

function closeCreate() {
  if (isSaving.value) return
  isCreateOpen.value = false
  createForm.name = ''
  createForm.type = 'Flood'
  createForm.report_interval_minutes = 60
}

async function createDisaster() {
  if (!createForm.name.trim()) {
    createError.value = 'Enter a name for the disaster.'
    return
  }
  const interval = createForm.report_interval_minutes === '' ? 60 : Number(createForm.report_interval_minutes)
  if (!Number.isInteger(interval) || interval < 1) {
    createError.value = 'Report interval must be a whole number of at least 1 minute.'
    return
  }
  isSaving.value = true
  createError.value = ''
  try {
    const response = await evacuationCentersApi.declareDisaster({
      name: createForm.name.trim(),
      type: createForm.type,
      report_interval_minutes: interval,
    })
    disasters.value = [response.data, ...disasters.value]
    isCreateOpen.value = false
    createForm.name = ''
    createForm.type = 'Flood'
    createForm.report_interval_minutes = 60
    successMessage.value = 'Disaster declared.'
  } catch (error) {
    createError.value = Object.values(error?.response?.data || {}).flat().join(' ') || 'The disaster could not be declared.'
  } finally {
    isSaving.value = false
  }
}

function openResolve(disaster) {
  resolveTarget.value = disaster
  resolveError.value = ''
  resolveForm.resolution_note = ''
  resolveForm.confirm_open_checkins = false
  resolveForm.confirm_urgent_needs = false
  resolveWarnings.open_checkins_count = 0
  resolveWarnings.barangays_with_urgent_needs = []
  resolveModalOpen.value = true
}

function closeResolve() {
  if (busyId.value !== null) return
  resolveModalOpen.value = false
  resolveTarget.value = null
  resolveError.value = ''
}

async function submitResolve() {
  if (!resolveTarget.value) return
  if (resolveWarnings.open_checkins_count > 0 && (!resolveForm.confirm_open_checkins || !resolveForm.resolution_note.trim())) {
    resolveError.value = 'Confirm open check-ins and provide a resolution note to proceed.'
    return
  }
  if (resolveWarnings.barangays_with_urgent_needs.length && !resolveForm.confirm_urgent_needs) {
    resolveError.value = 'Confirm urgent needs before resolving this disaster.'
    return
  }

  const target = resolveTarget.value
  busyId.value = target.disaster_id
  resolveError.value = ''
  errorMessage.value = ''
  try {
    const payload = {
      resolution_note: resolveForm.resolution_note.trim(),
      confirm_open_checkins: resolveForm.confirm_open_checkins,
      confirm_urgent_needs: resolveForm.confirm_urgent_needs,
    }
    const response = await evacuationCentersApi.resolveDisaster(target.disaster_id, payload)
    disasters.value = disasters.value.map((item) => item.disaster_id === target.disaster_id ? response.data : item)
    resolveModalOpen.value = false
    resolveTarget.value = null
    successMessage.value = 'Disaster resolved and retained in history.'
  } catch (error) {
    const data = error?.response?.data
    if (data?.requires_confirmation) {
      resolveWarnings.open_checkins_count = data.open_checkins_count || 0
      resolveWarnings.barangays_with_urgent_needs = data.barangays_with_urgent_needs || []
      resolveError.value = data.detail || 'Confirmation is required before resolving.'
    } else {
      resolveError.value = getRequestError(error, 'The disaster could not be resolved. Please try again.')
    }
  } finally {
    busyId.value = null
  }
}

function openReopen(disaster) {
  reopenTarget.value = disaster
  reopenReason.value = ''
  reopenError.value = ''
  reopenModalOpen.value = true
}

function closeReopen() {
  if (busyId.value !== null) return
  reopenModalOpen.value = false
  reopenTarget.value = null
  reopenReason.value = ''
  reopenError.value = ''
}

async function submitReopen() {
  if (!reopenTarget.value) return
  const reason = reopenReason.value.trim()
  if (!reason) {
    reopenError.value = 'Provide a reason for reopening this disaster.'
    return
  }
  const target = reopenTarget.value
  busyId.value = target.disaster_id
  reopenError.value = ''
  errorMessage.value = ''
  try {
    const response = await evacuationCentersApi.reopenDisaster(target.disaster_id, { reason })
    disasters.value = disasters.value.map((item) => item.disaster_id === target.disaster_id ? response.data : item)
    reopenModalOpen.value = false
    reopenTarget.value = null
    reopenReason.value = ''
    successMessage.value = 'Disaster reopened and returned to ongoing incidents.'
  } catch (error) {
    reopenError.value = getRequestError(error, 'The disaster could not be reopened. Please try again.')
  } finally {
    busyId.value = null
  }
}

function getRequestError(error, fallback) {
  const data = error?.response?.data
  if (typeof data === 'string') return data
  if (data?.detail) return data.detail
  const messages = data && typeof data === 'object' ? Object.values(data).flat() : []
  return messages.length ? messages.join(' ') : fallback
}

async function openImpact(disaster) {
  selectedDisaster.value = disaster
  impactRecord.value = null
  impactError.value = ''
  impactMissing.value = false
  impactPrefilled.value = false
  Object.assign(impactForm, blankImpact())
  impactModalOpen.value = true
  isImpactLoading.value = true
  try {
    const response = await evacuationCentersApi.getDisasterImpact(disaster.disaster_id)
    impactRecord.value = response.data
    for (const field of [...countFieldKeys, 'estimated_damage_cost']) {
      impactForm[field] = response.data[field] ?? ''
    }
    for (const field of damageNoteFields) {
      impactForm[field.key] = response.data[field.key] || ''
    }
  } catch (error) {
    if (error?.response?.status === 404) {
      if (canEditImpactLog(disaster)) {
        try {
          const prefillResponse = await evacuationCentersApi.getDisasterImpactPrefill(disaster.disaster_id)
          const prefill = prefillResponse.data || {}
          for (const field of ['affected_households', 'people_affected', 'people_evacuated', 'injured', 'missing', 'deceased']) {
            impactForm[field] = prefill[field] ?? ''
          }
          impactPrefilled.value = true
        } catch {
          // Leave form blank if prefill could not be retrieved.
        }
      } else {
        impactMissing.value = true
      }
    } else {
      impactError.value = 'Unable to load the damage log. Please try again.'
    }
  } finally {
    isImpactLoading.value = false
  }
}

function closeImpact() {
  if (isImpactSaving.value) return
  impactModalOpen.value = false
  selectedDisaster.value = null
  impactRecord.value = null
  impactMissing.value = false
  impactPrefilled.value = false
  impactError.value = ''
}

async function saveImpact() {
  const hasCount = countFieldKeys.some((field) => impactForm[field] !== '')
  const hasCost = impactForm.estimated_damage_cost !== ''
  const hasNotes = damageNoteFields.some((field) => impactForm[field.key].trim())
  if (!hasCount && !hasCost && !hasNotes) {
    impactError.value = 'Enter at least one confirmed count, estimated cost, or damage note.'
    return
  }

  isImpactSaving.value = true
  impactError.value = ''
  try {
    const payload = {}
    for (const field of countFieldKeys) payload[field] = impactForm[field] === '' ? null : impactForm[field]
    payload.estimated_damage_cost = impactForm.estimated_damage_cost === '' ? null : impactForm.estimated_damage_cost
    for (const field of damageNoteFields) {
      payload[field.key] = impactForm[field.key].trim()
    }
    const response = await evacuationCentersApi.saveDisasterImpact(selectedDisaster.value.disaster_id, payload)
    impactRecord.value = response.data
    disasters.value = disasters.value.map((item) => item.disaster_id === selectedDisaster.value.disaster_id
      ? {
          ...item,
          has_impact_log: true,
          impact_finalized_by_name: response.data.finalized_by_name || item.impact_finalized_by_name,
          impact_finalized_at: response.data.finalized_at || item.impact_finalized_at,
        }
      : item)
    successMessage.value = 'Disaster damage log saved.'
    impactModalOpen.value = false
    selectedDisaster.value = null
    impactRecord.value = null
    impactPrefilled.value = false
  } catch (error) {
    impactError.value = getRequestError(error, 'The damage log could not be saved. Please try again.')
  } finally {
    isImpactSaving.value = false
  }
}

onMounted(loadDisasters)
</script>
