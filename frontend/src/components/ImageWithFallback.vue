<template>
  <div v-if="!imageFailed && resolvedSrc" class="contents">
    <img :src="resolvedSrc" :alt="alt" :class="imgClass" @error="imageFailed = true" />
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
import { ref, watch } from 'vue'
import { useAuthorizedMedia } from '@/composables/useAuthorizedMedia'

const props = defineProps({
  src: { type: String, default: '' },
  alt: { type: String, default: '' },
  imgClass: { type: String, default: '' },
  fallbackClass: { type: String, default: 'h-40 w-full' },
})

const imageFailed = ref(false)
watch(() => props.src, () => { imageFailed.value = false })

const { resolvedSrc } = useAuthorizedMedia(() => props.src, {
  onError: () => { imageFailed.value = true },
})
</script>
