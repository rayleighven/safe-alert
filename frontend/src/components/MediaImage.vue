<template>
  <img
    v-if="resolvedSrc"
    :src="resolvedSrc"
    :alt="alt"
    v-bind="$attrs"
    @error="handleImgError"
  />
  <slot v-else-if="loadFailed" name="fallback" />
</template>

<script setup>
import { useAuthorizedMedia } from '@/composables/useAuthorizedMedia'

defineOptions({ inheritAttrs: false })

const props = defineProps({
  src: { type: String, default: '' },
  alt: { type: String, default: '' },
})

const emit = defineEmits(['error'])

const { resolvedSrc, loadFailed } = useAuthorizedMedia(() => props.src, {
  onError: () => emit('error'),
})

function handleImgError(event) {
  loadFailed.value = true
  resolvedSrc.value = ''
  emit('error', event)
}
</script>
