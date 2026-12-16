<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import * as reportsApi from '@/services/reportsApi'
import * as coreApi from '@/services/coreApi'
import AppButton from '@/components/ui/AppButton.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppModal from '@/components/ui/AppModal.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import ResidentCard from '@/components/resident/ResidentCard.vue'

const authStore = useAuthStore()

const canViewHouseholdReport = computed(() => {
  const role = authStore.user?.role
  return [
    'Barangay Secretary',
    'Barangay Kagawad/Tanod',
    'Barangay Healthworker',
    'MDRRMO Officer',
  ].includes(role)
})

const canViewCenterReport = computed(() => {
  const role = authStore.user?.role
  return [
    'Barangay Secretary',
    'Barangay Kagawad/Tanod',
    'BDRRMC Chairperson',
    'MDRRMO Officer',
  ].includes(role)
})

const isResident = computed(() => authStore.user?.role === 'Resident')
const isMdrrmo = computed(() => authStore.user?.role === 'MDRRMO Officer')

const householdPriorityFilter = ref('')
const householdLayout = ref('full')
const selectedBarangayId = ref('')
const barangays = ref([])
const loading = reactive({ household: false, center: false, myHousehold: false })
const errorMessage = ref('')
const preview = ref(null)

const reportDetails = {
  household: { title: 'Household Report', filename: 'household_report.pdf' },
  center: { title: 'Evacuation Center Report', filename: 'evacuation_center_report.pdf' },
  myHousehold: { title: 'My Household Report', filename: 'my_household_report.pdf' },
}

async function handlePreview(kind) {
  errorMessage.value = ''
  loading[kind] = true
  try {
    let blob
    if (kind === 'household') {
      blob = await reportsApi.getHouseholdReport({
        priority: householdPriorityFilter.value || null,
        layout: householdLayout.value,
        barangay: selectedBarangayId.value || null,
      })
    } else if (kind === 'center') {
      blob = await reportsApi.getEvacuationCenterReport({
        barangay: selectedBarangayId.value || null,
      })
    } else if (kind === 'myHousehold') {
      blob = await reportsApi.getMyHouseholdReport()
    }
    closePreview()
    preview.value = {
      ...reportDetails[kind],
      blob,
      objectUrl: window.URL.createObjectURL(blob),
    }
  } catch (err) {
    errorMessage.value = err.response?.data?.error || 'Failed to prepare the report preview.'
  } finally {
    loading[kind] = false
  }
}

function downloadPreview() {
  if (!preview.value) return
  const link = document.createElement('a')
  link.href = preview.value.objectUrl
  link.download = preview.value.filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

function closePreview() {
  if (preview.value?.objectUrl) {
    window.URL.revokeObjectURL(preview.value.objectUrl)
  }
  preview.value = null
}

onBeforeUnmount(closePreview)

onMounted(async () => {
  if (!isMdrrmo.value) return
  try {
    const response = await coreApi.listBarangays()
    barangays.value = Array.isArray(response.data) ? response.data : (response.data?.results || [])
  } catch {
    barangays.value = []
  }
})
</script>

<template>
  <div class="min-w-0 space-y-6 pb-6">
    <!-- Breadcrumb & Header -->
    <AppPageHeader title="Preparedness reports" description="Generate official PDF documentation, household vulnerability assessments, and center readiness audits." :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Reports' }]" />

    <!-- Error Banner -->
    <AppAlert v-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

    <!-- MDRRMO Officer: pick which barangay the report is for -->
    <AppCard v-if="isMdrrmo" padding="lg" class="bg-info-soft">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 class="text-sm font-bold text-ink">Report barangay</h2>
          <p class="mt-1 text-xs text-ink-secondary">
            Print the municipality-wide report or choose one barangay to use its own letterhead and records.
          </p>
        </div>
        <div class="w-full sm:w-auto sm:min-w-[16rem]">
          <label for="report-barangay" class="sr-only">Report barangay</label>
          <AppSelect id="report-barangay" v-model="selectedBarangayId" aria-label="Report barangay">
            <option value="">All Barangays</option>
            <option v-for="barangay in barangays" :key="barangay.barangay_id" :value="barangay.barangay_id">
              {{ barangay.name }}
            </option>
          </AppSelect>
        </div>
      </div>
    </AppCard>

    <!-- Reports Grid / Sections -->
    <div class="grid gap-4 md:grid-cols-2">
      <!-- Household Report Section -->
      <AppCard v-if="canViewHouseholdReport" class="p-5 sm:p-6" :class="canViewCenterReport ? '' : 'md:col-span-2'">
        <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:gap-4">
          <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-navy-soft text-navy ring-1 ring-navy-line">
            <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path stroke-linecap="round" stroke-linejoin="round" d="M16 20v-1a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v1m7-9a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm11 9v-1a4 4 0 0 0-3-3.87m-1-12a4 4 0 0 1 0 7.75" />
            </svg>
          </span>
          <div class="min-w-0 flex-1">
            <h2 class="text-base font-bold text-ink">Household Readiness Report</h2>
            <p class="mt-1 text-sm leading-relaxed text-ink-muted">
              Complete inventory including household number, head of family, purok, member count, and prototype CART screening fields. The prototype scores are not validated risk probabilities or evacuation recommendations.
            </p>

            <div class="mt-4 flex flex-wrap items-center gap-3">
              <div class="flex flex-col gap-1.5 sm:flex-row sm:items-center sm:gap-2">
                <label for="priority-filter" class="text-xs font-bold uppercase tracking-wider text-ink-secondary">Filter priority:</label>
                <AppSelect id="priority-filter" v-model="householdPriorityFilter" aria-label="Filter household report by priority" class="sm:w-auto">
                  <option value="">All Priorities</option>
                  <option value="High">High Priority Only</option>
                  <option value="Medium">Medium Priority Only</option>
                  <option value="Low">Low Priority Only</option>
                </AppSelect>
              </div>

              <div class="flex flex-col gap-1.5 sm:flex-row sm:items-center sm:gap-2">
                <label for="household-layout" class="text-xs font-bold uppercase tracking-wider text-ink-secondary">Print layout:</label>
                <AppSelect id="household-layout" v-model="householdLayout" aria-label="Household report print layout" class="sm:w-auto">
                  <option value="full">Full details</option>
                  <option value="names">Names &amp; puroks only</option>
                </AppSelect>
              </div>

              <AppButton
                size="sm"
                :disabled="loading.household"
                @click="handlePreview('household')"
              >
                <svg v-if="!loading.household" class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
                  <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
                </svg>
                <span>{{ loading.household ? 'Preparing preview…' : 'Preview PDF' }}</span>
              </AppButton>
            </div>
          </div>
        </div>
      </AppCard>

      <!-- Evacuation Center Report Section -->
      <AppCard v-if="canViewCenterReport" class="p-5 sm:p-6" :class="canViewHouseholdReport ? '' : 'md:col-span-2'">
        <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:gap-4">
          <span class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-ochre-soft text-ochre-strong ring-1 ring-ochre-line">
            <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path stroke-linecap="round" stroke-linejoin="round" d="m3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6" />
            </svg>
          </span>
          <div class="min-w-0 flex-1">
            <h2 class="text-base font-bold text-ink">Evacuation Center Report</h2>
            <p class="mt-1 text-sm leading-relaxed text-ink-muted">
              Shelter status, assigned facilities, maximum person capacity, live occupancy rates, and facility coordinator contacts.
            </p>

            <div class="mt-4">
              <AppButton
                size="sm"
                :disabled="loading.center"
                @click="handlePreview('center')"
              >
                <svg v-if="!loading.center" class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
                  <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
                </svg>
                <span>{{ loading.center ? 'Preparing preview…' : 'Preview PDF' }}</span>
              </AppButton>
            </div>
          </div>
        </div>
      </AppCard>

      <!-- Resident Household Report -->
      <ResidentCard
        v-if="isResident"
        class="md:col-span-2"
        kicker="Your report"
        title="Household report"
        description="A printable summary of your registered household details and family members."
      >
        <AppButton :disabled="loading.myHousehold" :loading="loading.myHousehold" @click="handlePreview('myHousehold')">
          {{ loading.myHousehold ? 'Preparing preview…' : 'Preview PDF' }}
        </AppButton>
      </ResidentCard>

      <div
        v-if="!canViewHouseholdReport && !canViewCenterReport && !isResident"
        class="md:col-span-2"
      >
        <AppEmptyState title="No reports available" description="No printable reports are currently available for your account role." />
      </div>
    </div>

    <!-- PDF Modal Viewer -->
    <AppModal v-if="preview" :title="`${preview.title} preview`" description="Review document details before saving." size="xl" @close="closePreview">
          <div class="flex h-[70vh] flex-col overflow-hidden sm:h-[72vh]">
          <header class="mb-3 flex flex-wrap items-center justify-end gap-3">
            <div class="flex shrink-0 items-center gap-2">
              <a
                :href="preview.objectUrl"
                target="_blank"
                rel="noopener noreferrer"
                class="sa-tap-inline inline-flex min-h-9 items-center rounded-xl border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink-secondary hover:bg-sunken"
              >
                Open in tab
              </a>
              <AppButton size="sm" @click="downloadPreview">
                <svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3" />
                </svg>
                <span>Download PDF</span>
              </AppButton>
            </div>
          </header>
          <iframe :src="preview.objectUrl" :title="`${preview.title} PDF preview`" class="min-h-0 flex-1 bg-sunken" />
          </div>
    </AppModal>
  </div>
</template>
