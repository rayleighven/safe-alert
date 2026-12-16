<template>
  <div class="min-w-0 space-y-6 pb-6">
    <AppPageHeader title="Hazard exposure maps" description="Browse official hazard sources and clearly labeled synthetic maps for interface testing." :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Hazard Maps' }]">
      <template #actions>
        <AppButton v-if="canManageMaps" to="/hazard-maps/new" size="sm">
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
          </svg>
          <span>New Map Reference</span>
        </AppButton>
      </template>
    </AppPageHeader>

    <!-- Project NOAH built-in hazard layers: always available, no map record needed -->
    <AppCard as="section" padding="lg" aria-labelledby="noah-section-title">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="noah-section-title" class="text-base font-bold text-ink">Project NOAH Hazard Maps</h2>
          <p class="mt-0.5 text-xs text-ink-muted">
            Official flood, landslide, debris flow and storm surge layers from the UP Resilience Institute, opened straight in the interactive map.
          </p>
        </div>
        <AppButton :href="NOAH_WEBSITE_URL" target="_blank" rel="noopener noreferrer" variant="secondary" size="sm">
          <span>Project NOAH website</span>
          <span aria-hidden="true">&nearr;</span>
        </AppButton>
      </div>

      <div class="mt-4 grid gap-3 sm:grid-cols-2">
        <router-link
          v-for="hazardType in NOAH_HAZARD_TYPE_LIST"
          :key="hazardType"
          :to="{ name: 'hazard-map-noah', params: { hazard: hazardSlug(hazardType) } }"
          class="group flex items-center justify-between gap-3 rounded-xl border border-line bg-sunken/60 px-4 py-3.5 transition-colors hover:border-navy-line hover:bg-navy-soft/50"
        >
          <span>
            <span class="block text-sm font-bold text-ink group-hover:text-navy">{{ hazardType }}</span>
            <span class="mt-0.5 block text-xs text-ink-muted">
              {{ NOAH_HAZARD_LAYERS[hazardType].length }} layer(s) &middot; interactive map
            </span>
          </span>
          <span aria-hidden="true" class="text-lg font-bold text-ink-faint group-hover:text-navy">&rarr;</span>
        </router-link>
      </div>
    </AppCard>

    <!-- MDRRMO Officer: pick a barangay before any maps are listed -->
    <AppCard v-if="isMdrrmo && !selectedBarangayId">
      <h2 class="text-base font-bold text-ink">Choose a barangay</h2>
      <p class="mt-1 text-xs text-ink-muted">Hazard maps are grouped by barangay. Pick one to open its list.</p>
      <div v-if="isLoadingBarangays" class="mt-5 text-xs font-semibold uppercase tracking-wider text-ink-faint">Loading barangays...</div>
      <div v-else class="mt-5 grid gap-3 sm:grid-cols-2">
        <button
          v-for="barangay in barangays"
          :key="barangay.barangay_id"
          type="button"
          class="group flex items-center justify-between gap-3 rounded-xl border border-line bg-sunken/60 px-4 py-4 text-left transition-colors hover:border-navy-line hover:bg-navy-soft/50"
          @click="openBarangay(barangay)"
        >
          <span>
            <span class="block text-sm font-bold text-ink group-hover:text-navy">{{ barangay.name }}</span>
            <span class="mt-0.5 block text-xs text-ink-muted">{{ barangay.municipality }}, {{ barangay.province }}</span>
          </span>
          <span aria-hidden="true" class="text-lg font-bold text-ink-faint group-hover:text-navy">&rarr;</span>
        </button>
      </div>
      <p v-if="!isLoadingBarangays && barangays.length === 0" class="mt-4 text-xs text-ink-muted">No barangays are registered yet.</p>
    </AppCard>

    <template v-else>
    <!-- Scoped view: which barangay is open -->
    <div v-if="isMdrrmo" class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-navy-line bg-navy-soft/60 px-4 py-3 text-xs font-bold text-navy">
      <span>{{ selectedBarangayName || 'Selected barangay' }}</span>
      <button type="button" class="font-semibold text-navy underline underline-offset-2 hover:text-navy" @click="chooseAnotherBarangay">Change barangay</button>
    </div>

    <!-- Loading State -->
    <div v-if="isLoading" class="space-y-4" role="status" aria-label="Loading hazard maps">
      <AppSkeleton v-for="index in 3" :key="index" height="12rem" />
    </div>

    <!-- Empty State -->
    <AppEmptyState v-else-if="maps.length === 0" title="No hazard maps cataloged" description="Official and synthetic hazard map references will appear here once registered." />

    <!-- Hazard Maps Grid -->
    <div v-else class="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
      <AppCard
        as="article"
        v-for="map in maps"
        :key="map.map_id"
        class="group flex flex-col justify-between overflow-hidden p-5"
      >
        <div>
          <!-- Clickable Image Thumbnail with Preview Hover Cue -->
          <div
            v-if="map.map_image"
            class="group/thumb relative -mx-5 -mt-5 mb-4 overflow-hidden border-b border-line bg-sunken cursor-pointer"
            title="Click to preview full map"
            tabindex="0"
            @click="openPreview(map)"
            @keydown.enter="openPreview(map)"
          >
            <MediaImage
              :src="map.map_image"
              :alt="`${map.map_title} image`"
              class="h-48 w-full object-cover transition-transform duration-300 group-hover/thumb:scale-105"
            />
            <div class="absolute inset-0 bg-ink/40 opacity-0 group-hover/thumb:opacity-100 transition-opacity flex items-center justify-center gap-2 text-white font-bold text-xs backdrop-blur-2xs">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
                <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
              </svg>
              <span>Click to Preview Full Map</span>
            </div>
          </div>

          <!-- Title & Hazard Badge -->
          <div class="flex items-start justify-between gap-3 mb-2">
            <h3 class="min-w-0 break-words text-base font-bold text-ink transition-colors group-hover:text-navy">{{ map.map_title }}</h3>
            <AppBadge :tone="hazardTone(map.hazard_type)">
              {{ map.hazard_type }}
            </AppBadge>
          </div>

          <p v-if="map.description" class="text-xs sm:text-sm text-ink-secondary mb-3 leading-relaxed line-clamp-3">{{ map.description }}</p>
          <p class="text-[11px] font-medium text-ink-faint mb-4">Source: {{ map.source }}</p>
        </div>

        <!-- Card Actions Row -->
        <div class="flex items-center justify-between border-t border-line pt-3 text-xs gap-2 flex-wrap">
          <div class="flex items-center gap-2 flex-wrap">
            <!-- Preview Button -->
            <button
              type="button"
              class="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3 py-1.5 font-semibold text-ink-secondary shadow-xs hover:border-line-strong hover:bg-sunken hover:text-navy transition-all"
              @click="openPreview(map)"
            >
              <svg class="h-3.5 w-3.5 text-ink-muted" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
                <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
              </svg>
              <span>Preview</span>
            </button>

            <!-- Interactive Map Link -->
            <router-link
              v-if="map.source === 'Project NOAH' && NOAH_HAZARD_LAYERS[map.hazard_type]"
              :to="{ name: 'hazard-map-interactive', params: { id: map.map_id } }"
              class="sa-tap-inline inline-flex items-center gap-1.5 rounded-xl bg-ok-soft px-3 py-1.5 font-bold text-ok transition-colors hover:bg-ok-soft"
            >
              <span>Interactive Map &rarr;</span>
            </router-link>

            <!-- External URL Link -->
            <a
              v-else-if="map.map_url"
              :href="map.map_url"
              target="_blank"
              rel="noopener noreferrer"
              class="sa-tap-inline inline-flex items-center gap-1.5 rounded-xl border border-line px-3 py-1.5 font-semibold text-ink-secondary transition-colors hover:bg-sunken hover:text-navy"
            >
              <span>Open Resource</span>
              <svg class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor">
                <path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
                <path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
              </svg>
            </a>
          </div>

          <!-- Admin Controls -->
          <div v-if="canManageMaps" class="flex items-center gap-2.5">
            <router-link :to="{ name: 'hazard-map-edit', params: { id: map.map_id } }" class="sa-tap-inline font-medium text-ink-muted hover:text-navy">
              Edit
            </router-link>
            <button v-if="isSecretary" type="button" @click="handleArchive(map.map_id)" class="font-medium text-ink-faint hover:text-danger">
              Archive
            </button>
          </div>
        </div>
      </AppCard>
    </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import MediaImage from '@/components/MediaImage.vue'
import * as coreApi from '@/services/coreApi'
import * as mapsApi from '@/services/mapsApi'
import { listResults } from '@/services/api'
import { confirmAction } from '@/services/confirm'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import AppEmptyState from '@/components/ui/AppEmptyState.vue'
import {
  NOAH_HAZARD_LAYERS,
  NOAH_HAZARD_TYPE_LIST,
  NOAH_WEBSITE_URL,
  hazardSlug,
} from '@/services/noahHazardLayers'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const maps = ref([])
const isLoading = ref(true)

// The MDRRMO Officer covers both barangays, so the page asks which one to open.
const isMdrrmo = computed(() => authStore.user?.role === 'MDRRMO Officer')
const barangays = ref([])
const isLoadingBarangays = ref(false)
const selectedBarangayId = ref(typeof route.query.barangay === 'string' ? route.query.barangay : '')
const selectedBarangayName = computed(() => barangays.value.find((barangay) => barangay.barangay_id === selectedBarangayId.value)?.name || '')

const isSecretary = computed(() => authStore.user?.role === 'Barangay Secretary')
// The Secretary and the BDRRMC Chairperson keep the hazard maps current.
const canManageMaps = computed(() => ['Barangay Secretary', 'BDRRMC Chairperson'].includes(authStore.user?.role))

// The map opens on its own page (see HazardMapPreviewView) rather than in an
// overlay, so it gets the full width and its own zoom/pan/full-screen controls.
function openPreview(map) {
  router.push({ name: 'hazard-map-preview', params: { id: map.map_id } })
}

function hazardTone(hazardType) {
  const tones = { Flood: 'info', 'Storm Surge': 'info', Landslide: 'ochre', Earthquake: 'danger' }
  return tones[hazardType] || 'neutral'
}

async function loadMaps() {
  isLoading.value = true
  try {
    const params = { page_size: 200 }
    if (isMdrrmo.value && selectedBarangayId.value) params.barangay = selectedBarangayId.value
    const response = await mapsApi.listHazardMaps(params)
    maps.value = listResults(response)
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
  await router.push({ name: 'hazard-maps', query: { barangay: barangay.barangay_id } })
}

async function chooseAnotherBarangay() {
  await router.push({ name: 'hazard-maps' })
}

// The barangay choice lives in the URL, so the page can be linked/bookmarked.
watch(() => route.query.barangay, (value) => {
  const next = typeof value === 'string' ? value : ''
  if (next === selectedBarangayId.value) return
  selectedBarangayId.value = next
  if (next) loadMaps()
})

onMounted(async () => {
  if (isMdrrmo.value) await loadBarangays()
  if (isMdrrmo.value && !selectedBarangayId.value) {
    isLoading.value = false
    return
  }
  await loadMaps()
})

async function handleArchive(mapId) {
  const confirmed = await confirmAction({
    title: 'Archive hazard map?',
    message: 'This hazard map reference will move to Archives and can be restored later.',
    confirmLabel: 'Archive',
  })
  if (!confirmed) return
  await mapsApi.archiveHazardMap(mapId)
  await loadMaps()
}
</script>
