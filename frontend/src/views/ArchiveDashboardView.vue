<template>
  <div class="min-w-0 space-y-6 pb-6">
    <AppPageHeader title="Archives" description="Review archived records and restore them to active lists." :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Archives' }]" />

    <div class="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap" role="tablist" aria-label="Archived modules">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        role="tab"
        :aria-selected="activeTab === tab.key"
        :class="activeTab === tab.key ? 'bg-navy text-white border-navy' : 'text-ink-secondary border-line-strong hover:bg-sunken'"
        class="min-h-tap rounded-md border px-4 py-2 text-sm font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
        @click="activateTab(tab.key)"
      >{{ tab.label }}</button>
    </div>

    <AppAlert v-if="successMessage" tone="ok" role="status">{{ successMessage }}</AppAlert>
    <AppAlert v-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

    <div v-if="loading[activeTab]" class="space-y-3" role="status" aria-label="Loading archived records">
      <AppSkeleton v-for="index in 3" :key="index" height="4.5rem" />
    </div>

    <AppEmptyState v-else-if="records[activeTab].length === 0" title="No archived records" :description="`There are no archived ${currentTabLabel.toLowerCase()} to display.`" />

    <AppCard v-else as="div" padding="none" class="overflow-hidden">
      <div class="sa-table-scroll overflow-x-auto">
        <table class="w-full min-w-[44rem] text-left text-xs sm:text-sm md:min-w-0">
          <thead class="border-b border-line/70 bg-sunken/80 text-[11px] font-bold uppercase tracking-wider text-ink-muted">
            <tr>
              <th v-for="column in currentColumns" :key="column.key" scope="col" class="px-4 py-3">{{ column.label }}</th>
              <th scope="col" class="px-4 py-3 text-right">Restore</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line">
            <tr v-for="record in records[activeTab]" :key="recordId(record)" class="hover:bg-navy-soft/40">
              <td v-for="column in currentColumns" :key="column.key" class="px-4 py-3.5 font-medium text-ink-secondary">
                {{ formatValue(record, column.key) }}
              </td>
              <td class="px-4 py-3.5 text-right">
                <AppButton
                  size="sm"
                  variant="subtle"
                  :disabled="restoringId === recordId(record)"
                  :loading="restoringId === recordId(record)"
                  @click="restoreRecord(record)"
                >{{ restoringId === recordId(record) ? 'Restoring...' : 'Restore' }}</AppButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </AppCard>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as householdsApi from '@/services/householdsApi'
import * as centersApi from '@/services/evacuationCentersApi'
import * as announcementsApi from '@/services/announcementsApi'
import * as mapsApi from '@/services/mapsApi'
import { confirmAction } from '@/services/confirm'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'

const router = useRouter()
const authStore = useAuthStore()
const tabs = [
  { key: 'households', label: 'Households' },
  { key: 'centers', label: 'Evacuation Centers' },
  { key: 'announcements', label: 'Announcements' },
  { key: 'maps', label: 'Hazard Maps' },
]
const columns = {
  households: [
    { key: 'household_number', label: 'Household #' }, { key: 'head_of_family', label: 'Head of Family' },
    { key: 'purok', label: 'Purok' }, { key: 'archived_at', label: 'Archived On' },
  ],
  centers: [
    { key: 'name', label: 'Name' }, { key: 'barangay', label: 'Barangay' },
    { key: 'status', label: 'Status' }, { key: 'archived_at', label: 'Archived On' },
  ],
  announcements: [
    { key: 'title', label: 'Title' }, { key: 'categories', label: 'Category' },
    { key: 'posted_by', label: 'Posted By' }, { key: 'archived_at', label: 'Archived On' },
  ],
  maps: [
    { key: 'map_title', label: 'Title' }, { key: 'hazard_type', label: 'Hazard Type' },
    { key: 'archived_at', label: 'Archived On' },
  ],
}
const listFunctions = {
  households: householdsApi.listArchivedHouseholds,
  centers: centersApi.listArchivedCenters,
  announcements: announcementsApi.listArchivedAnnouncements,
  maps: mapsApi.listArchivedHazardMaps,
}
const restoreFunctions = {
  households: (record) => householdsApi.restoreHousehold(record.household_id),
  centers: (record) => centersApi.restoreCenter(record.center_id),
  announcements: (record) => announcementsApi.restoreAnnouncement(record.announcement_id),
  maps: (record) => mapsApi.restoreHazardMap(record.map_id),
}
const idFields = { households: 'household_id', centers: 'center_id', announcements: 'announcement_id', maps: 'map_id' }
const activeTab = ref('households')
const records = reactive({ households: [], centers: [], announcements: [], maps: [] })
const loaded = reactive({ households: false, centers: false, announcements: false, maps: false })
const loading = reactive({ households: false, centers: false, announcements: false, maps: false })
const restoringId = ref(null)
const successMessage = ref('')
const errorMessage = ref('')
let messageTimer
const currentColumns = computed(() => columns[activeTab.value])
const currentTabLabel = computed(() => tabs.find((tab) => tab.key === activeTab.value)?.label || '')

function recordId(record) {
  return record[idFields[activeTab.value]]
}

function formatValue(record, key) {
  if (key === 'archived_at') {
    return record.archived_at ? new Date(record.archived_at).toLocaleDateString() : '—'
  }
  if (key === 'categories') {
    return record.categories?.map((category) => category.category).join(', ') || '—'
  }
  const value = record[key]
  return value === null || value === undefined || value === '' ? '—' : value
}

async function activateTab(key) {
  activeTab.value = key
  if (loaded[key]) return
  loading[key] = true
  errorMessage.value = ''
  try {
    const response = await listFunctions[key]()
    records[key] = response.data
    loaded[key] = true
  } catch {
    errorMessage.value = 'Unable to load archived records. Please try again.'
  } finally {
    loading[key] = false
  }
}

async function restoreRecord(record) {
  const confirmed = await confirmAction({
    title: 'Restore archived record?',
    message: 'This record will return to its active list.',
    confirmLabel: 'Restore',
    confirmVariant: 'primary',
  })
  if (!confirmed) return
  const key = activeTab.value
  const id = recordId(record)
  restoringId.value = id
  errorMessage.value = ''
  records[key] = records[key].filter((item) => item[idFields[key]] !== id)
  try {
    await restoreFunctions[key](record)
    successMessage.value = 'Record restored successfully.'
    clearTimeout(messageTimer)
    messageTimer = setTimeout(() => { successMessage.value = '' }, 3000)
  } catch {
    records[key] = [record, ...records[key]]
    errorMessage.value = 'Unable to restore this record. Please try again.'
  } finally {
    restoringId.value = null
  }
}

onMounted(() => {
  if (authStore.user?.role !== 'Barangay Secretary') {
    router.replace({ name: 'dashboard' })
    return
  }
  activateTab('households')
})
</script>
