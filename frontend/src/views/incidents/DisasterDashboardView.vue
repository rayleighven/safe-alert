<template>
  <div class="space-y-6 pb-6">
    <AppPageHeader
      title="Disaster management"
      description="Declare incidents and keep a permanent history of their impacts."
      :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Disaster management' }]"
    >
      <template #actions>
        <AppButton @click="openCreate">Declare disaster</AppButton>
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
      :description="activeTab === 'ongoing' ? 'Declare a disaster when an incident begins. It will become available for evacuation check-ins and situation reports.' : 'Resolved disaster records and their damage logs will be kept here for future reference.'"
    />

    <div v-else class="space-y-3">
      <AppCard v-for="disaster in displayedDisasters" :key="disaster.disaster_id" padding="md">
        <div class="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="text-base font-semibold text-ink">{{ disaster.name }}</h2>
              <AppBadge :tone="disaster.status === 'Ongoing' ? 'danger' : 'neutral'" dot>{{ disaster.status }}</AppBadge>
              <AppBadge v-if="disaster.has_impact_log" tone="ok">Impact logged</AppBadge>
            </div>
            <p class="mt-1 text-sm text-ink-muted">
              {{ disaster.type }} · {{ barangayName(disaster.barangay) }} · Declared {{ formatDate(disaster.declared_at) }}
            </p>
            <p v-if="disaster.resolved_at" class="mt-1 text-xs text-ink-faint">Resolved {{ formatDate(disaster.resolved_at) }}</p>
            <p v-if="!canManageDisasterRecord(disaster)" class="mt-2 text-xs font-medium text-ink-muted">
              Municipality-wide incidents are managed by the MDRRMO Officer.
            </p>
          </div>

          <div class="flex shrink-0 flex-wrap gap-2">
            <AppButton
              v-if="disaster.status === 'Ongoing' && canManageDisasterRecord(disaster)"
              size="sm"
              variant="secondary"
              :loading="busyId === disaster.disaster_id"
              :disabled="busyId !== null"
              @click="resolveDisaster(disaster)"
            >Resolve</AppButton>
            <AppButton
              v-else-if="disaster.status === 'Resolved' && canManageDisasterRecord(disaster)"
              size="sm"
              variant="secondary"
              :disabled="isImpactLoading"
              @click="openImpact(disaster)"
            >{{ disaster.has_impact_log ? 'View / edit damage log' : 'Log disaster damage' }}</AppButton>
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
      description="Record confirmed final impacts for future planning and reference. Leave unknown counts blank; use 0 when none are confirmed. Do not enter names or personal identifiers."
      size="lg"
      @close="closeImpact"
    >
      <div v-if="isImpactLoading" class="space-y-3" role="status" aria-label="Loading damage log">
        <AppSkeleton height="3rem" />
        <AppSkeleton height="8rem" />
      </div>
      <form v-else class="space-y-5" @submit.prevent="saveImpact">
        <p v-if="impactRecord" class="text-xs text-ink-faint">
          Last logged {{ formatDate(impactRecord.logged_at) }} by {{ impactRecord.logged_by_name }}.
        </p>

        <section aria-labelledby="people-impact-heading">
          <h3 id="people-impact-heading" class="mb-3 text-sm font-semibold text-ink">People and households</h3>
          <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <AppInput v-model="impactForm.affected_households" label="Affected households" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="impactForm.people_affected" label="People affected" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="impactForm.people_evacuated" label="People evacuated" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="impactForm.injured" label="People injured" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="impactForm.missing" label="People missing" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="impactForm.deceased" label="Deaths confirmed" type="number" cast="number" min="0" step="1" />
          </div>
        </section>

        <section aria-labelledby="property-impact-heading">
          <h3 id="property-impact-heading" class="mb-3 text-sm font-semibold text-ink">Property and economic impact</h3>
          <div class="grid gap-4 sm:grid-cols-2">
            <AppInput v-model="impactForm.houses_damaged" label="Houses damaged" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="impactForm.houses_destroyed" label="Houses destroyed" type="number" cast="number" min="0" step="1" />
            <AppInput v-model="impactForm.estimated_damage_cost" label="Estimated damage cost (PHP)" type="number" cast="number" min="0" step="0.01" />
          </div>
          <div class="mt-4 space-y-4">
            <AppTextarea v-model="impactForm.infrastructure_damage" label="Infrastructure damage" :rows="3" placeholder="Roads, bridges, public buildings, utilities, and other infrastructure." />
            <AppTextarea v-model="impactForm.agriculture_damage" label="Agriculture and livelihood damage" :rows="3" placeholder="Crops, livestock, fisheries, and livelihood impacts." />
            <AppTextarea v-model="impactForm.other_damage" label="Other damage and notes" :rows="3" placeholder="Additional confirmed impacts or context for future reference." />
          </div>
        </section>

        <AppAlert v-if="impactError" tone="danger" role="alert">{{ impactError }}</AppAlert>
        <div class="flex flex-wrap justify-end gap-3 border-t border-line pt-4">
          <AppButton type="button" variant="secondary" :disabled="isImpactSaving" @click="closeImpact">Close</AppButton>
          <AppButton type="submit" :loading="isImpactSaving">Save damage log</AppButton>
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
import { confirmAction } from '@/services/confirm'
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
const countFields = [
  'affected_households', 'people_affected', 'people_evacuated',
  'injured', 'missing', 'deceased', 'houses_damaged', 'houses_destroyed',
]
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
const errorMessage = ref('')
const successMessage = ref('')
const createError = ref('')
const impactError = ref('')
const createForm = reactive({ name: '', type: 'Flood' })
const impactForm = reactive(blankImpact())
const selectedDisaster = ref(null)
const impactRecord = ref(null)
const ongoingDisasters = computed(() => disasters.value.filter((item) => item.status === 'Ongoing'))
const resolvedDisasters = computed(() => disasters.value.filter((item) => item.status === 'Resolved'))
const impactLogCount = computed(() => resolvedDisasters.value.filter((item) => item.has_impact_log).length)
const displayedDisasters = computed(() => activeTab.value === 'ongoing' ? ongoingDisasters.value : resolvedDisasters.value)

function barangayName(barangayId) {
  return barangays.value.find((item) => item.barangay_id === barangayId)?.name || 'Municipality-wide'
}

function canManageDisasterRecord(disaster) {
  return permissions.value.isMDRRMO || Boolean(disaster.barangay)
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
}

async function createDisaster() {
  if (!createForm.name.trim()) {
    createError.value = 'Enter a name for the disaster.'
    return
  }
  isSaving.value = true
  createError.value = ''
  try {
    const response = await evacuationCentersApi.createDisaster({
      name: createForm.name.trim(),
      type: createForm.type,
      status: 'Ongoing',
    })
    disasters.value = [response.data, ...disasters.value]
    isCreateOpen.value = false
    createForm.name = ''
    createForm.type = 'Flood'
    successMessage.value = 'Disaster declared.'
  } catch (error) {
    createError.value = Object.values(error?.response?.data || {}).flat().join(' ') || 'The disaster could not be declared.'
  } finally {
    isSaving.value = false
  }
}

async function resolveDisaster(disaster) {
  const confirmed = await confirmAction({
    title: 'Resolve this disaster?',
    message: 'It will no longer be available for new evacuation check-ins or situation reports. Its record will remain in disaster history.',
    confirmLabel: 'Resolve disaster',
    confirmVariant: 'primary',
  })
  if (!confirmed) return
  busyId.value = disaster.disaster_id
  errorMessage.value = ''
  try {
    const response = await evacuationCentersApi.updateDisaster(disaster.disaster_id, { status: 'Resolved' })
    disasters.value = disasters.value.map((item) => item.disaster_id === disaster.disaster_id ? response.data : item)
    successMessage.value = 'Disaster resolved and retained in history.'
  } catch (error) {
    errorMessage.value = getRequestError(error, 'The disaster could not be resolved. Please try again.')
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
  Object.assign(impactForm, blankImpact())
  impactModalOpen.value = true
  isImpactLoading.value = true
  try {
    const response = await evacuationCentersApi.getDisasterImpact(disaster.disaster_id)
    impactRecord.value = response.data
    for (const field of [...countFields, 'estimated_damage_cost']) {
      impactForm[field] = response.data[field] ?? ''
    }
    for (const field of ['infrastructure_damage', 'agriculture_damage', 'other_damage']) {
      impactForm[field] = response.data[field] || ''
    }
  } catch (error) {
    if (error?.response?.status !== 404) impactError.value = 'Unable to load the damage log. Please try again.'
  } finally {
    isImpactLoading.value = false
  }
}

function closeImpact() {
  if (isImpactSaving.value) return
  impactModalOpen.value = false
  selectedDisaster.value = null
  impactRecord.value = null
}

async function saveImpact() {
  const hasCount = countFields.some((field) => impactForm[field] !== '')
  const hasCost = impactForm.estimated_damage_cost !== ''
  const hasNotes = ['infrastructure_damage', 'agriculture_damage', 'other_damage']
    .some((field) => impactForm[field].trim())
  if (!hasCount && !hasCost && !hasNotes) {
    impactError.value = 'Enter at least one confirmed count, estimated cost, or damage note.'
    return
  }

  isImpactSaving.value = true
  impactError.value = ''
  try {
    const payload = {}
    for (const field of countFields) payload[field] = impactForm[field] === '' ? null : impactForm[field]
    payload.estimated_damage_cost = impactForm.estimated_damage_cost === '' ? null : impactForm.estimated_damage_cost
    for (const field of ['infrastructure_damage', 'agriculture_damage', 'other_damage']) {
      payload[field] = impactForm[field].trim()
    }
    const response = await evacuationCentersApi.saveDisasterImpact(selectedDisaster.value.disaster_id, payload)
    impactRecord.value = response.data
    disasters.value = disasters.value.map((item) => item.disaster_id === selectedDisaster.value.disaster_id
      ? { ...item, has_impact_log: true }
      : item)
    successMessage.value = 'Disaster damage log saved.'
    impactModalOpen.value = false
    selectedDisaster.value = null
    impactRecord.value = null
  } catch (error) {
    impactError.value = error?.response?.data?.detail || 'The damage log could not be saved. Please try again.'
  } finally {
    isImpactSaving.value = false
  }
}

onMounted(loadDisasters)
</script>
