<template>
  <div class="space-y-6 pb-6">
    <AppPageHeader
      v-if="!isLoading && center"
      :title="center.name"
      :description="center.address"
      :breadcrumb="[
        { label: 'SAFE-ALERT', to: { name: 'dashboard' } },
        { label: 'Evacuation centers', to: '/evacuation-centers' },
        { label: center.name },
      ]"
    >
      <template #actions>
        <AppBadge :tone="statusTone(center.status)">{{ center.status }}</AppBadge>
        <AppButton
          v-if="canManageCenters"
          variant="secondary"
          :to="{ name: 'evacuation-center-edit', params: { id: center.center_id } }"
        >
          Edit
        </AppButton>
        <AppButton v-if="isSecretary" variant="danger" @click="handleArchive">
          Archive
        </AppButton>
      </template>
    </AppPageHeader>

    <div v-if="!isLoading && center" class="space-y-6">
      <AppAlert v-if="archiveError" tone="danger">{{ archiveError }}</AppAlert>
      <div v-if="center.photo || center.photo_url" class="overflow-hidden rounded-lg border border-line bg-surface">
        <ImageWithFallback :src="center.photo || center.photo_url" :alt="`${center.name} photo`" img-class="h-64 w-full object-cover" fallback-class="h-64 w-full" />
      </div>

      <section class="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4" aria-label="Center facts">
        <div class="min-w-0 rounded-lg border border-line bg-surface p-4 sm:p-5">
          <p class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Capacity (persons)</p>
          <p class="mt-2 text-2xl font-bold leading-none tracking-tight text-ink tabular-nums">{{ center.capacity }}</p>
        </div>
        <div class="min-w-0 rounded-lg border border-line bg-surface p-4 sm:p-5">
          <p class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Current occupancy (persons)</p>
          <p class="mt-2 text-2xl font-bold leading-none tracking-tight text-ink tabular-nums">{{ center.current_occupancy }}</p>
          <AppProgress
            class="mt-3"
            :value="occupancyPercent"
            :label="`${center.name}: ${center.current_occupancy} of ${center.capacity} persons occupied`"
          />
        </div>
        <div class="min-w-0 rounded-lg border border-line bg-surface p-4 sm:p-5">
          <p class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Contact person</p>
          <p class="mt-2 break-words text-base font-semibold text-ink">{{ center.contact_person || '—' }}</p>
        </div>
        <div class="min-w-0 rounded-lg border border-line bg-surface p-4 sm:p-5">
          <p class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Contact number</p>
          <p class="mt-2 break-all text-base font-semibold text-ink">
            <a
              v-if="center.contact_number"
              :href="`tel:${center.contact_number}`"
              class="sa-tap-inline break-all rounded-sm underline-offset-4 transition-colors hover:text-navy hover:underline"
            >{{ center.contact_number }}</a>
            <span v-else class="font-normal text-ink-faint">Not provided</span>
          </p>
        </div>
      </section>

      <div v-if="center.latitude && center.longitude" class="rounded-lg border border-line bg-surface p-5 sm:p-6">
        <h2 class="text-lg font-semibold tracking-tight text-ink">Center location</h2>
        <div class="mt-3">
          <MapLocationPicker :latitude="center.latitude" :longitude="center.longitude" readonly :height="260" />
        </div>
      </div>

      <!-- How to get there: turn-by-turn guidance is handed to the resident's own map app -->
      <div class="rounded-lg border border-line bg-surface p-5 sm:p-6">
        <h2 class="text-lg font-semibold tracking-tight text-ink">How to get there</h2>
        <p class="mt-1 text-sm text-ink-muted">{{ center.address }}</p>

        <div class="mt-4 flex flex-wrap items-center gap-2.5">
          <AppButton :href="directionsUrl('walking')" target="_blank" rel="noopener noreferrer">
            Walk there
          </AppButton>
          <AppButton variant="secondary" :href="directionsUrl('driving')" target="_blank" rel="noopener noreferrer">
            Drive there
          </AppButton>
          <AppButton
            variant="ghost"
            :disabled="isMeasuringDistance"
            :loading="isMeasuringDistance"
            @click="measureDistance"
          >
            {{ isMeasuringDistance ? 'Locating…' : 'Distance from me' }}
          </AppButton>
        </div>

        <p v-if="distanceMessage" class="mt-3 text-sm font-semibold text-ink">{{ distanceMessage }}</p>
        <AppAlert v-if="distanceError" tone="danger" class="mt-3">{{ distanceError }}</AppAlert>
        <p v-if="!hasCoordinates" class="mt-3 text-sm text-ink-muted">
          This center has no map pin yet, so the directions open a search for its address instead.
        </p>
      </div>

      <!-- Kagawad quick update: capacity/occupancy/status only -->
      <div v-if="isKagawad" class="rounded-lg border border-line bg-surface p-5 sm:p-6">
        <h2 class="text-lg font-semibold tracking-tight text-ink">Update capacity, occupancy, or status</h2>
        <form class="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3" @submit.prevent="handleKagawadUpdate">
          <div>
            <label :class="[labelBase, 'mb-1.5']" for="quick-capacity">Capacity</label>
            <input id="quick-capacity" v-model.number="quickForm.capacity" type="number" min="1" required :class="[controlBase, 'h-12']" />
          </div>
          <div>
            <label :class="[labelBase, 'mb-1.5']" for="quick-occupancy">Current occupancy</label>
            <input id="quick-occupancy" v-model.number="quickForm.current_occupancy" type="number" min="0" required :class="[controlBase, 'h-12']" />
          </div>
          <div>
            <label :class="[labelBase, 'mb-1.5']" for="quick-status">Status</label>
            <select id="quick-status" v-model="quickForm.status" required :class="[controlBase, 'h-12']">
              <option value="Active">Active</option>
              <option value="Inactive">Inactive</option>
              <option value="Under Maintenance">Under maintenance</option>
            </select>
          </div>

          <AppAlert v-if="quickUpdateMessage" :tone="quickUpdateSuccess ? 'ok' : 'danger'" class="sm:col-span-3">
            {{ quickUpdateMessage }}
          </AppAlert>

          <div class="sm:col-span-3">
            <AppButton type="submit" :disabled="isSavingQuick" :loading="isSavingQuick">
              {{ isSavingQuick ? 'Saving…' : 'Update' }}
            </AppButton>
          </div>
        </form>
      </div>

      <!-- Evacuation records are restricted operational data, not resident center information. -->
      <div v-if="!isResident" class="rounded-lg border border-line bg-surface p-5 sm:p-6">
        <div class="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
          <div>
            <h2 class="text-lg font-semibold tracking-tight text-ink">Evacuation records</h2>
            <p class="mt-0.5 text-sm text-ink-muted">Households checked in at this center.</p>
          </div>
          <AppButton
            v-if="canLogRecords"
            :variant="showRecordForm ? 'secondary' : 'primary'"
            size="sm"
            @click="showRecordForm = !showRecordForm"
          >
            {{ showRecordForm ? 'Cancel' : '+ Log check-in' }}
          </AppButton>
        </div>

        <form
          v-if="showRecordForm"
          class="mt-4 grid grid-cols-1 gap-3 rounded-md border border-line bg-sunken p-4 sm:grid-cols-2"
          @submit.prevent="handleAddRecord"
        >
          <div class="sm:col-span-2">
            <label class="sr-only" for="record-disaster">Disaster</label>
            <select
              id="record-disaster"
              v-model="recordForm.disaster"
              required
              :class="[controlBase, 'h-12']"
              @change="handleDisasterChange"
            >
              <option value="" disabled>Select disaster</option>
              <option v-for="d in disasters" :key="d.disaster_id" :value="d.disaster_id">{{ d.name }} ({{ d.status }})</option>
              <option value="__add__">+ Add new disaster…</option>
            </select>

            <div v-if="showNewDisaster" class="mt-2 rounded-md border border-line bg-surface p-3">
              <div class="grid gap-2 sm:grid-cols-2">
                <div>
                  <label for="new-disaster-name" class="mb-1 block text-xs font-semibold text-ink-secondary">Disaster name</label>
                  <input
                    id="new-disaster-name"
                    v-model="newDisaster.name"
                    type="text"
                    maxlength="255"
                    placeholder="e.g. Typhoon Odette"
                    :class="[controlBase, 'h-11']"
                  />
                </div>
                <div>
                  <label for="new-disaster-type" class="mb-1 block text-xs font-semibold text-ink-secondary">Type</label>
                  <select id="new-disaster-type" v-model="newDisaster.type" :class="[controlBase, 'h-11']">
                    <option v-for="type in DISASTER_TYPES" :key="type" :value="type">{{ type }}</option>
                  </select>
                </div>
              </div>
              <AppAlert v-if="newDisasterError" tone="danger" class="mt-2">{{ newDisasterError }}</AppAlert>
              <div class="mt-2 flex flex-wrap gap-2">
                <AppButton size="sm" :loading="isCreatingDisaster" @click="saveNewDisaster">Add disaster</AppButton>
                <AppButton size="sm" variant="secondary" @click="cancelNewDisaster">Cancel</AppButton>
              </div>
            </div>
          </div>
          <div class="sm:col-span-2">
            <HouseholdPicker
              v-model="recordForm.household"
              :initial-household="selectedHousehold"
              label="Household"
              field-id="record-household"
              @select="onHouseholdSelected"
            />
          </div>

          <div class="flex flex-col gap-2.5 sm:col-span-2 sm:flex-row sm:flex-wrap sm:gap-x-6">
            <label class="flex min-h-11 items-center gap-2 text-sm text-ink-secondary">
              <input v-model="recordForm.has_water" type="checkbox" class="h-4 w-4 accent-navy" /> Water available
            </label>
            <label class="flex min-h-11 items-center gap-2 text-sm text-ink-secondary">
              <input v-model="recordForm.has_electricity" type="checkbox" class="h-4 w-4 accent-navy" /> Electricity available
            </label>
            <label class="flex min-h-11 items-center gap-2 text-sm text-ink-secondary">
              <input v-model="recordForm.has_medical" type="checkbox" class="h-4 w-4 accent-navy" /> Medical support available
            </label>
            <label class="flex min-h-11 items-center gap-2 text-sm text-ink-secondary">
              <input v-model="recordForm.has_food" type="checkbox" class="h-4 w-4 accent-navy" /> Food available
            </label>
          </div>

          <AppAlert v-if="recordFormError" tone="danger" class="sm:col-span-2">{{ recordFormError }}</AppAlert>

          <div class="sm:col-span-2">
            <AppButton type="submit">Log check-in</AppButton>
          </div>
        </form>

        <div v-if="centerRecords.length" class="sa-table-scroll mt-4 overflow-x-auto">
          <table class="w-full min-w-[38rem] text-left text-sm">
            <thead class="border-b border-line bg-sunken text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">
              <tr>
                <th scope="col" class="px-3 py-3">Household</th>
                <th scope="col" class="px-3 py-3">Persons</th>
                <th scope="col" class="px-3 py-3">Disaster</th>
                <th scope="col" class="px-3 py-3">Status</th>
                <th scope="col" class="px-3 py-3">Entered</th>
                <th scope="col" class="px-3 py-3"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr v-for="record in centerRecords" :key="record.record_id" class="transition-colors hover:bg-sunken">
                <td class="px-3 py-3.5 font-medium text-ink">{{ record.household_label || householdLabel(record.household) }}</td>
                <td class="px-3 py-3.5 tabular-nums text-ink-secondary">{{ record.people_count ?? '—' }}</td>
                <td class="px-3 py-3.5 text-ink-secondary">{{ disasterLabel(record.disaster) }}</td>
                <td class="px-3 py-3.5">
                  <AppBadge :tone="record.entry_status === 'Checked-in' ? 'ok' : 'neutral'">
                    {{ record.entry_status }}
                  </AppBadge>
                </td>
                <td class="px-3 py-3.5 text-ink-muted">{{ formatDate(record.entered_at) }}</td>
                <td class="px-3 py-3.5 text-right">
                  <button
                    v-if="canLogRecords && record.entry_status === 'Checked-in'"
                    type="button"
                    class="min-h-10 rounded-md px-2 text-sm font-semibold text-navy transition-colors hover:bg-navy-soft"
                    @click="handleDischarge(record)"
                  >
                    Mark departed
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="mt-4 rounded-md border border-line bg-sunken px-6 py-8 text-center text-sm text-ink-muted">
          No evacuation records for this center yet.
        </p>
      </div>
    </div>

    <div v-else-if="isLoading" class="space-y-4" role="status">
      <span class="sr-only">Loading evacuation center…</span>
      <AppSkeleton height="1.75rem" width="14rem" />
      <div class="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <AppSkeleton v-for="index in 4" :key="index" height="6rem" />
      </div>
    </div>
    <AppAlert v-else-if="loadError" tone="danger">{{ loadError }}</AppAlert>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as evacuationCentersApi from '@/services/evacuationCentersApi'
import ImageWithFallback from '@/components/ImageWithFallback.vue'
import MapLocationPicker from '@/components/MapLocationPicker.vue'
import * as householdsApi from '@/services/householdsApi'
import { listResults } from '@/services/api'
import { confirmAction } from '@/services/confirm'
import HouseholdPicker from '@/components/households/HouseholdPicker.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppProgress from '@/components/ui/AppProgress.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import { controlBase, labelBase } from '@/components/ui/fieldStyles'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const center = ref(null)
const isLoading = ref(true)
const loadError = ref('')
const allRecords = ref([])
const disasters = ref([])
const households = ref([])
const showRecordForm = ref(false)
const recordFormError = ref('')
const isSavingQuick = ref(false)
const quickUpdateMessage = ref('')
const quickUpdateSuccess = ref(false)
const archiveError = ref('')

const role = computed(() => authStore.user?.role)
const isSecretary = computed(() => role.value === 'Barangay Secretary')
// Editing a center is shared with the BDRRMC Chairperson; archiving stays with the Secretary.
const canManageCenters = computed(() => ['Barangay Secretary', 'BDRRMC Chairperson'].includes(role.value))
const isKagawad = computed(() => role.value === 'Barangay Kagawad/Tanod')
const isResident = computed(() => role.value === 'Resident')
const canLogRecords = computed(() => ['Barangay Secretary', 'Barangay Kagawad/Tanod'].includes(role.value))

const quickForm = reactive({ capacity: 0, current_occupancy: 0, status: 'Active' })
const recordForm = reactive({
  disaster: '',
  household: '',
  has_water: false,
  has_electricity: false,
  has_medical: false,
  has_food: false,
})
const selectedHousehold = ref(null)
const showNewDisaster = ref(false)
const newDisaster = reactive({ name: '', type: 'Flood' })
const newDisasterError = ref('')
const isCreatingDisaster = ref(false)
const DISASTER_TYPES = ['Flood', 'Storm Surge', 'Landslide', 'Earthquake', 'Fire', 'Other']

const centerRecords = computed(() => allRecords.value.filter((r) => r.center === route.params.id))

// "How to get there" — the app shows where the center is and hands the actual
// turn-by-turn directions to whichever map app the resident already uses
// (Google Maps deep links work without an API key).
const isMeasuringDistance = ref(false)
const distanceMessage = ref('')
const distanceError = ref('')
const hasCoordinates = computed(() => Boolean(center.value?.latitude && center.value?.longitude))
const occupancyPercent = computed(() => {
  const capacity = Number(center.value?.capacity) || 0
  return capacity
    ? Math.min(100, Math.round((Number(center.value?.current_occupancy || 0) / capacity) * 100))
    : 0
})

function directionsUrl(travelmode) {
  if (hasCoordinates.value) {
    const destination = `${center.value.latitude},${center.value.longitude}`
    return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}&travelmode=${travelmode}`
  }
  const query = [center.value?.name, center.value?.address].filter(Boolean).join(', ')
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`
}

function distanceInKm(lat1, lng1, lat2, lng2) {
  const toRadians = (degrees) => (degrees * Math.PI) / 180
  const earthRadiusKm = 6371
  const dLat = toRadians(lat2 - lat1)
  const dLng = toRadians(lng2 - lng1)
  const a = Math.sin(dLat / 2) ** 2
    + Math.cos(toRadians(lat1)) * Math.cos(toRadians(lat2)) * Math.sin(dLng / 2) ** 2
  return earthRadiusKm * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))
}

function measureDistance() {
  distanceMessage.value = ''
  distanceError.value = ''
  if (!hasCoordinates.value) {
    distanceError.value = 'This center has no map pin, so its distance cannot be measured yet.'
    return
  }
  if (!navigator.geolocation) {
    distanceError.value = 'This browser cannot share your location.'
    return
  }
  isMeasuringDistance.value = true
  navigator.geolocation.getCurrentPosition(
    (position) => {
      isMeasuringDistance.value = false
      const km = distanceInKm(
        position.coords.latitude,
        position.coords.longitude,
        Number(center.value.latitude),
        Number(center.value.longitude),
      )
      distanceMessage.value = km < 1
        ? `About ${Math.round(km * 1000)} m from your current location (straight line).`
        : `About ${km.toFixed(1)} km from your current location (straight line).`
    },
    () => {
      isMeasuringDistance.value = false
      distanceError.value = 'Location permission was not granted, so the distance could not be measured.'
    },
    { enableHighAccuracy: true, timeout: 10000 },
  )
}

function statusTone(status) {
  if (status === 'Active') return 'ok'
  if (status === 'Under Maintenance') return 'ochre'
  return 'neutral'
}

function formatDate(dateStr) {
  if (!dateStr) return 'â€”'
  return new Date(dateStr).toLocaleString()
}

function householdLabel(householdId) {
  const h = households.value.find((h) => h.household_id === householdId)
  return h ? `${h.household_number} - ${h.head_of_family}` : householdId
}

function disasterLabel(disasterId) {
  const d = disasters.value.find((d) => d.disaster_id === disasterId)
  return d ? d.name : disasterId
}

async function loadCenter() {
  isLoading.value = true
  loadError.value = ''
  try {
    const centerRes = await evacuationCentersApi.getCenter(route.params.id)
    center.value = centerRes.data

    if (!isResident.value) {
      const [recordsRes, disastersRes, householdsRes] = await Promise.all([
        evacuationCentersApi.listEvacuationRecords({ center: route.params.id, page_size: 200 }),
        evacuationCentersApi.listDisasters({ page_size: 200 }),
        householdsApi.listHouseholds({ page_size: 200 }),
      ])
      allRecords.value = listResults(recordsRes)
      disasters.value = listResults(disastersRes)
      households.value = listResults(householdsRes)
    }

    Object.assign(quickForm, {
      capacity: center.value.capacity,
      current_occupancy: center.value.current_occupancy,
      status: center.value.status,
    })
  } catch {
    center.value = null
    loadError.value = 'Evacuation center information could not be loaded. Please try again.'
  } finally {
    isLoading.value = false
  }
}

onMounted(loadCenter)

async function handleArchive() {
  const confirmed = await confirmAction({
    title: 'Archive evacuation center?',
    message: `${center.value?.name || 'This center'} will move to Archives and can be restored later.`,
    confirmLabel: 'Archive',
  })
  if (!confirmed) return
  archiveError.value = ''
  try {
    await evacuationCentersApi.archiveCenter(route.params.id)
    router.push({ name: 'evacuation-centers' })
  } catch (error) {
    const data = error.response?.data
    archiveError.value = data?.detail || (data ? Object.values(data).flat().join(' ') : 'Failed to archive center.')
  }
}

async function handleKagawadUpdate() {
  const confirmed = await confirmAction({
    title: 'Save center updates?',
    message: 'The evacuation center details will be updated with these changes.',
    confirmLabel: 'Save updates',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isSavingQuick.value = true
  quickUpdateMessage.value = ''
  try {
    await evacuationCentersApi.updateCenter(route.params.id, quickForm)
    quickUpdateSuccess.value = true
    quickUpdateMessage.value = 'Updated successfully.'
    await loadCenter()
  } catch (error) {
    quickUpdateSuccess.value = false
    quickUpdateMessage.value = error.response?.data
      ? Object.values(error.response.data).flat().join(' ')
      : 'Failed to update.'
  } finally {
    isSavingQuick.value = false
  }
}

function onHouseholdSelected(household) {
  selectedHousehold.value = household
  if (!households.value.some((item) => item.household_id === household.household_id)) {
    households.value = [household, ...households.value]
  }
}

function handleDisasterChange() {
  if (recordForm.disaster === '__add__') {
    recordForm.disaster = ''
    showNewDisaster.value = true
    newDisasterError.value = ''
  } else {
    showNewDisaster.value = false
  }
}

function cancelNewDisaster() {
  showNewDisaster.value = false
  newDisasterError.value = ''
  Object.assign(newDisaster, { name: '', type: 'Flood' })
}

async function saveNewDisaster() {
  if (!newDisaster.name.trim()) {
    newDisasterError.value = 'Enter a name for the disaster.'
    return
  }
  const confirmed = await confirmAction({
    title: 'Create this disaster?',
    message: `${newDisaster.name.trim()} will be added as an ongoing disaster and available for check-ins.`,
    confirmLabel: 'Create disaster',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  isCreatingDisaster.value = true
  newDisasterError.value = ''
  try {
    const response = await evacuationCentersApi.createDisaster({
      name: newDisaster.name.trim(),
      type: newDisaster.type,
      status: 'Ongoing',
    })
    const created = response.data
    disasters.value = [created, ...disasters.value]
    recordForm.disaster = created.disaster_id
    cancelNewDisaster()
  } catch (error) {
    const data = error.response?.data
    newDisasterError.value = data
      ? Object.values(data).flat().join(' ')
      : 'The disaster could not be created. Try again.'
  } finally {
    isCreatingDisaster.value = false
  }
}

async function handleAddRecord() {
  const confirmed = await confirmAction({
    title: 'Log this check-in?',
    message: 'This household will be recorded as checked in at the evacuation center.',
    confirmLabel: 'Log check-in',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  recordFormError.value = ''
  try {
    await evacuationCentersApi.createEvacuationRecord({
      ...recordForm,
      center: route.params.id,
      entered_at: new Date().toISOString(),
    })
    showRecordForm.value = false
    Object.assign(recordForm, {
      disaster: '',
      household: '',
      has_water: false,
      has_electricity: false,
      has_medical: false,
      has_food: false,
    })
    selectedHousehold.value = null
    showNewDisaster.value = false
    await loadCenter()
  } catch (error) {
    recordFormError.value = error.response?.data
      ? Object.values(error.response.data).flat().join(' ')
      : 'Failed to log check-in.'
  }
}

async function handleDischarge(record) {
  const confirmed = await confirmAction({
    title: 'Mark this household as departed?',
    message: 'The check-in record will be closed and the household marked as departed.',
    confirmLabel: 'Mark departed',
    confirmVariant: 'primary',
  })
  if (!confirmed) return

  await evacuationCentersApi.updateEvacuationRecord(record.record_id, {
    entry_status: 'Departed',
    discharged_at: new Date().toISOString(),
  })
  await loadCenter()
}
</script>
