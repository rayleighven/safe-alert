<template>
  <div class="min-w-0 space-y-6 pb-6">
    <AppPageHeader :title="hazardMap ? hazardMap.map_title : 'Interactive hazard map'" :description="locationLabel" :breadcrumb="[{ label: 'SAFE-ALERT', to: { name: 'dashboard' } }, { label: 'Hazard Maps', to: '/hazard-maps' }, { label: isNoahMode ? 'Project NOAH' : 'Interactive GIS' }]">
      <template #actions>
          <AppButton
            v-if="isNoahMode || hazardMap?.source === 'Project NOAH'"
            :href="NOAH_WEBSITE_URL"
            target="_blank"
            rel="noopener noreferrer"
            variant="secondary"
            size="sm"
          >
            <span>Project NOAH website</span>
            <span aria-hidden="true">&nearr;</span>
          </AppButton>
          <AppButton to="/hazard-maps" variant="secondary" size="sm">
            ← Back to Maps
          </AppButton>
      </template>
    </AppPageHeader>

      <AppSkeleton v-if="isLoading" height="4rem" role="status" aria-label="Loading interactive map" />
      <AppAlert v-if="errorMessage" tone="danger">{{ errorMessage }}</AppAlert>

      <!--
        v-show (not v-if) so this stays mounted in the DOM the whole time —
        `mapContainer` below must already be a real element the moment
        onMounted() runs, since that's where the MapLibre map is constructed.
      -->
      <AppCard v-show="!isLoading && !errorMessage" class="p-5">
        <div class="flex items-center gap-3 flex-wrap mb-3">
          <span class="text-sm font-semibold text-ink-secondary">Hazard: {{ selectedHazardType }}</span>

          <button
            v-for="layer in layerOptions"
            v-show="layerOptions.length > 1"
            :key="layer.id"
            type="button"
            @click="activeLayerId = layer.id"
            :class="activeLayerId === layer.id ? 'bg-navy text-white' : 'bg-surface text-ink-secondary border border-line-strong hover:bg-sunken'"
            class="min-h-10 px-3 rounded-md text-sm font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
          >
            {{ layer.label }}
          </button>
        </div>

        <!-- Base map and 3D controls: Street is the default, imagery and terrain are opt-in -->
        <div class="flex items-center gap-x-4 gap-y-2 flex-wrap mb-3">
          <div class="flex items-center gap-2">
            <span class="text-xs font-bold uppercase tracking-wider text-ink-muted">Base map</span>
            <button
              v-for="basemapOption in MAP_BASEMAP_LIST"
              :key="basemapOption.id"
              type="button"
              :disabled="basemapOption.id === 'satellite' && satelliteFailed"
              :title="basemapOption.id === 'satellite' && satelliteFailed ? 'Satellite imagery is unavailable right now.' : basemapOption.description"
              :class="activeBasemapId === basemapOption.id
                ? 'bg-navy-chrome text-white'
                : 'bg-surface text-ink-secondary border border-line-strong hover:bg-sunken disabled:cursor-not-allowed disabled:border-line disabled:text-line-strong disabled:hover:bg-surface'"
              class="min-h-10 px-3 rounded-md text-sm font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              @click="setBasemap(basemapOption.id)"
            >
              {{ basemapOption.label }}
            </button>
          </div>

          <div class="flex items-center gap-2">
            <span class="text-xs font-bold uppercase tracking-wider text-ink-muted">3D</span>
            <button
              type="button"
              :aria-pressed="terrainEnabled"
              :class="terrainEnabled ? 'bg-ok text-white' : 'bg-surface text-ink-secondary border border-line-strong hover:bg-sunken'"
              class="min-h-10 px-3 rounded-md text-sm font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--sa-focus)]"
              @click="toggleTerrain"
            >
              Terrain
            </button>
          </div>

          <span class="text-xs text-ink-faint">Right-drag to tilt and rotate; the compass resets north.</span>
        </div>

        <p v-if="basemapNote" class="mb-3 rounded-lg bg-ochre-soft px-3 py-2 text-xs text-ochre-strong" role="status">
          {{ basemapNote }}
        </p>

        <p v-if="!layerOptions.length" class="mb-3 rounded-lg bg-ochre-soft px-3 py-2 text-sm text-ochre-strong">
          No built-in Project NOAH interactive layer is configured for this hazard type.
        </p>

        <div ref="mapContainer" class="h-[520px] w-full rounded-lg overflow-hidden border border-line"></div>

        <div class="flex items-center gap-2 mt-3 text-sm">
          <span class="font-medium text-ink-secondary">Severity at this location:</span>
          <span v-if="severityLoading" class="text-ink-faint">Checking&hellip;</span>
          <span v-else-if="severityError" class="text-danger">{{ severityError }}</span>
          <span v-else-if="!severityLevel" class="text-ink-muted">No mapped hazard at this location.</span>
          <AppBadge v-else :tone="severityTone(severityLevel)" dot>
            {{ HAZARD_SEVERITY_LABELS[severityLevel] }}
          </AppBadge>
        </div>

        <div class="flex items-center gap-4 mt-2 text-xs text-ink-secondary">
          <span class="font-medium">Hazard Level:</span>
          <span class="flex items-center gap-1"><span aria-hidden="true" class="inline-block h-3 w-3 rounded-sm bg-severity-low"></span> Low</span>
          <span class="flex items-center gap-1"><span aria-hidden="true" class="inline-block h-3 w-3 rounded-sm bg-severity-moderate"></span> Medium</span>
          <span class="flex items-center gap-1"><span aria-hidden="true" class="inline-block h-3 w-3 rounded-sm bg-severity-high"></span> High</span>
        </div>

        <p v-if="activeBasemapId === 'satellite'" class="text-xs text-ink-muted mt-1">
          Hazard levels are drawn as translucent tints over the satellite image &mdash; the tint's colour is the level, not the imagery.
        </p>

        <p class="text-xs text-ink-faint mt-4 leading-relaxed">
          Hazard data &copy; <a href="https://noah.up.edu.ph" target="_blank" rel="noopener noreferrer" class="underline">Project NOAH</a>,
          UP Resilience Institute, republished by
          <a href="https://huggingface.co/datasets/bettergovph/project-noah-hazard-maps" target="_blank" rel="noopener noreferrer" class="underline">BetterGov.ph</a>
          under the
          <a href="https://opendatacommons.org/licenses/odbl/1.0/" target="_blank" rel="noopener noreferrer" class="underline">Open Data Commons Open Database License (ODbL) 1.0</a>.
          Street map &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer" class="underline">OpenStreetMap</a> contributors.
          Satellite imagery &copy; Esri, Maxar, Earthstar Geographics, and the GIS User Community.
          Elevation tiles &copy; Mapzen, Amazon Web Services.
        </p>
      </AppCard>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  AttributionControl,
  addProtocol,
  removeProtocol,
} from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { Protocol } from 'pmtiles'
import { useAuthStore } from '@/stores/auth'
import AppPageHeader from '@/components/ui/AppPageHeader.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppCard from '@/components/ui/AppCard.vue'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import * as mapsApi from '@/services/mapsApi'
import * as coreApi from '@/services/coreApi'
import {
  NOAH_PMTILES_BASE_URL,
  NOAH_HAZARD_LAYERS,
  NOAH_WEBSITE_URL,
  HAZARD_SEVERITY_COLORS,
  HAZARD_SEVERITY_LABELS,
  hazardTypeFromSlug,
} from '@/services/noahHazardLayers'
import {
  MAP_BASEMAPS,
  MAP_BASEMAP_LIST,
  MAP_TERRAIN,
  DEFAULT_BASEMAP_ID,
  HAZARD_PAINT,
} from '@/services/mapBasemaps'

const route = useRoute()
const authStore = useAuthStore()

// Two ways in: a saved hazard map record (/hazard-maps/:id/interactive) or the
// built-in Project NOAH dataset directly (/hazard-maps/noah/:hazard), which
// residents open straight from the hazard map page.
const isNoahMode = computed(() => route.name === 'hazard-map-noah')
const noahHazardType = computed(() => hazardTypeFromSlug(String(route.params.hazard || '')))
// Baclayon, Bohol — where the app's barangays are; used if the geocoder cannot
// resolve a location for a built-in layer.
const FALLBACK_CENTER = { lat: 9.6227, lon: 123.918 }

const ALL_LAYERS = Object.values(NOAH_HAZARD_LAYERS).flat()

const isLoading = ref(true)
const errorMessage = ref('')
const hazardMap = ref(null)
const locationLabel = ref('')
const activeLayerId = ref('')
const mapContainer = ref(null)
const severityLevel = ref(0)
const severityLoading = ref(false)
const severityError = ref('')

function severityTone(level) {
  if (Number(level) >= 3) return 'danger'
  if (Number(level) === 2) return 'ochre'
  return 'ok'
}

const selectedHazardType = computed(() => hazardMap.value?.hazard_type || '')
const layerOptions = computed(() => NOAH_HAZARD_LAYERS[selectedHazardType.value] || [])

// Base map + 3D terrain. Street and flat are the defaults; both upgrades are
// opt-in so the first load stays as light as it was.
const activeBasemapId = ref(DEFAULT_BASEMAP_ID)
const terrainEnabled = ref(false)
const satelliteFailed = ref(false)
const basemapNote = ref('')
let satelliteErrorCount = 0
let mapReady = false
let pendingTerrainToggle = false

let map = null
let protocol = null
let markerLngLat = null
const failedSourceIds = new Set()

function basemapLayerId(basemapId) {
  return `basemap-${basemapId}`
}

function applyBasemapVisibility() {
  if (!map) return
  Object.keys(MAP_BASEMAPS).forEach((key) => {
    const layerId = basemapLayerId(key)
    if (map.getLayer(layerId)) {
      map.setLayoutProperty(layerId, 'visibility', key === activeBasemapId.value ? 'visible' : 'none')
    }
  })
}

function setBasemap(basemapId) {
  if (!map || !MAP_BASEMAPS[basemapId]) return
  if (basemapId === 'satellite' && satelliteFailed.value) return
  activeBasemapId.value = basemapId
  if (!mapReady) return // the load handler applies the choice once the style is ready
  applyBasemapVisibility()
  applyHazardReadability()
}

// Hazard tints are tuned for both backgrounds: lighter over imagery, with a
// darker edge so the polygon boundaries stay visible against the photo.
function applyHazardReadability() {
  if (!map) return
  const paint = HAZARD_PAINT[activeBasemapId.value] || HAZARD_PAINT[DEFAULT_BASEMAP_ID]
  ALL_LAYERS.forEach((layer) => {
    const layerId = `noah-${layer.id}`
    if (!map.getLayer(layerId)) return
    map.setPaintProperty(layerId, 'fill-opacity', paint.fillOpacity)
    map.setPaintProperty(layerId, 'fill-outline-color', paint.outlineColor)
  })
}

function ensureTerrainLayers() {
  if (map.getSource(MAP_TERRAIN.sourceId)) return
  map.addSource(MAP_TERRAIN.sourceId, {
    type: 'raster-dem',
    tiles: MAP_TERRAIN.tiles,
    encoding: MAP_TERRAIN.encoding,
    tileSize: MAP_TERRAIN.tileSize,
    maxzoom: MAP_TERRAIN.maxzoom,
    attribution: MAP_TERRAIN.attribution,
  })
  // Insert the hillshade under the hazard fills so it never washes them out.
  const firstHazardLayerId = ALL_LAYERS
    .map((layer) => `noah-${layer.id}`)
    .find((layerId) => map.getLayer(layerId))
  map.addLayer({
    id: MAP_TERRAIN.hillshadeLayerId,
    type: 'hillshade',
    source: MAP_TERRAIN.sourceId,
    layout: { visibility: 'none' },
    paint: { 'hillshade-exaggeration': 0.35 },
  }, firstHazardLayerId)
}

function toggleTerrain() {
  if (!map) return
  if (!mapReady) {
    // The style is still loading; run the toggle as soon as the map is ready.
    pendingTerrainToggle = true
    return
  }
  if (terrainEnabled.value) {
    terrainEnabled.value = false
    map.setTerrain(null)
    if (map.getLayer(MAP_TERRAIN.hillshadeLayerId)) {
      map.setLayoutProperty(MAP_TERRAIN.hillshadeLayerId, 'visibility', 'none')
    }
    map.easeTo({ pitch: 0, duration: 500 })
    return
  }
  ensureTerrainLayers()
  terrainEnabled.value = true
  if (map.getLayer(MAP_TERRAIN.hillshadeLayerId)) {
    map.setLayoutProperty(MAP_TERRAIN.hillshadeLayerId, 'visibility', 'visible')
  }
  map.setTerrain({ source: MAP_TERRAIN.sourceId, exaggeration: MAP_TERRAIN.exaggeration })
  map.easeTo({ pitch: MAP_TERRAIN.defaultPitch, duration: 700 })
}

// A failed satellite tile must never leave a blank map: drop back to Street and
// say so. Two errors are required so a single stray tile cannot trip it, and
// aborted tile loads (normal when panning) are ignored.
function failOverToStreet() {
  if (satelliteFailed.value) return
  satelliteFailed.value = true
  setBasemap(DEFAULT_BASEMAP_ID)
  basemapNote.value = 'Satellite imagery could not be loaded, so the street map is shown instead.'
}

function fillColorExpression(field) {
  return [
    'match', ['get', field],
    1, HAZARD_SEVERITY_COLORS[1],
    2, HAZARD_SEVERITY_COLORS[2],
    3, HAZARD_SEVERITY_COLORS[3],
    'rgba(0,0,0,0)',
  ]
}

async function geocodeLocation(query) {
  // A barangay's coordinates don't change, so cache the lookup for the
  // session instead of re-querying the public geocoder on every visit.
  const cacheKey = `noah-geocode:${query}`
  const cached = sessionStorage.getItem(cacheKey)
  if (cached) return JSON.parse(cached)

  const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(query)}`
  const response = await fetch(url)
  if (!response.ok) throw new Error('Location lookup failed. Please try again later.')
  const results = await response.json()
  if (!results.length) throw new Error('Could not determine coordinates for this location.')
  const coords = { lat: parseFloat(results[0].lat), lon: parseFloat(results[0].lon) }
  sessionStorage.setItem(cacheKey, JSON.stringify(coords))
  return coords
}

function setActiveLayer(layerId) {
  if (!map) return
  ALL_LAYERS.forEach((layer) => {
    const glLayerId = `noah-${layer.id}`
    if (map.getLayer(glLayerId)) {
      map.setLayoutProperty(glLayerId, 'visibility', layer.id === layerId ? 'visible' : 'none')
    }
  })
}

// Reads the currently active hazard layer's polygons at the project's exact
// coordinates via MapLibre's rendered-feature query — an exact point-in-polygon
// test against the vector-tile geometry, never a nearest-polygon guess. When
// more than one polygon covers the point (overlapping tile geometry), the
// highest severity present wins.
function computeSeverityAtMarker() {
  severityError.value = ''
  severityLevel.value = 0
  if (!map || !markerLngLat) return

  const layer = layerOptions.value.find((l) => l.id === activeLayerId.value)
  if (!layer) return

  const glLayerId = `noah-${layer.id}`
  if (!map.getLayer(glLayerId)) return

  if (failedSourceIds.has(glLayerId)) {
    severityError.value = 'Could not load hazard data for this layer. Please try again later.'
    return
  }

  const point = map.project(markerLngLat)
  const features = map.queryRenderedFeatures(point, { layers: [glLayerId] })

  let highest = 0
  for (const feature of features) {
    const value = Number(feature.properties?.[layer.field])
    if (value > highest) highest = value
  }
  severityLevel.value = highest
}

function scheduleSeverityCheck() {
  if (!map) return
  severityLoading.value = true
  map.once('idle', () => {
    computeSeverityAtMarker()
    severityLoading.value = false
  })
}

watch(activeLayerId, (id) => {
  if (!id) return
  setActiveLayer(id)
  scheduleSeverityCheck()
})

onMounted(async () => {
  try {
    let locationQuery = ''

    if (isNoahMode.value) {
      const hazardType = noahHazardType.value
      if (!hazardType || !NOAH_HAZARD_LAYERS[hazardType]) {
        throw new Error('That Project NOAH hazard layer is not available.')
      }
      hazardMap.value = {
        hazard_type: hazardType,
        map_title: `Project NOAH ${hazardType} hazard map`,
        source: 'Project NOAH',
      }
      // Centre on the barangay the account belongs to, exactly like a saved
      // map record does. Accounts without a barangay (MDRRMO) use Baclayon.
      // (The login payload calls it barangay_id; the profile payload says barangay.)
      const barangayId = authStore.user?.barangay_id || authStore.user?.barangay
      if (barangayId) {
        try {
          const barangayResponse = await coreApi.getBarangay(barangayId)
          const barangay = barangayResponse.data
          locationLabel.value = `${barangay.name}, ${barangay.municipality}, ${barangay.province}`
        } catch {
          const barangayName = authStore.user?.barangay_name
          locationLabel.value = barangayName
            ? `${barangayName}, Baclayon, Bohol`
            : 'Baclayon, Bohol'
        }
      } else {
        locationLabel.value = 'Baclayon, Bohol'
      }
      locationQuery = `${locationLabel.value}, Philippines`
    } else {
      const hazardMapResponse = await mapsApi.getHazardMap(route.params.id)
      hazardMap.value = hazardMapResponse.data

      const barangayResponse = await coreApi.getBarangay(hazardMap.value.barangay)
      const barangay = barangayResponse.data
      locationLabel.value = `${barangay.name}, ${barangay.municipality}, ${barangay.province}`
      locationQuery = `${locationLabel.value}, Philippines`
    }

    let coords
    try {
      coords = await geocodeLocation(locationQuery)
    } catch (error) {
      // A built-in layer must still open when the public geocoder is unavailable.
      if (!isNoahMode.value) throw error
      coords = FALLBACK_CENTER
    }
    markerLngLat = [coords.lon, coords.lat]

    activeLayerId.value = layerOptions.value[0]?.id || ''

    // Reveal the map panel (and let Vue render it) before constructing
    // MapLibre — its container must have real layout dimensions, which it
    // doesn't while hidden behind the loading state.
    isLoading.value = false
    await nextTick()

    protocol = new Protocol()
    addProtocol('pmtiles', protocol.tile)

    map = new MapLibreMap({
      container: mapContainer.value,
      style: {
        version: 8,
        sources: Object.fromEntries(MAP_BASEMAP_LIST.map((basemap) => [basemap.id, {
          type: 'raster',
          tiles: basemap.tiles,
          tileSize: basemap.tileSize,
          maxzoom: basemap.maxzoom,
          attribution: basemap.attribution,
        }])),
        // Both base maps are declared up front but only the active one is
        // visible — MapLibre does not request tiles for hidden layers.
        layers: MAP_BASEMAP_LIST.map((basemap) => ({
          id: basemapLayerId(basemap.id),
          type: 'raster',
          source: basemap.id,
          layout: { visibility: basemap.id === activeBasemapId.value ? 'visible' : 'none' },
        })),
      },
      center: markerLngLat,
      zoom: 13,
      maxPitch: 85,
      dragRotate: true,
      attributionControl: false,
    })
    map.addControl(new AttributionControl({ compact: true }))
    map.addControl(new NavigationControl({ visualizePitch: true }), 'top-right')
    map.on('error', (e) => {
      console.error('Hazard map layer failed to load:', e.error)
      if (e.sourceId) failedSourceIds.add(e.sourceId)
      if (e.sourceId === 'satellite' && activeBasemapId.value === 'satellite') {
        if (e.error?.name === 'AbortError') return
        satelliteErrorCount += 1
        if (satelliteErrorCount >= 2) failOverToStreet()
      }
    })

    map.on('load', () => {
      ALL_LAYERS.forEach((layer) => {
        const sourceId = `noah-${layer.id}`
        map.addSource(sourceId, {
          type: 'vector',
          url: `pmtiles://${NOAH_PMTILES_BASE_URL}/${layer.id}.pmtiles`,
        })
        map.addLayer({
          id: sourceId,
          type: 'fill',
          source: sourceId,
          'source-layer': layer.id,
          layout: { visibility: layer.id === activeLayerId.value ? 'visible' : 'none' },
          paint: {
            'fill-color': fillColorExpression(layer.field),
            'fill-opacity': HAZARD_PAINT[activeBasemapId.value].fillOpacity,
            'fill-outline-color': HAZARD_PAINT[activeBasemapId.value].outlineColor,
          },
        })
      })
      applyBasemapVisibility()
      applyHazardReadability()
      scheduleSeverityCheck()
      mapReady = true
      if (pendingTerrainToggle) {
        pendingTerrainToggle = false
        toggleTerrain()
      }
    })

    const markerColor = getComputedStyle(document.documentElement).getPropertyValue('--sa-navy').trim()
    new Marker({ color: markerColor }).setLngLat(markerLngLat).addTo(map)
  } catch (error) {
    errorMessage.value = error.message || 'Failed to load the interactive hazard map.'
    isLoading.value = false
  }
})

onBeforeUnmount(() => {
  if (map) {
    map.remove()
    map = null
  }
  if (protocol) {
    removeProtocol('pmtiles')
    protocol = null
  }
})
</script>
