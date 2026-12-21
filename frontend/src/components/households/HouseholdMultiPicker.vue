<template>
  <div class="space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <label :for="searchId" :class="labelBase">
        {{ label }}<span v-if="required" class="ml-0.5 text-danger" aria-hidden="true">*</span>
        <span v-if="required" class="sr-only">(required)</span>
      </label>
      <span
        class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold tabular-nums"
        :class="selectedIds.length > 0 ? 'border-navy-line bg-navy-soft text-navy' : 'border-line bg-sunken text-ink-muted'"
      >
        {{ selectedIds.length }} {{ selectedIds.length === 1 ? 'household' : 'households' }} selected
      </span>
    </div>

    <!-- Search & Purok Filter Bar -->
    <div class="grid grid-cols-1 gap-2 sm:grid-cols-[minmax(0,1fr)_12rem]">
      <div class="relative">
        <span class="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-ink-faint" aria-hidden="true">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="7" />
            <path stroke-linecap="round" d="m20 20-3.5-3.5" />
          </svg>
        </span>
        <input
          :id="searchId"
          v-model="searchQuery"
          type="search"
          :disabled="disabled"
          placeholder="Filter by household #, head of family, or purok..."
          class="h-11 w-full rounded-md border border-line-strong bg-surface pl-9 pr-3 text-sm font-medium text-ink placeholder:text-ink-faint transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)] disabled:cursor-not-allowed disabled:bg-sunken disabled:text-ink-muted"
        />
      </div>

      <select
        v-model="purokFilter"
        aria-label="Filter households by purok"
        :disabled="disabled"
        class="h-11 w-full rounded-md border border-line-strong bg-surface px-3 text-sm font-medium text-ink transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)] disabled:cursor-not-allowed disabled:bg-sunken disabled:text-ink-muted"
      >
        <option value="">All puroks</option>
        <option v-for="purok in purokOptions" :key="purok" :value="purok">{{ purok }}</option>
      </select>
    </div>

    <!-- Checklist Container -->
    <div
      class="overflow-hidden rounded-lg border bg-surface"
      :class="error ? 'border-danger' : 'border-line-strong'"
    >
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-sunken px-3 py-2 text-xs text-ink-muted">
        <span class="font-medium tabular-nums">
          <template v-if="isLoading && visibleHouseholds.length === 0">Searching households…</template>
          <template v-else-if="totalCount === 0">No households available</template>
          <template v-else>Showing {{ visibleHouseholds.length }} of {{ totalCount }}</template>
        </span>
        <div v-if="visibleHouseholds.length > 0" class="flex items-center gap-3">
          <button
            type="button"
            class="font-semibold text-navy transition-colors hover:text-navy-strong disabled:cursor-not-allowed disabled:opacity-45 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
            :disabled="disabled || allFilteredSelected"
            @click="selectFiltered"
          >
            Select shown ({{ visibleHouseholds.length }})
          </button>
          <button
            v-if="someFilteredSelected"
            type="button"
            class="font-semibold text-ink-secondary transition-colors hover:text-ink disabled:cursor-not-allowed disabled:opacity-45 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
            :disabled="disabled"
            @click="deselectFiltered"
          >
            Deselect shown
          </button>
        </div>
      </div>

      <div
        v-if="isLoading && visibleHouseholds.length === 0"
        class="px-4 py-6 text-center text-sm text-ink-muted"
        role="status"
      >
        Loading households…
      </div>
      <div
        v-else-if="loadError"
        class="px-4 py-6 text-center text-sm text-danger"
        role="alert"
      >
        {{ loadError }}
        <button
          type="button"
          class="ml-1 font-semibold text-navy underline underline-offset-2 hover:text-navy-strong"
          @click="retryLoad"
        >
          Try again
        </button>
      </div>
      <div
        v-else-if="visibleHouseholds.length === 0"
        class="px-4 py-6 text-center text-sm text-ink-muted"
      >
        <template v-if="searchQuery.trim() || purokFilter">
          No households match your filter.
          <button
            type="button"
            class="ml-1 font-semibold text-navy underline underline-offset-2 hover:text-navy-strong"
            @click="resetFilters"
          >
            Clear filters
          </button>
        </template>
        <template v-else>
          No registered households were found for your barangay.
        </template>
      </div>
      <template v-else>
        <ul
          role="listbox"
          aria-multiselectable="true"
          :aria-label="label"
          class="max-h-60 divide-y divide-line overflow-y-auto"
        >
          <li v-for="household in visibleHouseholds" :key="household.household_id">
            <label
              class="flex min-h-[3rem] cursor-pointer items-center justify-between gap-3 px-3.5 py-2.5 transition-colors select-none"
              :class="[
                isSelected(household.household_id)
                  ? 'bg-navy-soft/75 hover:bg-navy-soft'
                  : 'bg-surface hover:bg-sunken',
                disabled && 'cursor-not-allowed opacity-60',
              ]"
            >
              <span class="flex min-w-0 items-center gap-3">
                <input
                  type="checkbox"
                  class="peer sr-only"
                  :checked="isSelected(household.household_id)"
                  :disabled="disabled"
                  @change="toggleHousehold(household)"
                />
                <span
                  class="flex h-5 w-5 shrink-0 items-center justify-center rounded border transition-colors peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[color:var(--sa-focus)]"
                  :class="isSelected(household.household_id)
                    ? 'border-navy bg-navy text-ink-inverse'
                    : 'border-line-strong bg-surface text-transparent'"
                  aria-hidden="true"
                >
                  <svg class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor">
                    <path fill-rule="evenodd" d="M16.704 5.29a1 1 0 0 1 .006 1.414l-7.25 7.3a1 1 0 0 1-1.42 0l-3.5-3.52a1 1 0 1 1 1.418-1.41l2.79 2.807 6.542-6.585a1 1 0 0 1 1.414-.006Z" clip-rule="evenodd" />
                  </svg>
                </span>

                <span class="min-w-0">
                  <span class="block truncate text-sm font-semibold text-ink">
                    {{ household.household_number }} — {{ household.head_of_family }}
                  </span>
                  <span class="block truncate text-xs text-ink-muted">
                    {{ household.purok || 'No purok' }}
                  </span>
                </span>
              </span>

              <span class="flex shrink-0 items-center gap-2">
                <span
                  v-if="household.evacuation_priority"
                  class="rounded-full px-2 py-0.5 text-xs font-semibold"
                  :class="priorityClass(household.evacuation_priority)"
                >
                  {{ household.evacuation_priority }}
                </span>
                <span
                  v-if="isSelected(household.household_id)"
                  class="rounded-md bg-navy px-2 py-0.5 text-xs font-semibold text-ink-inverse"
                >
                  Selected
                </span>
              </span>
            </label>
          </li>
        </ul>

        <div
          v-if="hasMore"
          class="flex items-center justify-between gap-2 border-t border-line bg-sunken/70 px-3 py-2 text-xs text-ink-muted"
        >
          <span>Refine your search or load more households.</span>
          <button
            type="button"
            class="font-semibold text-navy transition-colors hover:text-navy-strong disabled:cursor-not-allowed disabled:opacity-45"
            :disabled="disabled || isLoadingMore"
            @click="loadMore"
          >
            {{ isLoadingMore ? 'Loading…' : 'Load more' }}
          </button>
        </div>
      </template>
    </div>

    <!-- Confirmed Selection Summary Tray -->
    <div
      class="rounded-lg border p-3"
      :class="selectedHouseholds.length > 0 ? 'border-navy-line bg-navy-soft/45' : 'border-line bg-sunken/70'"
      aria-live="polite"
    >
      <div class="flex flex-wrap items-center justify-between gap-2">
        <p class="text-xs font-bold uppercase tracking-wider text-ink-secondary">
          Selected recipients ({{ selectedHouseholds.length }})
        </p>
        <button
          v-if="selectedHouseholds.length > 0"
          type="button"
          class="text-xs font-semibold text-danger transition-colors hover:text-danger-hover disabled:cursor-not-allowed disabled:opacity-45 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          :disabled="disabled"
          @click="clearAll"
        >
          Clear all
        </button>
      </div>

      <p v-if="selectedHouseholds.length === 0" class="mt-1.5 text-xs text-ink-muted">
        No households chosen yet. Click any household above to add or remove it from this broadcast.
      </p>

      <ul
        v-else
        class="mt-2 flex max-h-32 flex-wrap gap-1.5 overflow-y-auto"
        aria-label="Selected households"
      >
        <li
          v-for="item in selectedHouseholds"
          :key="item.household_id"
          class="inline-flex max-w-full items-center gap-1.5 rounded-md border border-navy-line bg-surface px-2.5 py-1 text-xs font-medium text-ink shadow-card"
        >
          <span class="truncate">
            <span class="font-semibold text-navy">{{ item.household_number }}</span>
            <template v-if="item.head_of_family"> — {{ item.head_of_family }}</template>
            <template v-if="item.purok"> ({{ item.purok }})</template>
          </span>
          <button
            type="button"
            class="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded text-ink-muted transition-colors hover:bg-danger-soft hover:text-danger focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
            :disabled="disabled"
            :aria-label="`Remove ${item.household_number}${item.head_of_family ? ` ${item.head_of_family}` : ''}`"
            @click="removeHousehold(item.household_id)"
          >
            <svg class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path d="M6.28 5.22a.75.75 0 0 0-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 1 0 1.06 1.06L10 11.06l3.72 3.72a.75.75 0 1 0 1.06-1.06L11.06 10l3.72-3.72a.75.75 0 0 0-1.06-1.06L10 8.94 6.28 5.22Z" />
            </svg>
          </button>
        </li>
      </ul>
    </div>

    <p v-if="error" :class="errorBase" role="alert">{{ error }}</p>
    <p class="text-xs text-ink-muted">
      Households without a contact number cannot receive the text and are not counted.
    </p>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, useId, watch } from 'vue'
import * as householdsApi from '@/services/householdsApi'
import { listCount, listResults } from '@/services/api'
import { errorBase, labelBase } from '@/components/ui/fieldStyles'

const PAGE_SIZE = 100

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  /** Optional static household list; when omitted/null, searches the API server-side. */
  households: { type: Array, default: null },
  label: { type: String, default: 'Choose households' },
  required: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'select'])

const uid = useId()
const searchId = computed(() => `household-multi-search-${uid}`)
const searchQuery = ref('')
const purokFilter = ref('')

const isServerMode = computed(() => !Array.isArray(props.households))
const serverResults = ref([])
const serverTotal = ref(0)
const serverNext = ref(false)
const serverPage = ref(1)
const serverPuroks = ref([])
const isLoading = ref(false)
const isLoadingMore = ref(false)
const loadError = ref('')
const cachedById = reactive(new Map())
let searchTimer = null
let latestRequestId = 0

const selectedIds = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []))
const selectedSet = computed(() => new Set(selectedIds.value))

function rememberHouseholds(list) {
  for (const household of list) {
    if (household?.household_id) {
      cachedById.set(household.household_id, household)
    }
  }
}

watch(
  () => props.households,
  (list) => {
    if (Array.isArray(list)) rememberHouseholds(list)
  },
  { immediate: true },
)

const purokOptions = computed(() => {
  if (isServerMode.value) return serverPuroks.value
  const seen = new Set()
  for (const household of props.households) {
    const purok = String(household.purok || '').trim()
    if (purok) seen.add(purok)
  }
  return [...seen].sort((a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' }))
})

const localFilteredHouseholds = computed(() => {
  if (!Array.isArray(props.households)) return []
  const term = searchQuery.value.trim().toLowerCase()
  return props.households.filter((household) => {
    if (purokFilter.value && String(household.purok || '').trim() !== purokFilter.value) {
      return false
    }
    if (!term) return true
    return [household.household_number, household.head_of_family, household.purok]
      .some((value) => String(value || '').toLowerCase().includes(term))
  })
})

const visibleHouseholds = computed(() => (isServerMode.value ? serverResults.value : localFilteredHouseholds.value))
const totalCount = computed(() => (isServerMode.value ? serverTotal.value : localFilteredHouseholds.value.length))
const hasMore = computed(() => isServerMode.value && serverNext.value && serverResults.value.length < serverTotal.value)

const selectedHouseholds = computed(() =>
  selectedIds.value.map((id) => cachedById.get(id) || {
    household_id: id,
    household_number: id,
    head_of_family: '',
    purok: '',
  }),
)

watch(selectedHouseholds, (items) => {
  emit('select', items)
}, { immediate: true })

const allFilteredSelected = computed(() =>
  visibleHouseholds.value.length > 0
  && visibleHouseholds.value.every((household) => selectedSet.value.has(household.household_id)),
)

const someFilteredSelected = computed(() =>
  visibleHouseholds.value.some((household) => selectedSet.value.has(household.household_id)),
)

async function loadPuroks() {
  if (!isServerMode.value) return
  try {
    const response = await householdsApi.listPuroks()
    serverPuroks.value = Array.isArray(response.data) ? response.data : []
  } catch {
    serverPuroks.value = []
  }
}

async function loadHouseholds({ append = false } = {}) {
  if (!isServerMode.value) return
  const requestId = ++latestRequestId
  if (append) {
    isLoadingMore.value = true
  } else {
    isLoading.value = true
  }
  loadError.value = ''

  try {
    const params = { page: serverPage.value, page_size: PAGE_SIZE }
    if (searchQuery.value.trim()) params.search = searchQuery.value.trim()
    if (purokFilter.value) params.purok = purokFilter.value
    const response = await householdsApi.listHouseholds(params)
    if (requestId !== latestRequestId) return

    const rows = listResults(response)
    rememberHouseholds(rows)
    serverResults.value = append ? [...serverResults.value, ...rows] : rows
    serverTotal.value = listCount(response)
    serverNext.value = Boolean(response?.data?.next)
  } catch {
    if (requestId !== latestRequestId) return
    if (!append) {
      serverResults.value = []
      serverTotal.value = 0
      serverNext.value = false
    }
    loadError.value = 'Households could not be loaded.'
  } finally {
    if (requestId === latestRequestId) {
      isLoading.value = false
      isLoadingMore.value = false
    }
  }
}

watch([searchQuery, purokFilter], () => {
  if (!isServerMode.value) return
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    serverPage.value = 1
    loadHouseholds({ append: false })
  }, 250)
})

onMounted(() => {
  if (isServerMode.value) {
    loadPuroks()
    loadHouseholds({ append: false })
  }
})

onBeforeUnmount(() => {
  window.clearTimeout(searchTimer)
})

function retryLoad() {
  serverPage.value = 1
  loadHouseholds({ append: false })
}

function loadMore() {
  if (!hasMore.value || isLoadingMore.value) return
  serverPage.value += 1
  loadHouseholds({ append: true })
}

function isSelected(householdId) {
  return selectedSet.value.has(householdId)
}

function emitSelection(nextIds) {
  emit('update:modelValue', nextIds)
}

function toggleHousehold(household) {
  if (props.disabled) return
  rememberHouseholds([household])
  if (selectedSet.value.has(household.household_id)) {
    emitSelection(selectedIds.value.filter((id) => id !== household.household_id))
    return
  }
  emitSelection([...selectedIds.value, household.household_id])
}

function removeHousehold(householdId) {
  if (props.disabled) return
  emitSelection(selectedIds.value.filter((id) => id !== householdId))
}

function selectFiltered() {
  if (props.disabled) return
  rememberHouseholds(visibleHouseholds.value)
  const next = [...selectedIds.value]
  for (const household of visibleHouseholds.value) {
    if (!selectedSet.value.has(household.household_id)) {
      next.push(household.household_id)
    }
  }
  emitSelection(next)
}

function deselectFiltered() {
  if (props.disabled) return
  const filteredIds = new Set(visibleHouseholds.value.map((household) => household.household_id))
  emitSelection(selectedIds.value.filter((id) => !filteredIds.has(id)))
}

function clearAll() {
  if (props.disabled) return
  emitSelection([])
}

function resetFilters() {
  searchQuery.value = ''
  purokFilter.value = ''
  if (isServerMode.value) {
    window.clearTimeout(searchTimer)
    serverPage.value = 1
    loadHouseholds({ append: false })
  }
}

function priorityClass(value) {
  if (value === 'High') return 'bg-danger-soft text-danger'
  if (value === 'Medium') return 'bg-ochre-soft text-ochre'
  return 'bg-ok-soft text-ok'
}
</script>
