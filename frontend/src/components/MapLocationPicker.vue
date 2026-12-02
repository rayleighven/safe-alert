<template>
  <div>
    <div class="overflow-hidden rounded-xl border border-slate-200">
      <div ref="mapContainer" class="w-full" :style="{ height: `${height}px` }" />
    </div>

    <div class="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs">
      <p v-if="hasPin" class="font-mono font-medium text-slate-600">
        {{ latitude.toFixed(6) }}, {{ longitude.toFixed(6) }}
      </p>
      <p v-else class="text-slate-500">
        {{ readonly ? 'No location pinned for this center yet.' : 'Click the map to drop the pin, or use your current location.' }}
      </p>

      <div v-if="!readonly" class="flex items-center gap-2">
        <button
          type="button"
          class="rounded-lg border border-slate-200 px-3 py-1.5 font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:text-slate-400"
          :disabled="isLocating"
          @click="useMyLocation"
        >
          {{ isLocating ? 'Locating...' : 'Use my location' }}
        </button>
        <button
          v-if="hasPin"
          type="button"
          class="rounded-lg border border-slate-200 px-3 py-1.5 font-semibold text-red-600 transition-colors hover:bg-red-50"
          @click="clearPin"
        >
          Clear pin
        </button>
      </div>
    </div>

    <p v-if="locationError" class="mt-1 text-xs text-red-600" role="alert">{{ locationError }}</p>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { AttributionControl, Map as MapLibreMap, Marker, NavigationControl } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'

// MapLibre + OpenStreetMap raster tiles, the same base map the hazard map
// page uses — no API key and no billing account needed (unlike Google Maps,
// whose Embed API also cannot report where the user clicks).
const props = defineProps({
  latitude: { type: [Number, String], default: null },
  longitude: { type: [Number, String], default: null },
  readonly: { type: Boolean, default: false },
  height: { type: Number, default: 280 },
})

const emit = defineEmits(['update:latitude', 'update:longitude'])

// Baclayon, Bohol — where these barangays are. The map starts here when the
// center has no pin yet and the browser will not share the user's location.
const FALLBACK_CENTER = [123.918, 9.6227]

const mapContainer = ref(null)
const isLocating = ref(false)
const locationError = ref('')

let map = null
let marker = null

const latitude = computed(() => toCoordinate(props.latitude))
const longitude = computed(() => toCoordinate(props.longitude))
const hasPin = computed(() => latitude.value !== null && longitude.value !== null)

function toCoordinate(value) {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

function setPin(lat, lng, { emitChange = true } = {}) {
  if (!map) return
  const position = [lng, lat]
  if (marker) {
    marker.setLngLat(position)
  } else {
    marker = new Marker({ color: '#2563eb' }).setLngLat(position).addTo(map)
  }
  if (emitChange) {
    emit('update:latitude', Number(lat.toFixed(6)))
    emit('update:longitude', Number(lng.toFixed(6)))
  }
}

function clearPin() {
  if (marker) {
    marker.remove()
    marker = null
  }
  map?.flyTo({ center: FALLBACK_CENTER, zoom: 12 })
  emit('update:latitude', null)
  emit('update:longitude', null)
}

function useMyLocation() {
  locationError.value = ''
  if (!navigator.geolocation) {
    locationError.value = 'This browser cannot share your location.'
    return
  }
  isLocating.value = true
  navigator.geolocation.getCurrentPosition(
    (position) => {
      isLocating.value = false
      const lat = position.coords.latitude
      const lng = position.coords.longitude
      map?.flyTo({ center: [lng, lat], zoom: 16 })
      setPin(lat, lng)
    },
    () => {
      isLocating.value = false
      locationError.value = 'Location permission was not granted. Click the map to place the pin instead.'
    },
    { enableHighAccuracy: true, timeout: 10000 },
  )
}

onMounted(() => {
  map = new MapLibreMap({
    container: mapContainer.value,
    style: {
      version: 8,
      sources: {
        osm: {
          type: 'raster',
          tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
          tileSize: 256,
          attribution: '&copy; OpenStreetMap contributors',
        },
      },
      layers: [{ id: 'osm', type: 'raster', source: 'osm' }],
    },
    center: hasPin.value ? [longitude.value, latitude.value] : FALLBACK_CENTER,
    zoom: hasPin.value ? 16 : 12,
    attributionControl: false,
  })
  map.addControl(new AttributionControl({ compact: true }))
  map.addControl(new NavigationControl(), 'top-right')

  if (hasPin.value) setPin(latitude.value, longitude.value, { emitChange: false })
  if (!props.readonly) {
    map.getCanvas().style.cursor = 'crosshair'
    map.on('click', (event) => setPin(event.lngLat.lat, event.lngLat.lng))
  }
})

// Keep the pin in step when the parent loads the center being edited.
watch([latitude, longitude], ([lat, lng]) => {
  if (!map) return
  if (lat === null || lng === null) {
    if (marker) {
      marker.remove()
      marker = null
    }
    return
  }
  const current = marker?.getLngLat()
  if (current && Math.abs(current.lat - lat) < 1e-9 && Math.abs(current.lng - lng) < 1e-9) return
  setPin(lat, lng, { emitChange: false })
  map.flyTo({ center: [lng, lat], zoom: Math.max(map.getZoom(), 15) })
})

onBeforeUnmount(() => {
  map?.remove()
  map = null
  marker = null
})
</script>
