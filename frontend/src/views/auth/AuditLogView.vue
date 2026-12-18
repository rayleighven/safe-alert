<template>
  <div class="space-y-6 pb-6">
    <AppPageHeader
      title="Audit log"
      description="Review account activity, affected records, and request context for your barangay."
      :breadcrumb="[{ label: 'Dashboard', to: { name: 'dashboard' } }, { label: 'Audit log' }]"
    />

    <div class="grid grid-cols-1 items-end gap-3 rounded-xl border border-line bg-surface p-4 shadow-card sm:flex sm:flex-wrap sm:p-5">
      <div class="min-w-0">
        <label for="audit-action" class="field-label">Action</label>
        <select id="audit-action" v-model="actionFilter" class="form-input w-full sm:w-48" @change="resetToFirstPage">
          <option value="">All actions</option>
          <option v-for="action in ACTION_OPTIONS" :key="action" :value="action">{{ action }}</option>
        </select>
      </div>
      <div class="min-w-0">
        <label for="audit-area" class="field-label">Area</label>
        <select id="audit-area" v-model="areaFilter" class="form-input w-full sm:w-56" @change="resetToFirstPage">
          <option value="">All areas</option>
          <option v-for="area in AREA_OPTIONS" :key="area.value" :value="area.value">{{ area.label }}</option>
        </select>
      </div>
      <AppButton class="justify-self-start" variant="ghost" size="sm" :disabled="!hasFilters" @click="clearFilters">Clear filters</AppButton>
    </div>
    <p class="-mt-3 text-xs text-ink-muted">IP-based locations are approximate and may be unavailable for private or masked networks.</p>

    <div v-if="isLoading" class="rounded-xl border border-line bg-surface p-12 text-center">
      <div class="mx-auto h-10 w-10 animate-spin rounded-full border-2 border-navy border-t-transparent" aria-hidden="true" />
      <p class="mt-4 text-xs font-semibold uppercase tracking-wider text-ink-faint">Loading audit log...</p>
    </div>

    <AppAlert v-else-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

    <section v-else aria-label="Audit activity">
      <div v-if="!entries.length" class="rounded-xl border border-line bg-surface p-12 text-center shadow-card">
        <p class="text-sm font-semibold text-ink">No activity recorded yet</p>
        <p class="mt-1 text-sm text-ink-muted">
          {{ hasFilters ? 'Try clearing the filters.' : 'Actions taken by your barangay accounts will appear here.' }}
        </p>
      </div>

      <div v-else class="space-y-3">
        <article
          v-for="entry in entries"
          :key="entry.audit_id"
          class="overflow-hidden rounded-xl border border-line bg-surface shadow-card transition-colors hover:border-line-strong"
        >
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-sunken px-4 py-3 sm:px-5">
            <div class="flex min-w-0 items-center gap-3">
              <span class="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-navy-line bg-navy-soft text-xs font-bold uppercase text-navy" aria-hidden="true">
                {{ initials(entry.user_name) }}
              </span>
              <div class="min-w-0">
                <p class="break-words text-sm font-semibold text-ink sm:truncate sm:whitespace-nowrap">{{ entry.user_name }}</p>
                <p class="mt-0.5 break-words text-xs text-ink-muted">{{ entry.user_role }} <span aria-hidden="true">·</span> {{ entry.user_username }}</p>
              </div>
            </div>
            <div class="flex items-center gap-3 sm:gap-4">
              <time class="text-right text-xs leading-5 text-ink-muted" :datetime="entry.performed_at">
                {{ formatWhen(entry.performed_at) }}
              </time>
              <AppBadge :tone="actionTone(entry.action)">{{ entry.action }}</AppBadge>
            </div>
          </div>

          <div class="grid gap-4 px-4 py-4 sm:px-5 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1.9fr)] lg:items-start">
            <div class="min-w-0">
              <p class="eyebrow">{{ areaLabel(entry.table_affected) }}</p>
              <p class="mt-1 break-words text-sm font-semibold text-ink">
                {{ recordLabel(entry) }}
              </p>
            </div>

            <dl class="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-3">
              <div class="min-w-0">
                <dt class="eyebrow">Approximate location</dt>
                <dd class="mt-1 break-words text-xs leading-5 text-ink-secondary">{{ entry.location || 'Unavailable' }}</dd>
              </div>
              <div class="min-w-0">
                <dt class="eyebrow">Masked IP</dt>
                <dd class="mt-1 break-all font-mono text-xs leading-5 text-ink-secondary">{{ entry.ip_address || 'Not recorded' }}</dd>
              </div>
              <div class="min-w-0">
                <dt class="eyebrow">Device</dt>
                <dd class="mt-1 break-words text-xs leading-5 text-ink-secondary">{{ entry.device_info || 'Not recorded' }}</dd>
              </div>
            </dl>
          </div>
        </article>
      </div>

      <div v-if="entries.length" class="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface px-4 py-3 text-sm text-ink-muted">
        <span>Showing {{ pageStart }}&ndash;{{ pageEnd }} of {{ totalCount }} entr{{ totalCount === 1 ? 'y' : 'ies' }}</span>
        <div v-if="totalPages > 1" class="flex items-center gap-2">
          <AppButton size="sm" variant="secondary" :disabled="page <= 1 || isPageLoading" @click="goToPage(page - 1)">
            Previous
          </AppButton>
          <span class="tabular-nums">Page {{ page }} of {{ totalPages }}</span>
          <AppButton size="sm" variant="secondary" :disabled="page >= totalPages || isPageLoading" @click="goToPage(page + 1)">
            Next
          </AppButton>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as authApi from '@/services/authApi'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'

const PAGE_SIZE = 50
const ACTION_OPTIONS = ['Create', 'Update', 'Archive', 'Restore', 'Login', 'Login Failed', 'Lockout']
const AREA_OPTIONS = [
  { value: 'users', label: 'User accounts' },
  { value: 'households', label: 'Households' },
  { value: 'household_members', label: 'Household members' },
  { value: 'vulnerability_indicators', label: 'Vulnerability assessments' },
  { value: 'evacuation_centers', label: 'Evacuation centers' },
  { value: 'evacuation_records', label: 'Evacuation check-ins' },
  { value: 'hazard_maps', label: 'Hazard maps' },
  { value: 'announcements', label: 'Announcements' },
  { value: 'sms_notifications', label: 'SMS broadcasts' },
]

const router = useRouter()
const authStore = useAuthStore()

const entries = ref([])
const totalCount = ref(0)
const page = ref(1)
const isLoading = ref(true)
const isPageLoading = ref(false)
const errorMessage = ref('')
const actionFilter = ref('')
const areaFilter = ref('')

const hasFilters = computed(() => Boolean(actionFilter.value || areaFilter.value))
const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / PAGE_SIZE)))
const pageStart = computed(() => (totalCount.value === 0 ? 0 : (page.value - 1) * PAGE_SIZE + 1))
const pageEnd = computed(() => Math.min(page.value * PAGE_SIZE, totalCount.value))

function actionTone(action) {
  if (action === 'Create') return 'ok'
  if (action === 'Archive' || action === 'Lockout') return 'danger'
  if (action === 'Restore') return 'navy'
  if (action === 'Update' || action === 'Login Failed') return 'ochre'
  return 'neutral'
}

function areaLabel(value) {
  const match = AREA_OPTIONS.find((area) => area.value === value)
  return match ? match.label : (value || '—')
}

function recordLabel(entry) {
  if (entry.record_label) return entry.record_label
  if (entry.record_id) return `${areaLabel(entry.table_affected)} record`
  return 'No specific record'
}

function initials(value) {
  return String(value || '?')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
}

function formatWhen(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat('en-PH', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Asia/Manila',
  }).format(new Date(value))
}

async function loadEntries({ pageSpinner = false } = {}) {
  if (pageSpinner) isPageLoading.value = true
  errorMessage.value = ''
  try {
    const params = { page: page.value, page_size: PAGE_SIZE }
    if (actionFilter.value) params.action = actionFilter.value
    if (areaFilter.value) params.table = areaFilter.value
    const response = await authApi.listAuditLogs(params)
    entries.value = response.data.results
    totalCount.value = response.data.count
  } catch {
    entries.value = []
    totalCount.value = 0
    errorMessage.value = 'The audit log could not be loaded. Please try again.'
  } finally {
    isLoading.value = false
    isPageLoading.value = false
  }
}

function goToPage(nextPage) {
  if (nextPage < 1 || nextPage > totalPages.value || nextPage === page.value) return
  page.value = nextPage
  loadEntries({ pageSpinner: true })
}

function resetToFirstPage() {
  page.value = 1
  loadEntries({ pageSpinner: true })
}

function clearFilters() {
  actionFilter.value = ''
  areaFilter.value = ''
  resetToFirstPage()
}

onMounted(() => {
  // The nav entry is Secretary-only; a direct URL goes back to the dashboard.
  if (authStore.user?.role !== 'Barangay Secretary') {
    router.replace({ name: 'dashboard' })
    return
  }
  loadEntries()
})
</script>

<style scoped>
.eyebrow {
  @apply text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-faint;
}
.field-label {
  @apply mb-1.5 block text-sm font-semibold text-ink-secondary;
}
.form-input {
  @apply h-11 w-full rounded-md border border-line-strong bg-surface px-3 text-sm text-ink transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)];
}
</style>
