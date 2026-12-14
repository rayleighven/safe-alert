<template>
  <div class="space-y-6 pb-6">
    <AppPageHeader
      title="Audit log"
      description="Activity recorded for your barangay. This trail is visible to the Barangay Secretary only."
      :breadcrumb="[{ label: 'Dashboard', to: { name: 'dashboard' } }, { label: 'Audit log' }]"
    />

    <div class="flex flex-wrap items-end gap-3 rounded-lg border border-line bg-surface p-4 sm:p-5">
      <div>
        <label for="audit-action" class="field-label">Action</label>
        <select id="audit-action" v-model="actionFilter" class="form-input w-48" @change="resetToFirstPage">
          <option value="">All actions</option>
          <option v-for="action in ACTION_OPTIONS" :key="action" :value="action">{{ action }}</option>
        </select>
      </div>
      <div>
        <label for="audit-area" class="field-label">Area</label>
        <select id="audit-area" v-model="areaFilter" class="form-input w-56" @change="resetToFirstPage">
          <option value="">All areas</option>
          <option v-for="area in AREA_OPTIONS" :key="area.value" :value="area.value">{{ area.label }}</option>
        </select>
      </div>
      <AppButton variant="ghost" size="sm" :disabled="!hasFilters" @click="clearFilters">Clear filters</AppButton>
    </div>

    <div v-if="isLoading" class="rounded-lg border border-line bg-surface p-12 text-center">
      <div class="mx-auto h-10 w-10 animate-spin rounded-full border-2 border-navy border-t-transparent" aria-hidden="true" />
      <p class="mt-4 text-xs font-semibold uppercase tracking-wider text-ink-faint">Loading audit log...</p>
    </div>

    <AppAlert v-else-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

    <div v-else class="overflow-hidden rounded-lg border border-line bg-surface">
      <div v-if="!entries.length" class="p-12 text-center">
        <p class="text-sm font-semibold text-ink">No activity recorded yet</p>
        <p class="mt-1 text-sm text-ink-muted">
          {{ hasFilters ? 'Try clearing the filters.' : 'Actions taken by your barangay accounts will appear here.' }}
        </p>
      </div>

      <div v-else class="overflow-x-auto">
        <table class="w-full text-left text-sm">
          <thead class="border-b border-line bg-sunken text-xs font-semibold uppercase tracking-[0.08em] text-ink-faint">
            <tr>
              <th scope="col" class="px-4 py-3">When</th>
              <th scope="col" class="px-4 py-3">Account</th>
              <th scope="col" class="px-4 py-3">Action</th>
              <th scope="col" class="px-4 py-3">Area</th>
              <th scope="col" class="hidden px-4 py-3 sm:table-cell">Record</th>
              <th scope="col" class="hidden px-4 py-3 md:table-cell">IP address</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line">
            <tr v-for="entry in entries" :key="entry.audit_id">
              <td class="whitespace-nowrap px-4 py-3 text-ink-muted">{{ formatWhen(entry.performed_at) }}</td>
              <td class="px-4 py-3">
                <span class="font-medium text-ink">{{ entry.user_name }}</span>
                <span class="block text-xs text-ink-faint">{{ entry.user_role }}</span>
              </td>
              <td class="px-4 py-3">
                <AppBadge :tone="actionTone(entry.action)">{{ entry.action }}</AppBadge>
              </td>
              <td class="px-4 py-3 text-ink-secondary">{{ areaLabel(entry.table_affected) }}</td>
              <td class="hidden px-4 py-3 font-mono text-xs text-ink-faint sm:table-cell">{{ shortId(entry.record_id) }}</td>
              <td class="hidden px-4 py-3 text-xs text-ink-faint md:table-cell">{{ entry.ip_address || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3 text-sm text-ink-muted">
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
    </div>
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
const ACTION_OPTIONS = ['Create', 'Update', 'Archive', 'Restore', 'Login']
const AREA_OPTIONS = [
  { value: 'users', label: 'User accounts' },
  { value: 'households', label: 'Households' },
  { value: 'household_members', label: 'Household members' },
  { value: 'evacuation_centers', label: 'Evacuation centers' },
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
  if (action === 'Archive') return 'danger'
  if (action === 'Restore') return 'navy'
  if (action === 'Update') return 'ochre'
  return 'neutral'
}

function areaLabel(value) {
  const match = AREA_OPTIONS.find((area) => area.value === value)
  return match ? match.label : (value || '—')
}

function shortId(value) {
  if (!value) return '—'
  return String(value).slice(0, 8)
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
.field-label {
  @apply mb-1.5 block text-sm font-semibold text-ink-secondary;
}
.form-input {
  @apply h-11 w-full rounded-md border border-line-strong bg-surface px-3 text-sm text-ink transition-colors focus:border-navy focus:outline-none focus:ring-2 focus:ring-[var(--sa-navy-line)];
}
</style>
