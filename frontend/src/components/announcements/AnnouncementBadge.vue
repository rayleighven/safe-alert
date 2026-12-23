<template>
  <span
    v-if="displayText"
    class="pointer-events-none absolute -right-2 -top-1.5 z-10 inline-flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-danger px-1 text-[10px] font-bold leading-none text-white tabular-nums shadow-sm"
    :class="ringClass"
    :aria-label="`${count} unread ${count === 1 ? 'announcement' : 'announcements'}`"
  >{{ displayText }}</span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  count: { type: Number, default: 0 },
  ringClass: { type: String, default: '' },
})

const displayText = computed(() => {
  const n = Math.floor(Number(props.count) || 0)
  if (n <= 0) return ''
  return n > 99 ? '99+' : String(n)
})
</script>
