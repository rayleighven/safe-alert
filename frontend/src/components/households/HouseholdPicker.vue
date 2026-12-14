<template>
  <div ref="root" class="relative">
    <label v-if="label" :for="fieldId" :class="labelBase">{{ label }}</label>
    <button
      :id="fieldId"
      type="button"
      class="flex min-h-12 w-full items-center justify-between gap-3 rounded-md border border-line bg-surface px-3 py-2 text-left text-sm text-ink transition-colors hover:border-line-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)] disabled:cursor-not-allowed disabled:opacity-60"
      :aria-expanded="open"
      aria-haspopup="listbox"
      :disabled="disabled"
      @click="toggle"
    >
      <span :class="selected ? 'font-medium text-ink' : 'text-ink-faint'">
        {{ selected ? `${selected.household_number} - ${selected.head_of_family}` : 'Select household' }}
      </span>
      <svg class="h-4 w-4 shrink-0 text-ink-muted transition-transform" :class="{ 'rotate-180': open }" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
        <path fill-rule="evenodd" d="M5.23 7.21a.75.75 0 011.06.02L10 11.168l3.71-3.938a.75.75 0 111.08 1.04l-4.25 4.5a.75.75 0 01-1.08 0l-4.25-4.5a.75.75 0 01.02-1.06z" clip-rule="evenodd" />
      </svg>
    </button>

    <div
      v-if="open"
      class="absolute z-40 mt-1 w-full overflow-hidden rounded-md border border-line bg-surface shadow-lg"
    >
      <div class="space-y-2 border-b border-line bg-sunken p-2.5">
        <div class="relative">
          <svg class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
            <circle cx="11" cy="11" r="7" />
            <path stroke-linecap="round" d="m20 20-3.5-3.5" />
          </svg>
          <input
            ref="searchInput"
            v-model="search"
            type="search"
            placeholder="Search household number or head"
            aria-label="Search households"
            class="min-h-10 w-full rounded-md border border-line bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-faint focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          />
        </div>
        <div class="grid grid-cols-2 gap-2">
          <select v-model="purok" aria-label="Filter by purok" class="min-h-10 rounded-md border border-line bg-surface px-2 text-xs font-medium text-ink">
            <option value="">All puroks</option>
            <option v-for="option in puroks" :key="option" :value="option">{{ option }}</option>
          </select>
          <select v-model="priority" aria-label="Filter by risk level" class="min-h-10 rounded-md border border-line bg-surface px-2 text-xs font-medium text-ink">
            <option value="">All risk levels</option>
            <option value="High">High risk</option>
            <option value="Medium">Moderate risk</option>
            <option value="Low">Low risk</option>
          </select>
        </div>
      </div>

      <div class="max-h-64 overflow-y-auto p-1.5" role="listbox" aria-label="Households">
        <p v-if="isLoading" class="px-3 py-4 text-sm text-ink-muted" role="status">Searching households…</p>
        <p v-else-if="error" class="px-3 py-4 text-sm text-danger" role="alert">{{ error }}</p>
        <p v-else-if="!results.length" class="px-3 py-4 text-sm text-ink-muted">No household matches these filters.</p>
        <template v-else>
          <button
            v-for="household in results"
            :key="household.household_id"
            type="button"
            role="option"
            :aria-selected="household.household_id === modelValue"
            class="flex w-full items-start justify-between gap-3 rounded-sm px-2.5 py-2 text-left transition-colors hover:bg-sunken focus-visible:bg-sunken focus-visible:outline-none"
            @click="choose(household)"
          >
            <span class="min-w-0">
              <span class="block truncate text-sm font-semibold text-ink">{{ household.household_number }}</span>
              <span class="block truncate text-xs text-ink-muted">{{ household.head_of_family }} · {{ household.purok || 'No purok' }}</span>
            </span>
            <span
              v-if="household.evacuation_priority"
              class="shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold"
              :class="priorityClass(household.evacuation_priority)"
            >{{ household.evacuation_priority }}</span>
          </button>
        </template>
      </div>
      <p v-if="!isLoading && !error && total > results.length" class="border-t border-line px-3 py-2 text-[11px] text-ink-faint">
        Showing {{ results.length }} of {{ total }}. Refine the search or filters.
      </p>
    </div>
  </div>
</template>

<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as householdsApi from '@/services/householdsApi'
import { listCount, listResults } from '@/services/api'
import { labelBase } from '@/components/ui/fieldStyles'

const props = defineProps({
  modelValue: { type: String, default: '' },
  initialHousehold: { type: Object, default: null },
  label: { type: String, default: 'Household' },
  fieldId: { type: String, default: 'household-picker' },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'select'])

const root = ref(null)
const searchInput = ref(null)
const open = ref(false)
const search = ref('')
const purok = ref('')
const priority = ref('')
const puroks = ref([])
const results = ref([])
const total = ref(0)
const isLoading = ref(false)
const error = ref('')
const selected = ref(props.initialHousehold)
let searchTimer = null
let puroksLoaded = false

watch(() => props.modelValue, (value) => {
  if (!value) {
    selected.value = null
    return
  }
  if (selected.value?.household_id !== value) {
    selected.value = results.value.find((item) => item.household_id === value) || selected.value
  }
})

watch(() => props.initialHousehold, (value) => {
  if (value?.household_id === props.modelValue) selected.value = value
})

watch([search, purok, priority], () => {
  if (!open.value) return
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(loadHouseholds, 250)
})

function priorityClass(value) {
  if (value === 'High') return 'bg-danger-soft text-danger'
  if (value === 'Medium') return 'bg-ochre-soft text-ochre'
  return 'bg-ok-soft text-ok'
}

async function loadPuroks() {
  if (puroksLoaded) return
  try {
    const response = await householdsApi.listPuroks()
    puroks.value = Array.isArray(response.data) ? response.data : []
    puroksLoaded = true
  } catch {
    puroks.value = []
  }
}

async function loadHouseholds() {
  isLoading.value = true
  error.value = ''
  try {
    const params = { page_size: 50 }
    if (search.value.trim()) params.search = search.value.trim()
    if (purok.value) params.purok = purok.value
    if (priority.value) params.priority = priority.value
    const response = await householdsApi.listHouseholds(params)
    results.value = listResults(response)
    total.value = listCount(response)
  } catch {
    results.value = []
    total.value = 0
    error.value = 'Households could not be loaded. Try again.'
  } finally {
    isLoading.value = false
  }
}

async function toggle() {
  if (props.disabled) return
  open.value = !open.value
  if (!open.value) return
  await Promise.all([loadPuroks(), loadHouseholds()])
  await nextTick()
  searchInput.value?.focus()
}

function choose(household) {
  selected.value = household
  emit('update:modelValue', household.household_id)
  emit('select', household)
  open.value = false
}

function handleOutsideClick(event) {
  if (root.value && !root.value.contains(event.target)) open.value = false
}

function handleKeydown(event) {
  if (event.key === 'Escape' && open.value) {
    open.value = false
    searchInput.value?.blur()
  }
}

onMounted(() => {
  document.addEventListener('pointerdown', handleOutsideClick)
  document.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', handleOutsideClick)
  document.removeEventListener('keydown', handleKeydown)
  window.clearTimeout(searchTimer)
})
</script>
