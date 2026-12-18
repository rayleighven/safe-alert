<template>
  <div class="min-w-0 space-y-6 pb-6">
    <!-- Breadcrumb & Header -->
    <AppPageHeader
      title="Evacuation centers"
      description="Designated emergency evacuation shelters, real-time capacity monitoring, and check-in records."
      :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Evacuation centers' }]"
    >
      <template #actions>
        <AppButton v-if="canManageCenters" to="/evacuation-centers/new">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
          </svg>
          <span>New center</span>
        </AppButton>
      </template>
    </AppPageHeader>

    <!-- MDRRMO Officer: pick a barangay before any centers are listed -->
    <section v-if="isMdrrmo && !selectedBarangayId" class="rounded-lg border border-line bg-surface p-5 sm:p-6">
      <h2 class="text-lg font-semibold tracking-tight text-ink">Choose a barangay</h2>
      <p class="mt-1 text-sm text-ink-muted">Evacuation centers are grouped by barangay. Pick one to open its list.</p>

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
          <span aria-hidden="true" class="text-lg font-semibold text-ink-faint transition-transform group-hover:translate-x-0.5 group-hover:text-navy">&rarr;</span>
        </button>
      </div>
      <p v-if="!isLoadingBarangays && barangays.length === 0" class="mt-4 text-sm text-ink-muted">No barangays are registered yet.</p>
    </section>

    <template v-else>
      <!-- Scoped view: which barangay is open -->
      <div v-if="isMdrrmo" class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-navy-line bg-navy-soft px-4 py-3 text-sm font-medium text-navy">
        <span>{{ selectedBarangayName || 'Selected barangay' }}</span>
        <button type="button" class="rounded-sm font-semibold underline underline-offset-2 hover:text-navy-strong" @click="chooseAnotherBarangay">
          Change barangay
        </button>
      </div>

      <!-- Loading State -->
      <div v-if="isLoading" class="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4" aria-hidden="true">
        <div v-for="index in 3" :key="index" class="overflow-hidden rounded-lg border border-line bg-surface">
          <AppSkeleton height="10rem" class="rounded-none" />
          <div class="space-y-3 p-5">
            <AppSkeleton height="1.25rem" width="70%" />
            <AppSkeleton height="0.875rem" width="90%" />
            <AppSkeleton height="0.5rem" width="100%" />
          </div>
        </div>
      </div>
      <p v-if="isLoading" class="sr-only" role="status">Loading evacuation centers…</p>

      <!-- Empty State -->
      <AppEmptyState
        v-else-if="centers.length === 0"
        title="No evacuation centers registered"
        description="Designated evacuation facilities will appear here once they are added."
      >
        <template #icon>
          <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="m3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6" />
          </svg>
        </template>
      </AppEmptyState>

      <!-- Center Cards Grid -->
      <div v-else class="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
        <router-link
          v-for="center in centers"
          :key="center.center_id"
          :to="{ name: 'evacuation-center-detail', params: { id: center.center_id } }"
          class="group flex flex-col overflow-hidden rounded-lg border border-line bg-surface transition-[border-color,box-shadow] duration-150 ease-out hover:border-line-strong hover:shadow-card-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
        >
          <!-- Media: fixed 4:3 band so cards align whether or not a photo exists -->
          <div class="relative h-32 shrink-0 overflow-hidden border-b border-line bg-navy-soft">
            <ImageWithFallback
              v-if="center.photo || center.photo_url"
              :src="center.photo || center.photo_url"
              :alt="`${center.name} photo`"
              img-class="h-32 w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
              fallback-class="h-32 w-full"
            />
            <div v-else class="media-placeholder flex h-32 items-center justify-center">
              <svg class="h-12 w-12 text-navy-line" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="m3 10 9-6 9 6v10H3V10Zm6 10v-6h6v6" />
              </svg>
            </div>
            <span class="absolute left-3 top-3">
              <AppBadge :tone="statusTone(center.status)">{{ center.status }}</AppBadge>
            </span>
          </div>

          <div class="flex flex-1 flex-col p-5">
            <h2 class="text-lg font-semibold leading-snug tracking-tight text-ink transition-colors group-hover:text-navy">{{ center.name }}</h2>
            <p class="mt-1.5 flex items-center gap-1.5 text-sm text-ink-muted">
              <svg class="h-4 w-4 shrink-0 text-ink-faint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M15 10.5a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
                <path stroke-linecap="round" stroke-linejoin="round" d="M19.5 10.5c0 7.142-7.5 11.25-7.5 11.25S4.5 17.642 4.5 10.5a7.5 7.5 0 1 1 15 0Z" />
              </svg>
              <span class="break-words sm:truncate">{{ center.address || 'Address not recorded' }}</span>
            </p>

            <!-- Occupancy -->
            <div class="mt-auto border-t border-line pt-4">
              <div class="flex items-baseline justify-between gap-3 text-sm">
                <span class="font-medium text-ink-secondary">Occupancy (persons)</span>
                <span class="font-semibold text-ink tabular-nums">
                  {{ center.current_occupancy }}
                  <span class="font-normal text-ink-faint">/</span>
                  {{ center.capacity }}
                  <span class="ml-1 text-xs font-medium text-ink-faint">({{ occupancyPercent(center) }}%)</span>
                </span>
              </div>
              <AppProgress
                class="mt-2.5"
                :value="occupancyPercent(center)"
                :label="`${center.name}: ${center.current_occupancy} of ${center.capacity} persons occupied`"
              />
            </div>
          </div>
        </router-link>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as coreApi from '@/services/coreApi'
import * as evacuationCentersApi from '@/services/evacuationCentersApi'
import { listResults } from '@/services/api'
import ImageWithFallback from '@/components/ImageWithFallback.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppProgress from '@/components/ui/AppProgress.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const centers = ref([])
const isLoading = ref(true)

const isSecretary = computed(() => authStore.user?.role === 'Barangay Secretary')
// The Secretary and the BDRRMC Chairperson keep the shelter list current.
const canManageCenters = computed(() => ['Barangay Secretary', 'BDRRMC Chairperson'].includes(authStore.user?.role))

// The MDRRMO Officer covers both barangays, so the page asks which one to open.
const isMdrrmo = computed(() => authStore.user?.role === 'MDRRMO Officer')
const barangays = ref([])
const isLoadingBarangays = ref(false)
const selectedBarangayId = ref(typeof route.query.barangay === 'string' ? route.query.barangay : '')
const selectedBarangayName = computed(() => barangays.value.find((barangay) => barangay.barangay_id === selectedBarangayId.value)?.name || '')

function statusTone(status) {
  if (status === 'Active') return 'ok'
  if (status === 'Under Maintenance') return 'ochre'
  return 'neutral'
}

function occupancyPercent(center) {
  if (!center.capacity) return 0
  return Math.min(100, Math.round((Number(center.current_occupancy || 0) / Number(center.capacity)) * 100))
}

async function loadCenters() {
  try {
    const params = { page_size: 200 }
    if (isMdrrmo.value && selectedBarangayId.value) params.barangay = selectedBarangayId.value
    const response = await evacuationCentersApi.listCenters(params)
    centers.value = listResults(response)
  } finally {
    isLoading.value = false
  }
}

async function loadBarangays() {
  isLoadingBarangays.value = true
  try {
    const response = await coreApi.listBarangays()
    barangays.value = response.data
  } finally {
    isLoadingBarangays.value = false
  }
}

async function openBarangay(barangay) {
  await router.push({ name: 'evacuation-centers', query: { barangay: barangay.barangay_id } })
}

async function chooseAnotherBarangay() {
  await router.push({ name: 'evacuation-centers' })
}

// The barangay choice lives in the URL, so the page can be linked/bookmarked.
watch(() => route.query.barangay, (value) => {
  const next = typeof value === 'string' ? value : ''
  if (next === selectedBarangayId.value) return
  selectedBarangayId.value = next
  if (next) loadCenters()
})

onMounted(async () => {
  if (isMdrrmo.value) await loadBarangays()
  if (isMdrrmo.value && !selectedBarangayId.value) {
    isLoading.value = false
    return
  }
  await loadCenters()
})
</script>

<style scoped>
/* Faint survey grid: reads as "no photo on file" without a placeholder image. */
.media-placeholder {
  background-image:
    linear-gradient(to right, rgba(18, 59, 90, 0.07) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(18, 59, 90, 0.07) 1px, transparent 1px);
  background-size: 16px 16px;
}
</style>
