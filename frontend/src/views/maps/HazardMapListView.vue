<template>
  <div class="space-y-6 pb-6 max-w-5xl">
    <!-- Breadcrumb & Header -->
    <header class="space-y-3">
      <nav class="flex items-center gap-2 text-xs font-semibold text-slate-500" aria-label="Breadcrumb">
        <router-link :to="{ name: 'dashboard' }" class="transition-colors hover:text-blue-600">SAFE-ALERT</router-link>
        <span class="text-slate-300" aria-hidden="true">/</span>
        <span class="text-slate-800">Hazard Maps</span>
      </nav>

      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 class="text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">Hazard Exposure Maps</h1>
          <p class="mt-1 text-xs sm:text-sm font-medium text-slate-500">
            Browse official hazard sources and clearly labeled synthetic maps for interface testing.
          </p>
        </div>
        <router-link
          v-if="canManageMaps"
          to="/hazard-maps/new"
          class="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition-all hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
        >
          <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" />
          </svg>
          <span>New Map Reference</span>
        </router-link>
      </div>
    </header>

    <!-- Project NOAH built-in hazard layers: always available, no map record needed -->
    <section class="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card sm:p-6" aria-labelledby="noah-section-title">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="noah-section-title" class="text-base font-bold text-slate-900">Project NOAH Hazard Maps</h2>
          <p class="mt-0.5 text-xs text-slate-500">
            Official flood, landslide, debris flow and storm surge layers from the UP Resilience Institute, opened straight in the interactive map.
          </p>
        </div>
        <a
          :href="NOAH_WEBSITE_URL"
          target="_blank"
          rel="noopener noreferrer"
          class="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-xs transition-colors hover:bg-slate-50"
        >
          <span>Project NOAH website</span>
          <span aria-hidden="true">&nearr;</span>
        </a>
      </div>

      <div class="mt-4 grid gap-3 sm:grid-cols-2">
        <router-link
          v-for="hazardType in NOAH_HAZARD_TYPE_LIST"
          :key="hazardType"
          :to="{ name: 'hazard-map-noah', params: { hazard: hazardSlug(hazardType) } }"
          class="group flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3.5 transition-colors hover:border-blue-300 hover:bg-blue-50/50"
        >
          <span>
            <span class="block text-sm font-bold text-slate-900 group-hover:text-blue-700">{{ hazardType }}</span>
            <span class="mt-0.5 block text-xs text-slate-500">
              {{ NOAH_HAZARD_LAYERS[hazardType].length }} layer(s) &middot; interactive map
            </span>
          </span>
          <span aria-hidden="true" class="text-lg font-bold text-slate-400 group-hover:text-blue-600">&rarr;</span>
        </router-link>
      </div>
    </section>

    <!-- MDRRMO Officer: pick a barangay before any maps are listed -->
    <section v-if="isMdrrmo && !selectedBarangayId" class="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card">
      <h2 class="text-base font-bold text-slate-900">Choose a barangay</h2>
      <p class="mt-1 text-xs text-slate-500">Hazard maps are grouped by barangay. Pick one to open its list.</p>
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
    </section>

    <template v-else>
    <!-- Scoped view: which barangay is open -->
    <div v-if="isMdrrmo" class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-blue-200 bg-blue-50/60 px-4 py-3 text-xs font-bold text-blue-900">
      <span>{{ selectedBarangayName || 'Selected barangay' }}</span>
      <button type="button" class="font-semibold text-blue-700 underline underline-offset-2 hover:text-blue-900" @click="chooseAnotherBarangay">Change barangay</button>
    </div>

    <!-- Loading State -->
    <div v-if="isLoading" class="rounded-2xl border border-slate-200/80 bg-white p-12 text-center shadow-card">
      <div class="inline-flex h-10 w-10 animate-spin items-center justify-center rounded-full border-2 border-blue-600 border-t-transparent text-blue-600" />
      <p class="mt-4 text-xs font-semibold uppercase tracking-wider text-slate-400">Loading hazard maps...</p>
    </div>

    <!-- Empty State -->
    <div v-else-if="maps.length === 0" class="rounded-2xl border border-slate-200/80 bg-white p-12 text-center shadow-card">
      <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
        <svg class="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
          <path stroke-linecap="round" stroke-linejoin="round" d="m9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15" />
        </svg>
      </div>
      <h3 class="mt-4 text-sm font-bold text-slate-800">No hazard maps cataloged</h3>
      <p class="mt-1 text-xs text-slate-500">Official and synthetic hazard map references will appear here once registered.</p>
    </div>

    <!-- Grouped Maps by Hazard Type -->
    <div v-else class="space-y-8">
      <section v-for="group in groupedMaps" :key="group.hazardType" class="space-y-4">
        <div class="flex items-center gap-2.5 border-b border-slate-200/70 pb-2.5">
          <span :class="hazardDotClass(group.hazardType)" class="h-2.5 w-2.5 rounded-full ring-2 ring-white shadow-xs" />
          <h2 class="text-xs font-bold uppercase tracking-wider text-slate-700">{{ group.hazardType }} Hazard Maps</h2>
          <span class="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-500">{{ group.maps.length }}</span>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
          <article
            v-for="map in group.maps"
            :key="map.map_id"
            class="group flex flex-col justify-between overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card transition-all duration-200 hover:border-slate-300 hover:shadow-card-hover"
          >
            <div>
              <!-- Clickable Image Thumbnail with Preview Hover Cue -->
              <div
                v-if="map.map_image"
                class="group/thumb relative -mx-5 -mt-5 mb-4 overflow-hidden border-b border-slate-100 bg-slate-100 cursor-pointer"
                title="Click to preview full map"
                tabindex="0"
                @click="openPreview(map)"
                @keydown.enter="openPreview(map)"
              >
                <img
                  :src="map.map_image"
                  :alt="`${map.map_title} image`"
                  class="h-48 w-full object-cover transition-transform duration-300 group-hover/thumb:scale-105"
                />
                <div class="absolute inset-0 bg-slate-900/40 opacity-0 group-hover/thumb:opacity-100 transition-opacity flex items-center justify-center gap-2 text-white font-bold text-xs backdrop-blur-2xs">
                  <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
                    <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
                  </svg>
                  <span>Click to Preview Full Map</span>
                </div>
              </div>

              <!-- Title & Hazard Badge -->
              <div class="flex items-start justify-between gap-3 mb-2">
                <h3 class="text-base font-bold text-slate-900 group-hover:text-blue-600 transition-colors">{{ map.map_title }}</h3>
                <span :class="hazardBadgeClass(map.hazard_type)" class="inline-flex shrink-0 items-center rounded-full px-2.5 py-0.5 text-[11px] font-bold">
                  {{ map.hazard_type }}
                </span>
              </div>

              <p v-if="map.description" class="text-xs sm:text-sm text-slate-600 mb-3 leading-relaxed line-clamp-3">{{ map.description }}</p>
              <p class="text-[11px] font-medium text-slate-400 mb-4">Source: {{ map.source }}</p>
            </div>

            <!-- Card Actions Row -->
            <div class="flex items-center justify-between border-t border-slate-100 pt-3 text-xs gap-2 flex-wrap">
              <div class="flex items-center gap-2 flex-wrap">
                <!-- Preview Button -->
                <button
                  type="button"
                  class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 font-semibold text-slate-700 shadow-xs hover:border-slate-300 hover:bg-slate-50 hover:text-blue-600 transition-all"
                  @click="openPreview(map)"
                >
                  <svg class="h-3.5 w-3.5 text-slate-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" />
                    <path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
                  </svg>
                  <span>Preview</span>
                </button>

                <!-- Interactive Map Link -->
                <router-link
                  v-if="map.source === 'Project NOAH' && NOAH_HAZARD_LAYERS[map.hazard_type]"
                  :to="{ name: 'hazard-map-interactive', params: { id: map.map_id } }"
                  class="inline-flex items-center gap-1.5 rounded-xl bg-emerald-50 px-3 py-1.5 font-bold text-emerald-700 hover:bg-emerald-100 transition-colors"
                >
                  <span>Interactive Map â†’</span>
                </router-link>

                <!-- External URL Link -->
                <a
                  v-else-if="map.map_url"
                  :href="map.map_url"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 font-semibold text-slate-700 hover:bg-slate-50 hover:text-blue-600 transition-colors"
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
                <router-link :to="{ name: 'hazard-map-edit', params: { id: map.map_id } }" class="font-medium text-slate-500 hover:text-blue-600">
                  Edit
                </router-link>
                <button v-if="isSecretary" type="button" @click="handleArchive(map.map_id)" class="font-medium text-slate-400 hover:text-red-600">
                  Archive
                </button>
              </div>
            </div>
          </article>
        </div>
      </section>
    </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as coreApi from '@/services/coreApi'
import * as mapsApi from '@/services/mapsApi'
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

const HAZARD_ORDER = ['Flood', 'Storm Surge', 'Landslide', 'Earthquake', 'Other']

const groupedMaps = computed(() => {
  return HAZARD_ORDER.map((hazardType) => ({
    hazardType,
    maps: maps.value.filter((m) => m.hazard_type === hazardType),
  })).filter((group) => group.maps.length > 0)
})

// The map opens on its own page (see HazardMapPreviewView) rather than in an
// overlay, so it gets the full width and its own zoom/pan/full-screen controls.
function openPreview(map) {
  router.push({ name: 'hazard-map-preview', params: { id: map.map_id } })
}

function hazardBadgeClass(hazardType) {
  const map = {
    Flood: 'bg-blue-100 text-blue-800',
    'Storm Surge': 'bg-cyan-100 text-cyan-800',
    Landslide: 'bg-amber-100 text-amber-800',
    Earthquake: 'bg-red-100 text-red-800',
  }
  return map[hazardType] || 'bg-slate-100 text-slate-700'
}

function hazardDotClass(hazardType) {
  const map = {
    Flood: 'bg-blue-500',
    'Storm Surge': 'bg-cyan-500',
    Landslide: 'bg-amber-500',
    Earthquake: 'bg-red-500',
  }
  return map[hazardType] || 'bg-slate-400'
}

async function loadMaps() {
  isLoading.value = true
  try {
    const params = isMdrrmo.value && selectedBarangayId.value ? { barangay: selectedBarangayId.value } : undefined
    const response = await mapsApi.listHazardMaps(params)
    maps.value = response.data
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
  if (!window.confirm('Archive this hazard map reference?')) return
  await mapsApi.archiveHazardMap(mapId)
  await loadMaps()
}
</script>
