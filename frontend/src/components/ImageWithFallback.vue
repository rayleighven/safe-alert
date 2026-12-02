<template>
  <div v-if="!imageFailed && src" class="contents">
    <img :src="imageSrc" :alt="alt" :class="imgClass" @error="imageFailed = true" />
  </div>
  <div v-else :class="['flex items-center justify-center bg-slate-100 text-slate-400', fallbackClass]" role="img" :aria-label="alt || 'Image unavailable'">
    <svg class="h-8 w-8" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <circle cx="8.5" cy="9" r="1.5" />
      <path stroke-linecap="round" stroke-linejoin="round" d="m21 15-5-5L5 20" />
    </svg>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  src: { type: String, default: '' },
  alt: { type: String, default: '' },
  imgClass: { type: String, default: '' },
  fallbackClass: { type: String, default: 'h-40 w-full' },
})

const imageFailed = ref(false)
watch(() => props.src, () => { imageFailed.value = false })

// Django returns absolute URLs for media fields. This also handles older or
// manually stored /media/... paths by resolving them against the API origin:
// the SPA is served from a different origin (Vite on :5173, the API on :8000),
// so a root-relative path must never resolve against the page itself.
const imageSrc = computed(() => {
  const src = props.src
  if (!src || !src.startsWith('/')) return src
  const apiUrl = import.meta.env.VITE_API_BASE_URL || window.location.origin
  let apiOrigin = window.location.origin
  try {
    // VITE_API_BASE_URL may be absolute (http://host:8000/api) or a proxy path (/api).
    apiOrigin = new URL(apiUrl, window.location.origin).origin
  } catch {
    apiOrigin = window.location.origin
  }
  try {
    return new URL(src, apiOrigin).toString()
  } catch {
    return src
  }
})
</script>
