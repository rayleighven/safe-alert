<template>
  <div class="space-y-6 pb-6">
    <AppPageHeader :title="map ? map.map_title : 'Map preview'" :description="map ? `Source: ${map.source} · Official hazard reference` : ''" :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Hazard Maps', to: '/hazard-maps' }, { label: 'Map preview' }]">
      <template #meta><AppBadge v-if="map" class="mt-2" :tone="hazardTone(map.hazard_type)">{{ map.hazard_type }}</AppBadge></template>
      <template #actions><AppButton to="/hazard-maps" variant="secondary" size="sm">← Back to maps</AppButton></template>
    </AppPageHeader>

    <AppSkeleton v-if="isLoading" height="24rem" role="status" aria-label="Loading hazard map" />

    <AppAlert v-else-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

    <template v-else-if="map">
      <!-- The map fills its own page: zoom, drag to pan, or open it full screen -->
      <section
        ref="previewSection"
        class="overflow-hidden rounded-lg border border-line bg-surface shadow-card"
        :class="isFullscreen ? 'flex h-screen w-screen flex-col rounded-none border-0 bg-ink' : ''"
      >
        <header class="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-3">
          <p class="text-xs font-bold uppercase tracking-wider text-ink-muted">Map preview</p>

          <div class="flex flex-wrap items-center gap-2">
            <div v-if="map.map_image" class="flex items-center gap-1 rounded-xl border border-line bg-sunken p-1">
              <button
                type="button"
                class="flex h-10 w-10 items-center justify-center rounded-md text-ink-secondary transition-colors hover:bg-surface hover:text-ink disabled:cursor-not-allowed disabled:text-line-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-[color:var(--sa-focus)]"
                aria-label="Zoom out"
                :disabled="zoom <= MIN_ZOOM"
                @click="zoomBy(-ZOOM_STEP)"
              >
                <span aria-hidden="true" class="text-lg leading-none">&minus;</span>
              </button>
              <span class="w-11 text-center text-[11px] font-bold tabular-nums text-ink-secondary">{{ zoomLabel }}</span>
              <button
                type="button"
                class="flex h-10 w-10 items-center justify-center rounded-md text-ink-secondary transition-colors hover:bg-surface hover:text-ink disabled:cursor-not-allowed disabled:text-line-strong focus-visible:outline focus-visible:outline-2 focus-visible:outline-[color:var(--sa-focus)]"
                aria-label="Zoom in"
                :disabled="zoom >= MAX_ZOOM"
                @click="zoomBy(ZOOM_STEP)"
              >
                <span aria-hidden="true" class="text-lg leading-none">+</span>
              </button>
              <button
                type="button"
                class="rounded-lg px-2 py-1 text-[11px] font-bold text-ink-muted transition-colors hover:bg-surface hover:text-ink"
                aria-label="Reset zoom"
                @click="resetZoom"
              >
                Reset
              </button>
            </div>

            <button
              v-if="map.map_image"
              type="button"
              class="flex h-11 w-11 items-center justify-center rounded-md text-ink-faint transition-colors hover:bg-sunken hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-[color:var(--sa-focus)]"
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

        <div
          class="relative flex flex-col items-center bg-ink/95 p-4"
          :class="isFullscreen ? 'min-h-0 flex-1' : ''"
        >
          <!-- Drag to pan, scroll/pinch to zoom, double-click to toggle -->
          <div
            v-if="map.map_image"
            ref="previewViewport"
            class="relative flex w-full select-none items-center justify-center overflow-hidden"
            :class="[
              isDragging ? 'cursor-grabbing' : 'cursor-grab',
              isFullscreen ? 'h-full min-h-0 flex-1' : 'h-[70vh]',
            ]"
            @wheel.prevent="onWheel"
            @pointerdown="startPan"
            @pointermove="movePan"
            @pointerup="endPan"
            @pointercancel="endPan"
            @dblclick="toggleZoom"
          >
            <MediaImage
              :src="map.map_image"
              :alt="`${map.map_title} high resolution map preview`"
              class="h-full w-full rounded-lg object-contain shadow-2xl ring-1 ring-white/10"
              :style="{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})` }"
              draggable="false"
            />
          </div>

          <div v-else class="my-8 max-w-md rounded-2xl bg-surface p-8 text-center shadow-xl">
            <div class="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-navy-soft text-navy">
              <svg class="h-7 w-7" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                <path stroke-linecap="round" stroke-linejoin="round" d="m9 18-6 3V6l6-3 6 3 6-3v15l-6 3-6-3Zm0-15v15m6-12v15" />
              </svg>
            </div>
            <h2 class="text-base font-bold text-ink">Map Graphic File Not Attached</h2>
            <p class="mt-1 text-xs leading-relaxed text-ink-muted">
              This entry is cataloged as a digital reference. You can launch the interactive GIS layer or visit the source repository.
            </p>
          </div>
        </div>
      </section>

      <AppCard>
        <p v-if="map.description" class="text-sm leading-relaxed text-ink-secondary">{{ map.description }}</p>
        <p v-else class="text-sm text-ink-faint">Official hazard boundary data verified for Baclayon, Bohol.</p>

        <div class="mt-4 flex flex-wrap items-center gap-2.5">
          <router-link
            v-if="hasNoahLayer"
            :to="{ name: 'hazard-map-interactive', params: { id: map.map_id } }"
            class="inline-flex items-center gap-2 rounded-xl bg-ok px-4 py-2 text-xs font-bold text-white shadow-sm transition-colors hover:bg-ok"
          >
            <span>Launch Interactive GIS Map</span>
            <span aria-hidden="true">&rarr;</span>
          </router-link>

          <a
            v-if="map.map_url"
            :href="map.map_url"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3.5 py-2 text-xs font-semibold text-ink-secondary transition-colors hover:bg-sunken hover:text-navy"
          >
            <span>Open External Link</span>
            <svg class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
              <path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
            </svg>
          </a>

          <router-link
            to="/hazard-maps"
            class="inline-flex items-center gap-2 rounded-xl border border-line px-4 py-2 text-xs font-semibold text-ink-secondary transition-colors hover:bg-sunken"
          >
            Back to Maps
          </router-link>
        </div>
      </AppCard>
    </template>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import * as mapsApi from '@/services/mapsApi'
import MediaImage from '@/components/MediaImage.vue'
import { NOAH_HAZARD_LAYERS } from '@/services/noahHazardLayers'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import AppAlert from '@/components/ui/AppAlert.vue'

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

function hazardTone(hazardType) {
  const tones = { Flood: 'info', 'Storm Surge': 'info', Landslide: 'ochre', Earthquake: 'danger' }
  return tones[hazardType] || 'neutral'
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
