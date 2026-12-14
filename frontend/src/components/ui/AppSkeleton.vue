<template>
  <div
    :class="['animate-pulse rounded-md bg-line', $attrs.class]"
    :style="{ width, height, minHeight: height }"
    aria-hidden="true"
  />
</template>

<script setup>
defineOptions({ inheritAttrs: false })

defineProps({
  width: { type: String, default: '100%' },
  height: { type: String, default: '1rem' },
})
</script>
