<template>
  <div class="min-w-0 space-y-6 pb-6">
    <!-- Header with Breadcrumb and Actions -->
    <AppPageHeader
      :title="isResident ? 'My household' : 'Household records'"
      :description="isResident
        ? 'View your household details and the members linked to your household.'
        : 'Household records with prototype CART screening results for local review.'"
      :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: isResident ? 'My household' : 'Household records' }]"
    >
      <template #actions>
        <div v-if="isSecretary" class="flex flex-wrap items-center gap-2">
          <AppButton variant="secondary" to="/households/import">
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 16.5V4.5m0 0L7.5 9m4.5-4.5L16.5 9M4.5 19.5h15" />
            </svg>
            <span>Import RBI Excel</span>
          </AppButton>
          <AppButton to="/households/new">
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
            </svg>
            <span>New household</span>
          </AppButton>
        </div>
      </template>
    </AppPageHeader>

    <AppAlert v-if="isHealthworker" tone="info" role="status">
      <span class="font-semibold">Your assigned purok: {{ assignedPurok }}.</span>
      You can update household health details only for households in this purok.
    </AppAlert>

    <!-- MDRRMO Officer: pick a barangay before any records are listed -->
    <section v-if="isMdrrmo && !selectedBarangayId" class="rounded-lg border border-line bg-surface p-5 sm:p-6">
      <h2 class="text-lg font-semibold tracking-tight text-ink">Choose a barangay</h2>
      <p class="mt-1 text-sm text-ink-muted">Household records are grouped by barangay. Pick one to open its list.</p>
      <div v-if="isLoadingBarangays" class="mt-5 text-sm font-medium text-ink-faint">Loading barangays…</div>
      <div v-else class="mt-5 grid gap-3 sm:grid-cols-2">
        <button
          v-for="barangay in barangays"
          :key="barangay.barangay_id"
          type="button"
          class="group flex items-center justify-between gap-3 rounded-md border border-line bg-sunken px-4 py-4 text-left transition-colors hover:border-navy-line hover:bg-navy-soft"
          @click="openBarangay(barangay)"
        >
          <span>
            <span class="block text-sm font-semibold text-ink group-hover:text-navy">{{ barangay.name }}</span>
            <span class="mt-0.5 block text-xs text-ink-muted">{{ barangay.municipality }}, {{ barangay.province }}</span>
          </span>
          <span aria-hidden="true" class="text-lg font-semibold text-ink-faint group-hover:text-navy">&rarr;</span>
        </button>
      </div>
      <p v-if="!isLoadingBarangays && barangays.length === 0" class="mt-4 text-sm text-ink-muted">No barangays are registered yet.</p>
      <AppAlert v-if="errorMessage" tone="danger" class="mt-4">{{ errorMessage }}</AppAlert>
    </section>

    <template v-else>
    <!-- Filters & Search Toolbar -->
    <div v-if="!isResident" class="flex flex-col gap-3 rounded-lg border border-line bg-surface p-3 sm:flex-row sm:flex-wrap sm:items-center sm:p-4">
      <span v-if="isMdrrmo" class="inline-flex items-center gap-2 rounded-md border border-navy-line bg-navy-soft px-3 py-2 text-xs font-semibold text-navy">
        {{ selectedBarangayName || 'Selected barangay' }}
        <button type="button" class="rounded-sm underline underline-offset-2 hover:text-navy-strong" @click="chooseAnotherBarangay">Change</button>
      </span>

      <div class="relative w-full min-w-0 sm:min-w-[14rem] sm:flex-1">
        <label for="household-search" class="sr-only">Search households</label>
        <span class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-ink-faint" aria-hidden="true">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="m21 21-5.197-5.197m0 0A7.5 7.5 0 1 0 5.196 5.196a7.5 7.5 0 0 0 10.607 10.607Z" />
          </svg>
        </span>
        <input
          id="household-search"
          v-model="searchQuery"
          type="search"
          placeholder="Search by household number or head of family…"
          class="h-11 w-full rounded-md border border-line-strong bg-surface pl-10 pr-3 text-sm font-medium text-ink placeholder:text-ink-faint transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)]"
        />
      </div>

      <div class="grid w-full grid-cols-1 gap-2 sm:flex sm:w-auto sm:flex-wrap sm:items-center">
        <label for="priority-filter-select" class="sr-only">Filter by household vulnerability level</label>
        <select
          id="priority-filter-select"
          v-model="priorityFilter"
          class="h-11 w-full rounded-md border border-line-strong bg-surface px-3 text-sm font-medium text-ink transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)] sm:w-auto"
        >
          <option value="">All vulnerability levels</option>
          <option value="High">High vulnerability</option>
          <option value="Medium">Moderate vulnerability</option>
          <option value="Low">Low vulnerability</option>
        </select>
        <label for="purok-filter-select" class="sr-only">Filter by purok</label>
        <select
          id="purok-filter-select"
          v-model="purokFilter"
          class="h-11 w-full rounded-md border border-line-strong bg-surface px-3 text-sm font-medium text-ink transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)] sm:w-auto"
        >
          <option value="">All puroks</option>
          <option v-for="purok in purokOptions" :key="purok" :value="purok">{{ purok }}</option>
        </select>
        <AppButton v-if="searchQuery || priorityFilter || purokFilter" variant="ghost" size="sm" class="w-full sm:w-auto" @click="resetFilters">
          Reset
        </AppButton>
      </div>
    </div>

    <!-- Data State: Loading, Empty, or Table -->
    <div v-if="isLoading" class="overflow-hidden rounded-lg border border-line bg-surface" aria-hidden="true">
      <div class="flex gap-6 border-b border-line bg-sunken px-4 py-3">
        <AppSkeleton v-for="index in 5" :key="index" height="0.75rem" width="6rem" />
      </div>
      <div v-for="row in 6" :key="row" class="flex items-center gap-6 border-b border-line px-4 py-4 last:border-0">
        <AppSkeleton height="0.875rem" width="7rem" />
        <AppSkeleton height="0.875rem" width="11rem" />
        <AppSkeleton height="0.875rem" width="6rem" />
        <AppSkeleton height="0.875rem" width="4rem" />
      </div>
    </div>
    <p v-if="isLoading" class="sr-only" role="status">Loading household records…</p>

    <AppAlert v-else-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

    <AppEmptyState
      v-else-if="filteredHouseholds.length === 0"
      title="No households found"
      :description="hasActiveFilters
        ? 'Try clearing your filters or search keywords.'
        : (isResident ? 'No household record is linked to this account. Contact your barangay office for help.' : 'No household records have been registered yet.')"
    >
      <template #icon>
        <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <path stroke-linecap="round" stroke-linejoin="round" d="M16 20v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm11 9v-1a4 4 0 0 0-3-3.87m-1-12a4 4 0 0 1 0 7.75" />
        </svg>
      </template>
      <template #action>
        <AppButton v-if="hasActiveFilters" variant="secondary" @click="resetFilters">Clear filters</AppButton>
      </template>
    </AppEmptyState>

    <div v-else-if="!isResident" class="overflow-hidden rounded-lg border border-line bg-surface">
      <div class="sa-table-scroll overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead class="border-b border-line bg-sunken text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">
            <tr>
              <th scope="col" class="px-4 py-3">Household #</th>
              <th scope="col" class="px-4 py-3">Head of family</th>
              <th scope="col" class="hidden px-4 py-3 sm:table-cell">Purok</th>
              <th scope="col" class="hidden px-4 py-3 text-center sm:table-cell">Members</th>
              <th
                v-if="!isResident"
                scope="col"
                class="px-4 py-3"
                title="Prototype CART screening result. Review it with current conditions; it is not an evacuation recommendation."
              >
                Vulnerability level
              </th>
              <th
                v-if="!isResident"
                scope="col"
                class="hidden px-4 py-3 text-right font-normal text-ink-faint sm:table-cell"
                :title="CONFIDENCE_TOOLTIP"
              >
                {{ CONFIDENCE_LABEL }}
              </th>
              <th v-if="isResident" scope="col" class="px-4 py-3 text-right">Household details</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line">
            <tr
              v-for="household in filteredHouseholds"
              :key="household.household_id"
              class="cursor-pointer transition-colors hover:bg-sunken focus-visible:bg-sunken focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              tabindex="0"
              @click="goToDetail(household.household_id)"
              @keydown.enter="goToDetail(household.household_id)"
            >
              <td class="px-4 py-3.5 font-semibold text-ink">{{ household.household_number }}</td>
              <td class="px-4 py-3.5 text-ink-secondary">{{ household.head_of_family }}</td>
              <td class="hidden px-4 py-3.5 text-ink-muted sm:table-cell">{{ household.purok }}</td>
              <td class="hidden px-4 py-3.5 text-center font-medium text-ink tabular-nums sm:table-cell">{{ household.total_members }}</td>
              <td v-if="!isResident" class="px-4 py-3.5">
                <AppBadge v-if="household.evacuation_priority" :tone="priorityTone(household.evacuation_priority)">
                  {{ vulnerabilityLabel(household.evacuation_priority) }}
                </AppBadge>
                <AppBadge v-else tone="neutral">Not yet assessed</AppBadge>
              </td>
              <td
                v-if="!isResident"
                class="hidden px-4 py-3.5 text-right font-medium text-ink-muted tabular-nums sm:table-cell"
                :title="CONFIDENCE_TOOLTIP"
              >
                {{ confidenceLabel(household.priority_score) }}
              </td>
              <td v-if="isResident" class="px-4 py-3.5 text-right">
                <AppButton size="sm" variant="secondary" :to="{ name: 'household-detail', params: { id: household.household_id } }" @click.stop>
                  View members
                </AppButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3 text-sm text-ink-muted">
        <span v-if="isPageLoading" class="inline-flex items-center gap-2 font-medium text-navy" role="status">
          <span class="h-3.5 w-3.5 animate-spin rounded-full border-2 border-navy border-t-transparent" aria-hidden="true" />
          Loading page {{ page }}…
        </span>
        <span v-else-if="isResident">Your household record · {{ households[0]?.total_members || 0 }} member(s)</span>
        <span v-else>Showing {{ pageStart }}&ndash;{{ pageEnd }} of {{ totalCount }} registered household(s)</span>

        <div v-if="!isResident && totalPages > 1" class="flex items-center gap-2">
          <AppButton size="sm" variant="secondary" :disabled="page <= 1 || isPageLoading" @click="goToPage(page - 1)">
            Previous
          </AppButton>
          <span class="tabular-nums">Page {{ page }} of {{ totalPages }}</span>
          <AppButton size="sm" variant="secondary" :disabled="page >= totalPages || isPageLoading" @click="goToPage(page + 1)">
            Next
          </AppButton>
        </div>
      </div>
      <p v-if="!isResident" class="border-t border-line bg-sunken px-4 py-3 text-xs leading-relaxed text-ink-muted">
        {{ CONFIDENCE_EXPLANATION }}
      </p>
    </div>

    <!-- Resident: one record, presented as a card instead of a data table. -->
    <div v-else class="space-y-4">
      <ResidentCard
        v-for="household in filteredHouseholds"
        :key="household.household_id"
        kicker="Your household"
        :title="`Household of ${household.head_of_family}`"
        :description="`${household.purok} · ${household.total_members} members`"
      >
        <dl class="flex flex-wrap gap-x-8 gap-y-3 border-t border-line pt-4">
          <div>
            <dt class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Household number</dt>
            <dd class="mt-1 text-[15px] font-semibold text-ink">{{ household.household_number }}</dd>
          </div>
          <div>
            <dt class="text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">Members</dt>
            <dd class="mt-1 text-[15px] font-semibold text-ink">{{ household.total_members }}</dd>
          </div>
        </dl>
        <AppButton class="mt-4" :to="{ name: 'household-detail', params: { id: household.household_id } }">
          View household members
        </AppButton>
      </ResidentCard>
    </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as coreApi from '@/services/coreApi'
import * as householdsApi from '@/services/householdsApi'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import ResidentCard from '@/components/resident/ResidentCard.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import {
  CONFIDENCE_EXPLANATION,
  CONFIDENCE_LABEL,
  CONFIDENCE_TOOLTIP,
  confidenceLabel,
  vulnerabilityLabel,
} from '@/services/vulnerability'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const PAGE_SIZE = 50

const households = ref([])
const isLoading = ref(true)
const searchQuery = ref(typeof route.query.q === 'string' ? route.query.q : '')
// The dashboard's high-priority card links here with ?priority=High.
const initialPriority = String(route.query.priority || '')
const priorityFilter = ref(['High', 'Medium', 'Low'].includes(initialPriority) ? initialPriority : '')

const page = ref(1)
const totalCount = ref(0)
const isPageLoading = ref(false)
const errorMessage = ref('')

// Purok filter: the options come from the puroks actually in use.
const purokFilter = ref('')
const purokOptions = ref([])
const hasActiveFilters = computed(() => Boolean(searchQuery.value || priorityFilter.value || purokFilter.value))

// The MDRRMO Officer covers both barangays, so the page asks which one to open.
const isMdrrmo = computed(() => authStore.user?.role === 'MDRRMO Officer')
const barangays = ref([])
const isLoadingBarangays = ref(false)
const selectedBarangayId = ref(typeof route.query.barangay === 'string' ? route.query.barangay : '')
const selectedBarangayName = computed(() => barangays.value.find((barangay) => barangay.barangay_id === selectedBarangayId.value)?.name || '')

const isSecretary = computed(() => authStore.user?.role === 'Barangay Secretary')
const isResident = computed(() => authStore.user?.role === 'Resident')
const isHealthworker = computed(() => authStore.user?.role === 'Barangay Healthworker')
const assignedPurok = computed(() => authStore.user?.assigned_purok || 'Not assigned')

// Search and filters run on the server before paging, so the rows this page
// holds are already the filtered result.
const filteredHouseholds = computed(() => households.value)
const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / PAGE_SIZE)))
const pageStart = computed(() => (totalCount.value === 0 ? 0 : (page.value - 1) * PAGE_SIZE + 1))
const pageEnd = computed(() => Math.min(page.value * PAGE_SIZE, totalCount.value))

async function loadHouseholds({ showPageSpinner = false } = {}) {
  if (showPageSpinner) isPageLoading.value = true
  errorMessage.value = ''
  try {
    const params = { page: page.value, page_size: PAGE_SIZE }
    const search = searchQuery.value.trim()
    if (search) params.search = search
    if (priorityFilter.value) params.priority = priorityFilter.value
    if (purokFilter.value) params.purok = purokFilter.value
    if (isMdrrmo.value && selectedBarangayId.value) params.barangay = selectedBarangayId.value
    const response = await householdsApi.listHouseholds(params)
    households.value = response.data.results
    totalCount.value = response.data.count
  } catch {
    households.value = []
    totalCount.value = 0
    errorMessage.value = 'Household records could not be loaded. Please try again.'
  } finally {
    isLoading.value = false
    isPageLoading.value = false
  }
}

function goToPage(nextPage) {
  if (nextPage < 1 || nextPage > totalPages.value || nextPage === page.value) return
  page.value = nextPage
  loadHouseholds({ showPageSpinner: true })
}

function resetFilters() {
  searchQuery.value = ''
  priorityFilter.value = ''
  purokFilter.value = ''
}

async function loadPurokOptions() {
  try {
    const params = isMdrrmo.value && selectedBarangayId.value ? { barangay: selectedBarangayId.value } : undefined
    const response = await householdsApi.listPuroks(params)
    purokOptions.value = response.data
  } catch {
    purokOptions.value = []
  }
}

// Changing a filter always restarts at page 1; typing is debounced so one
// request is made instead of one per keystroke.
let filterTimer = null
let suppressFilterWatch = false
watch([searchQuery, priorityFilter, purokFilter], () => {
  if (suppressFilterWatch) return
  page.value = 1
  clearTimeout(filterTimer)
  filterTimer = setTimeout(() => loadHouseholds({ showPageSpinner: true }), 250)
})

async function openBarangay(barangay) {
  await router.push({ name: 'households', query: { barangay: barangay.barangay_id } })
}

async function chooseAnotherBarangay() {
  await router.push({ name: 'households' })
}

// The barangay choice lives in the URL, so the page can be linked/bookmarked.
watch(() => route.query.barangay, async (value) => {
  const next = typeof value === 'string' ? value : ''
  if (next === selectedBarangayId.value) return
  selectedBarangayId.value = next
  page.value = 1
  // Puroks belong to a barangay, so a stale choice would filter everything out.
  suppressFilterWatch = true
  purokFilter.value = ''
  suppressFilterWatch = false
  await loadPurokOptions()
  if (next) loadHouseholds()
})

async function loadBarangays() {
  isLoadingBarangays.value = true
  try {
    const response = await coreApi.listBarangays()
    barangays.value = response.data
  } catch {
    errorMessage.value = 'Barangays could not be loaded. Please try again.'
  } finally {
    isLoadingBarangays.value = false
  }
}

function priorityTone(priority) {
  if (priority === 'High') return 'danger'
  if (priority === 'Medium') return 'ochre'
  return 'ok'
}

function goToDetail(householdId) {
  router.push({ name: 'household-detail', params: { id: householdId } })
}

onBeforeUnmount(() => clearTimeout(filterTimer))

onMounted(async () => {
  if (isHealthworker.value) {
    try {
      await authStore.fetchProfile()
    } catch {
      // The banner falls back to "Not assigned"; the record list still loads.
    }
  }
  if (isMdrrmo.value) await loadBarangays()
  if (isMdrrmo.value && !selectedBarangayId.value) {
    isLoading.value = false
    return
  }
  await loadPurokOptions()
  await loadHouseholds()
})
</script>
