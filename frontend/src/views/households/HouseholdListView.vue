<template>
  <div class="space-y-6 pb-6">
    <!-- Header with Breadcrumb and Actions -->
    <header class="space-y-3">
      <nav class="flex items-center gap-2 text-xs font-semibold text-slate-500" aria-label="Breadcrumb">
        <router-link :to="{ name: 'dashboard' }" class="transition-colors hover:text-blue-600">SAFE-ALERT</router-link>
        <span class="text-slate-300" aria-hidden="true">/</span>
          <span class="text-slate-800">{{ isResident ? 'My Household' : 'Household Records' }}</span>
      </nav>

      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 class="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">{{ isResident ? 'My Household' : 'Household Records' }}</h1>
          <p class="mt-1 text-xs sm:text-sm font-medium text-slate-500">
            <template v-if="isResident">View your household details and the members linked to your household.</template>
            <template v-else>
            Registered household records, CART vulnerability profiles, and evacuation prioritization.
            </template>
          </p>
        </div>
        <div v-if="isSecretary" class="flex flex-wrap items-center gap-2">
          <router-link
            to="/households/import"
            class="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-blue-200 bg-white px-4 py-2 text-xs font-semibold text-blue-700 shadow-sm transition-all hover:bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
          >
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 16.5V4.5m0 0L7.5 9m4.5-4.5L16.5 9M4.5 19.5h15" />
            </svg>
            <span>Import RBI Excel</span>
          </router-link>
          <router-link
            to="/households/new"
            class="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition-all hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
          >
            <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
            </svg>
            <span>New Household</span>
          </router-link>
        </div>
      </div>
    </header>

    <!-- MDRRMO Officer: pick a barangay before any records are listed -->
    <section v-if="isMdrrmo && !selectedBarangayId" class="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card">
      <h2 class="text-base font-bold text-slate-900">Choose a barangay</h2>
      <p class="mt-1 text-xs text-slate-500">Household records are grouped by barangay. Pick one to open its list.</p>
      <div v-if="isLoadingBarangays" class="mt-5 text-xs font-semibold uppercase tracking-wider text-slate-400">Loading barangays...</div>
      <div v-else class="mt-5 grid gap-3 sm:grid-cols-2">
        <button
          v-for="barangay in barangays"
          :key="barangay.barangay_id"
          type="button"
          class="group flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-4 text-left transition-colors hover:border-blue-300 hover:bg-blue-50/50"
          @click="openBarangay(barangay)"
        >
          <span>
            <span class="block text-sm font-bold text-slate-900 group-hover:text-blue-700">{{ barangay.name }}</span>
            <span class="mt-0.5 block text-xs text-slate-500">{{ barangay.municipality }}, {{ barangay.province }}</span>
          </span>
          <span aria-hidden="true" class="text-lg font-bold text-slate-400 group-hover:text-blue-600">&rarr;</span>
        </button>
      </div>
      <p v-if="!isLoadingBarangays && barangays.length === 0" class="mt-4 text-xs text-slate-500">No barangays are registered yet.</p>
      <p v-if="errorMessage" class="mt-4 text-sm text-red-700" role="alert">{{ errorMessage }}</p>
    </section>

    <template v-else>
    <!-- Filters & Search Toolbar -->
    <div v-if="!isResident" class="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200/80 bg-white p-3.5 shadow-card sm:p-4">
      <span v-if="isMdrrmo" class="inline-flex items-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-bold text-blue-800">
        {{ selectedBarangayName || 'Selected barangay' }}
        <button type="button" class="font-semibold text-blue-700 underline underline-offset-2 hover:text-blue-900" @click="chooseAnotherBarangay">Change</button>
      </span>
      <div class="relative min-w-0 flex-1">
        <label for="household-search" class="sr-only">Search households</label>
        <span class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3.5 text-slate-400" aria-hidden="true">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="m21 21-5.197-5.197m0 0A7.5 7.5 0 1 0 5.196 5.196a7.5 7.5 0 0 0 10.607 10.607Z" />
          </svg>
        </span>
        <input
          id="household-search"
          v-model="searchQuery"
          type="search"
          placeholder="Search by household # or head of family..."
          class="w-full rounded-xl border border-slate-200 bg-slate-50/60 py-2 pl-9 pr-3 text-xs sm:text-sm font-medium text-slate-800 placeholder:text-slate-400 transition-colors focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
        />
      </div>

      <div class="flex items-center gap-2">
        <label for="priority-filter-select" class="sr-only">Filter by Priority</label>
        <select
          id="priority-filter-select"
          v-model="priorityFilter"
          class="rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2 text-xs sm:text-sm font-semibold text-slate-700 transition-colors focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
        >
          <option value="">All Priorities</option>
          <option value="High">High Priority</option>
          <option value="Medium">Medium Priority</option>
          <option value="Low">Low Priority</option>
        </select>
        <label for="purok-filter-select" class="sr-only">Filter by Purok</label>
        <select
          id="purok-filter-select"
          v-model="purokFilter"
          class="rounded-xl border border-slate-200 bg-slate-50/60 px-3.5 py-2 text-xs sm:text-sm font-semibold text-slate-700 transition-colors focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100"
        >
          <option value="">All Puroks</option>
          <option v-for="purok in purokOptions" :key="purok" :value="purok">{{ purok }}</option>
        </select>
        <button
          v-if="searchQuery || priorityFilter || purokFilter"
          type="button"
          class="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 transition-colors"
          @click="resetFilters"
        >
          Reset
        </button>
      </div>
    </div>

    <!-- Data State: Loading, Empty, or Table -->
    <div v-if="isLoading" class="rounded-2xl border border-slate-200/80 bg-white p-12 text-center shadow-card">
      <div class="inline-flex h-10 w-10 animate-spin items-center justify-center rounded-full border-2 border-blue-600 border-t-transparent text-blue-600" />
      <p class="mt-4 text-xs font-semibold uppercase tracking-wider text-slate-400">Loading household records...</p>
    </div>

    <div v-else-if="errorMessage" class="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700" role="alert">
      {{ errorMessage }}
    </div>

    <div v-else-if="filteredHouseholds.length === 0" class="rounded-2xl border border-slate-200/80 bg-white p-12 text-center shadow-card">
      <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
        <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
          <path stroke-linecap="round" stroke-linejoin="round" d="M16 20v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm11 9v-1a4 4 0 0 0-3-3.87m-1-12a4 4 0 0 1 0 7.75" />
        </svg>
      </div>
      <h3 class="mt-4 text-sm font-bold text-slate-800">No households found</h3>
      <p class="mt-1 text-xs text-slate-500">
        {{ hasActiveFilters ? 'Try clearing your filters or search keywords.' : (isResident ? 'No household record is linked to this account. Contact your barangay office for help.' : 'No household records have been registered yet.') }}
      </p>
      <button
        v-if="hasActiveFilters"
        type="button"
        class="mt-4 inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        @click="resetFilters"
      >
        Clear filters
      </button>
    </div>

    <div v-else class="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-card">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs sm:text-sm">
          <thead class="border-b border-slate-200/70 bg-slate-50/80 text-[11px] font-bold uppercase tracking-wider text-slate-500">
            <tr>
              <th scope="col" class="py-3 px-4">Household #</th>
              <th scope="col" class="py-3 px-4">Head of Family</th>
              <th scope="col" class="py-3 px-4">Purok</th>
              <th scope="col" class="py-3 px-4 text-center">Members</th>
              <th v-if="!isResident" scope="col" class="py-3 px-4">Priority</th>
              <th v-if="!isResident" scope="col" class="py-3 px-4 text-right">Score</th>
              <th v-if="isResident" scope="col" class="py-3 px-4 text-right">Household details</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr
              v-for="household in filteredHouseholds"
              :key="household.household_id"
              class="cursor-pointer transition-colors hover:bg-blue-50/40 focus:bg-blue-50/50"
              tabindex="0"
              @click="goToDetail(household.household_id)"
              @keydown.enter="goToDetail(household.household_id)"
            >
              <td class="py-3.5 px-4 font-bold text-slate-800">{{ household.household_number }}</td>
              <td class="py-3.5 px-4 font-medium text-slate-700">{{ household.head_of_family }}</td>
              <td class="py-3.5 px-4 text-slate-600">{{ household.purok }}</td>
              <td class="py-3.5 px-4 text-center tabular-nums font-semibold text-slate-700">{{ household.total_members }}</td>
              <td v-if="!isResident" class="py-3.5 px-4">
                <span
                  v-if="household.evacuation_priority"
                  :class="priorityBadgeClass(household.evacuation_priority)"
                  class="inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-bold"
                >
                  {{ household.evacuation_priority }}
                </span>
                <span v-else class="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-400">
                  Not assessed
                </span>
              </td>
              <td v-if="!isResident" class="py-3.5 px-4 text-right tabular-nums font-bold text-slate-800">
                {{ household.priority_score !== null && household.priority_score !== undefined ? household.priority_score + '%' : '—' }}
              </td>
              <td v-if="isResident" class="py-3.5 px-4 text-right">
                <router-link :to="{ name: 'household-detail', params: { id: household.household_id } }" class="inline-flex min-h-10 items-center rounded-lg bg-emerald-800 px-3 text-xs font-bold text-white transition hover:bg-emerald-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-800" @click.stop>
                  View members
                </router-link>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs font-medium text-slate-500">
        <span v-if="isPageLoading" class="inline-flex items-center gap-1.5 font-semibold text-blue-700" role="status">
          <span class="h-3 w-3 animate-spin rounded-full border-2 border-blue-600 border-t-transparent" aria-hidden="true" />
          Loading page {{ page }}...
        </span>
        <span v-else-if="isResident">Your household record · {{ households[0]?.total_members || 0 }} member(s)</span>
        <span v-else>Showing {{ pageStart }}&ndash;{{ pageEnd }} of {{ totalCount }} registered household(s)</span>

        <div v-if="!isResident && totalPages > 1" class="flex items-center gap-2">
          <button
            type="button"
            :disabled="page <= 1 || isPageLoading"
            class="rounded-lg border border-slate-200 px-3 py-1.5 font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:text-slate-300"
            @click="goToPage(page - 1)"
          >
            Previous
          </button>
          <span class="tabular-nums">Page {{ page }} of {{ totalPages }}</span>
          <button
            type="button"
            :disabled="page >= totalPages || isPageLoading"
            class="rounded-lg border border-slate-200 px-3 py-1.5 font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:text-slate-300"
            @click="goToPage(page + 1)"
          >
            Next
          </button>
        </div>
      </div>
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

function priorityBadgeClass(priority) {
  if (priority === 'High') return 'bg-red-100 text-red-700'
  if (priority === 'Medium') return 'bg-amber-100 text-amber-800'
  return 'bg-emerald-100 text-emerald-700'
}

function goToDetail(householdId) {
  router.push({ name: 'household-detail', params: { id: householdId } })
}

onBeforeUnmount(() => clearTimeout(filterTimer))

onMounted(async () => {
  if (isMdrrmo.value) await loadBarangays()
  if (isMdrrmo.value && !selectedBarangayId.value) {
    isLoading.value = false
    return
  }
  await loadPurokOptions()
  await loadHouseholds()
})
</script>
