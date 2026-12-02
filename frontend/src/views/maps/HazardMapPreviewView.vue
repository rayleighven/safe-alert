<template>
  <div class="space-y-6 pb-6">
    <header class="space-y-3">
      <nav class="flex items-center gap-2 text-xs font-semibold text-slate-500" aria-label="Breadcrumb">
        <router-link :to="{ name: 'dashboard' }" class="transition-colors hover:text-blue-600">SAFE-ALERT</router-link>
        <span class="text-slate-300" aria-hidden="true">/</span>
        <router-link to="/hazard-maps" class="transition-colors hover:text-blue-600">Hazard Maps</router-link>
        <span class="text-slate-300" aria-hidden="true">/</span>
        <span class="text-slate-800">Map preview</span>
      </nav>

      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-3">
            <span v-if="map" :class="hazardBadgeClass(map.hazard_type)" class="inline-flex shrink-0 items-center rounded-full px-2.5 py-0.5 text-xs font-bold">
              {{ map.hazard_type }}
            </span>
            <h1 class="truncate text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
              {{ map ? map.map_title : 'Map preview' }}
            </h1>
          </div>
          <p v-if="map" class="mt-1 text-xs font-medium text-slate-500 sm:text-sm">
            Source: {{ map.source }} &middot; Official Hazard Reference
          </p>
        </div>
        <router-link
          to="/hazard-maps"
          class="inline-flex min-h-10 shrink-0 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-xs transition-colors hover:bg-slate-50"
        >
          &larr; Back to Maps
        </router-link>
      </div>
    </header>

    <div v-if="isLoading" class="rounded-2xl border border-slate-200/80 bg-white p-12 text-center shadow-card">
      <div class="inline-flex h-10 w-10 animate-spin items-center justify-center rounded-full border-2 border-blue-600 border-t-transparent text-blue-600" />
      <p class="mt-4 text-xs font-semibold uppercase tracking-wider text-slate-400">Loading hazard map...</p>
    </div>

    <div v-else-if="errorMessage" class="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700" role="alert">
      {{ errorMessage }}
    </div>

    <template v-else-if="map">
      <!-- The map fills its own page: zoom, drag to pan, or open it full screen -->
      <section ref="previewSection" class="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-card">
        <header class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
          <p class="text-xs font-bold uppercase tracking-wider text-slate-500">Map preview</p>

          <div class="flex flex-wrap items-center gap-2">
            <div v-if="map.map_image" class="flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 p-1">
              <button
                type="button"
                class="flex h-7 w-7 items-center justify-center rounded-lg text-slate-600 transition-colors hover:bg-white hover:text-slate-900 disabled:cursor-not-allowed disabled:text-slate-300"
                aria-label="Zoom out"
                :disabled="zoom <= MIN_ZOOM"
                @click="zoomBy(-ZOOM_STEP)"
              >
                <span aria-hidden="true" class="text-lg leading-none">&minus;</span>
              </button>
              <span class="w-11 text-center text-[11px] font-bold tabular-nums text-slate-600">{{ zoomLabel }}</span>
              <button
                type="button"
                class="flex h-7 w-7 items-center justify-center rounded-lg text-slate-600 transition-colors hover:bg-white hover:text-slate-900 disabled:cursor-not-allowed disabled:text-slate-300"
                aria-label="Zoom in"
                :disabled="zoom >= MAX_ZOOM"
                @click="zoomBy(ZOOM_STEP)"
              >
                <span aria-hidden="true" class="text-lg leading-none">+</span>
              </button>
              <button
                type="button"
                class="rounded-lg px-2 py-1 text-[11px] font-bold text-slate-500 transition-colors hover:bg-white hover:text-slate-900"
                aria-label="Reset zoom"
                @click="resetZoom"
              >
                Reset
              </button>
            </div>

            <button
              v-if="map.map_image"
              type="button"
              class="flex h-9 w-9 items-center justify-center rounded-xl text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-800"
              :aria-label="isFullscreen ? 'Exit full screen' : 'View full screen'"
              @click="toggleFullscreen"
            >
              <svg v-if="isFullscreen" class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M9 3H5a2 2 0 0 0-2 2v4m18 0V5a2 2 0 0 0-2-2h-4M3 15v4a2 2 0 0 0 2 2h4m10-6v4a2 2 0 0 1-2 2h-4" />
              </svg>
              <svg v-else class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                <path stroke-linecap="round" stroke-linejoin="round" d="M4 9V4h5M20 9V4h-5M4 15v5h5m10-5v5h-5" />
              </svg>
            </button>
          </div>
        </header>

        <div class="relative flex flex-col items-center bg-slate-900/95 p-4">
          <!-- Drag to pan, scroll/pinch to zoom, double-click to toggle -->
          <div
            v-if="map.map_image"
            ref="previewViewport"
            class="relative flex h-[70vh] w-full select-none items-center justify-center overflow-hidden"
            :class="isDragging ? 'cursor-grabbing' : 'cursor-grab'"
            @wheel.prevent="onWheel"
            @pointerdown="startPan"
            @pointermove="movePan"
            @pointerup="endPan"
            @pointercancel="endPan"
            @dblclick="toggleZoom"
          >
            <img
              :src="map.map_image"
              :alt="`${map.map_title} high resolution map preview`"
              class="h-full w-full rounded-lg object-contain shadow-2xl ring-1 ring-white/10"
              :style="{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})` }"
              draggable="false"
            />
          </div>

          <div v-else class="my-8 max-w-md rounded-2xl bg-white p-8 text-center shadow-xl">
            <div class="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
              <svg class="h-7 w-7" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                <path stroke-linecap="round" stroke-linejoin="round" d="m9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15" />
              </svg>
            </div>
            <h2 class="text-base font-bold text-slate-900">Map Graphic File Not Attached</h2>
            <p class="mt-1 text-xs leading-relaxed text-slate-500">
              This entry is cataloged as a digital reference. You can launch the interactive GIS layer or visit the source repository.
            </p>
          </div>

          <div class="mt-3 flex items-center gap-4 rounded-full border border-white/10 bg-slate-900/80 px-4 py-1.5 text-xs text-white shadow-lg">
            <span class="text-[11px] font-bold uppercase tracking-wider text-slate-300">Severity:</span>
            <span class="flex items-center gap-1.5 font-medium"><span class="h-2.5 w-2.5 rounded-sm bg-[#facc15]" /> Low</span>
            <span class="flex items-center gap-1.5 font-medium"><span class="h-2.5 w-2.5 rounded-sm bg-[#fb923c]" /> Medium</span>
            <span class="flex items-center gap-1.5 font-medium"><span class="h-2.5 w-2.5 rounded-sm bg-[#ef4444]" /> High</span>
          </div>
        </div>
      </section>

      <section class="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card">
        <p v-if="map.description" class="text-sm leading-relaxed text-slate-600">{{ map.description }}</p>
        <p v-else class="text-sm text-slate-400">Official hazard boundary data verified for Baclayon, Bohol.</p>

        <div class="mt-4 flex flex-wrap items-center gap-2.5">
          <router-link
            v-if="hasNoahLayer"
            :to="{ name: 'hazard-map-interactive', params: { id: map.map_id } }"
            class="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-sm transition-colors hover:bg-emerald-700"
          >
            <span>Launch Interactive GIS Map</span>
            <span aria-hidden="true">&rarr;</span>
          </router-link>

          <a
            v-if="map.map_url"
            :href="map.map_url"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 hover:text-blue-600"
          >
            <span>Open External Link</span>
            <svg class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
              <path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
            </svg>
          </a>

          <router-link
            to="/hazard-maps"
            class="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50"
          >
            Back to Maps
          </router-link>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import * as mapsApi from '@/services/mapsApi'
import { NOAH_HAZARD_LAYERS } from '@/services/noahHazardLayers'

const route = useRoute()

const map = ref(null)
const isLoading = ref(true)
const errorMessage = ref('')

const MIN_ZOOM = 0.5
const MAX_ZOOM = 4
const ZOOM_STEP = 0.25
const previewSection = ref(null)
const previewViewport = ref(null)
const zoom = ref(1)
const pan = reactive({ x: 0, y: 0 })
const isFullscreen = ref(false)
const isDragging = ref(false)
const zoomLabel = computed(() => `${Math.round(zoom.value * 100)}%`)
const hasNoahLayer = computed(
  () => map.value?.source === 'Project NOAH' && Boolean(NOAH_HAZARD_LAYERS[map.value?.hazard_type]),
)
let panStart = null

function hazardBadgeClass(hazardType) {
  const classes = {
    Flood: 'bg-blue-100 text-blue-800',
    'Storm Surge': 'bg-cyan-100 text-cyan-800',
    Landslide: 'bg-amber-100 text-amber-800',
    Earthquake: 'bg-red-100 text-red-800',
  }
  return classes[hazardType] || 'bg-slate-100 text-slate-700'
}

function clampZoom(value) {
  return Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Math.round(value * 100) / 100))
}

function zoomBy(step) {
  zoom.value = clampZoom(zoom.value + step)
}

function resetZoom() {
  zoom.value = 1
  pan.x = 0
  pan.y = 0
}

function toggleZoom() {
  if (zoom.value > 1) {
    resetZoom()
  } else {
    zoom.value = 2
  }
}

function onWheel(event) {
  zoomBy(event.deltaY < 0 ? ZOOM_STEP : -ZOOM_STEP)
}

function startPan(event) {
  if (event.button !== 0) return
  isDragging.value = true
  panStart = { x: event.clientX - pan.x, y: event.clientY - pan.y }
  event.currentTarget.setPointerCapture?.(event.pointerId)
}

function movePan(event) {
  if (!panStart) return
  pan.x = event.clientX - panStart.x
  pan.y = event.clientY - panStart.y
}

function endPan(event) {
  isDragging.value = false
  panStart = null
  if (event?.currentTarget?.hasPointerCapture?.(event.pointerId)) {
    event.currentTarget.releasePointerCapture(event.pointerId)
  }
}

async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) {
      await document.exitFullscreen()
    } else {
      await previewSection.value?.requestFullscreen()
    }
  } catch {
    // Some browsers refuse full screen; the page itself still works.
  }
}

function syncFullscreen() {
  isFullscreen.value = Boolean(document.fullscreenElement)
}

function handleKeydown(event) {
  if (event.key === 'Escape') return // the browser leaves full screen on its own
  if (event.key === '+' || event.key === '=') {
    zoomBy(ZOOM_STEP)
  } else if (event.key === '-' || event.key === '_') {
    zoomBy(-ZOOM_STEP)
  } else if (event.key === '0') {
    resetZoom()
  }
}

async function loadMap() {
  try {
    const response = await mapsApi.getHazardMap(route.params.id)
    map.value = response.data
  } catch {
    errorMessage.value = 'This hazard map could not be loaded. It may have been archived.'
  } finally {
    isLoading.value = false
  }
}

onMounted(async () => {
  window.addEventListener('keydown', handleKeydown)
  document.addEventListener('fullscreenchange', syncFullscreen)
  await loadMap()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  document.removeEventListener('fullscreenchange', syncFullscreen)
  if (document.fullscreenElement) document.exitFullscreen?.()
})
</script>
