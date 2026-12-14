<template>
  <div
    :class="['w-full overflow-hidden rounded-full bg-line', heightClass]"
    role="progressbar"
    :aria-valuenow="clamped"
    aria-valuemin="0"
    aria-valuemax="100"
    :aria-label="label || undefined"
  >
    <div :class="['h-full rounded-full transition-[width] duration-300 ease-out', toneClass]" :style="{ width: `${clamped}%` }" />
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  value: { type: [Number, String], default: 0 },
  /** auto (thresholds) | ok | ochre | danger | navy */
  tone: { type: String, default: 'auto' },
  label: { type: String, default: '' },
  heightClass: { type: String, default: 'h-2' },
})

const clamped = computed(() => Math.max(0, Math.min(100, Math.round(Number(props.value) || 0))))

const toneClass = computed(() => {
  if (props.tone === 'auto') {
    if (clamped.value >= 90) return 'bg-danger'
    if (clamped.value >= 70) return 'bg-ochre'
    return 'bg-ok'
  }
  return {
    ok: 'bg-ok',
    ochre: 'bg-ochre',
    danger: 'bg-danger',
    navy: 'bg-navy',
  }[props.tone] || 'bg-navy'
})
</script>
